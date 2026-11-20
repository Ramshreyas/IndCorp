#!/usr/bin/env python3
"""Cross-check the claims ledger with independent open-weight models (D25).

    uv run python scripts/04_crosscheck.py docs/schema/claims.jsonl
    uv run python scripts/04_crosscheck.py docs/schema/claims.jsonl --dry-run
    uv run python scripts/04_crosscheck.py --list-models

Each claim is sent to every model *independently*. A model is asked to judge whether a
verbatim quote from a filing supports the claim, and must answer with one verdict:

    supported     — the quoted passage directly substantiates the claim
    contradicted  — the quoted passage directly contradicts the claim
    insufficient  — the passage does not contain enough to decide

Agreement across models raises confidence; disagreement flags the row for human review.
A verdict is a SECOND OPINION, never a source of truth — gold labels stay human
(AGENTS.md rule 2). Model ids are never hardcoded decisions: they come from
`CROSSCHECK_MODELS` / `--models`, or the scaffold defaults, and can be enumerated live
with `--list-models` (D24).

Every prompt/response is logged to `runs/crosscheck/<run_id>/` with tokens and latency.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import httpx
import typer
from dotenv import load_dotenv

app = typer.Typer(add_completion=False, pretty_exceptions_show_locals=False)

ROUTER = "https://router.huggingface.co/v1"
SCHEMA_VERSION = "0.3.0"  # bumped with the schema; recorded in config for the audit trail

# Scaffold defaults — NOT a locked decision. Override with CROSSCHECK_MODELS or
# --models. Before P3 these should be replaced by Artificial-Analysis-driven
# selection (D24); they exist only so the harness runs out of the box. Three
# different families keeps the cross-check independent.
DEFAULT_MODELS = [
    "deepseek-ai/DeepSeek-V4.1-Flash-1017",
    "zai-org/GLM-5.3",
    "moonshotai/Kimi-K2.5",
]

VERDICTS = {"supported", "contradicted", "insufficient"}

SYSTEM_PROMPT = (
    "You are an independent verification model. Your only job is to judge whether a "
    "verbatim quote from an Indian corporate filing supports a specific claim. "
    "You are a second opinion, never a source of truth. "
    "Reply with exactly two lines, nothing else:\n"
    "VERDICT: <supported|contradicted|insufficient>\n"
    "REASON: <one sentence>"
)


# ---------------------------------------------------------------------------
# Data shapes
# ---------------------------------------------------------------------------


@dataclass
class Claim:
    id: str
    claim: str
    claim_type: str
    source_doc: str = ""
    page: str = ""
    quote: str | None = None
    checkable: bool = True
    note: str = ""

    @property
    def has_quote(self) -> bool:
        return bool(self.quote and self.quote.strip())


@dataclass
class Verdict:
    claim_id: str
    model: str
    verdict: str | None  # None => error / unparseable
    reason: str
    status: str  # ok | error | skipped
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_ms: int = 0
    raw: str = ""
    error: str = ""


@dataclass
class RunSummary:
    run_id: str
    models: list[str] = field(default_factory=list)
    verdicts: list[Verdict] = field(default_factory=list)
    claims: list[Claim] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def load_claims(path: Path) -> list[Claim]:
    """Read a JSONL claims file. Required: id, claim, claim_type."""
    if not path.exists():
        typer.echo(f"claims file not found: {path}", err=True)
        raise typer.Exit(1)

    claims: list[Claim] = []
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            typer.echo(f"{path}:{lineno}: bad JSON: {exc}", err=True)
            raise typer.Exit(1) from None

        if "id" not in row or "claim" not in row or "claim_type" not in row:
            typer.echo(f"{path}:{lineno}: missing required key (id, claim, claim_type)", err=True)
            raise typer.Exit(1)

        quote = row.get("quote")
        claims.append(
            Claim(
                id=str(row["id"]),
                claim=row["claim"],
                claim_type=row["claim_type"],
                source_doc=row.get("source_doc", ""),
                page=row.get("page", ""),
                quote=quote if quote is not None else None,
                checkable=row.get("checkable", bool(quote and str(quote).strip())),
                note=row.get("note", ""),
            )
        )
    return claims


# ---------------------------------------------------------------------------
# Model resolution
# ---------------------------------------------------------------------------


def resolve_models(explicit: list[str] | None, route: str) -> list[str]:
    """Models come from --models, then CROSSCHECK_MODELS, then scaffold defaults.

    `route` appends the HF/OpenRouter routing suffix (auto is the no-op default).
    """
    if explicit:
        models = list(explicit)
    elif os.getenv("CROSSCHECK_MODELS"):
        models = [m.strip() for m in os.getenv("CROSSCHECK_MODELS", "").split(",") if m.strip()]
    else:
        models = list(DEFAULT_MODELS)

    if route not in {"auto", "cheapest", "fastest"}:
        typer.echo(f"unknown route {route!r} (auto|cheapest|fastest)", err=True)
        raise typer.Exit(1)
    suffix = "" if route == "auto" else f":{route}"
    return [m if ":" in m or not suffix else f"{m}{suffix}" for m in models]


def list_models(client: httpx.Client) -> None:
    """Enumerate what HF Inference Providers serve, so selection is data-driven."""
    resp = client.get(f"{ROUTER}/models")
    resp.raise_for_status()
    data = resp.json()
    ids = sorted(m["id"] for m in data.get("data", []))
    typer.echo(f"{len(ids)} models available on HF Inference Providers:\n")
    for mid in ids:
        typer.echo(f"  {mid}")


# ---------------------------------------------------------------------------
# Prompting
# ---------------------------------------------------------------------------


def build_messages(claim: Claim) -> list[dict[str, str]]:
    location = claim.page or claim.source_doc
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"DOCUMENT: {claim.source_doc}\n"
                f"PAGE: {location}\n"
                f"CLAIM: {claim.claim}\n"
                f'QUOTE: "{claim.quote}"\n\n'
                "Does the quoted passage support the claim? "
                "supported = the quote directly substantiates the claim; "
                "contradicted = the quote directly contradicts the claim; "
                "insufficient = the quote does not contain enough to decide either way."
            ),
        },
    ]


def parse_verdict(text: str) -> tuple[str | None, str]:
    """Pull VERDICT and REASON out of the reply, leniently."""
    verdict = None
    reason = ""
    for line in text.splitlines():
        if line.strip().upper().startswith("VERDICT"):
            verdict = line.split(":", 1)[1].strip().lower() if ":" in line else None
            if verdict and not verdict.startswith(tuple(VERDICTS)):
                verdict = None
        elif line.strip().upper().startswith("REASON"):
            reason = line.split(":", 1)[1].strip() if ":" in line else ""
    if verdict is None:
        # Fall back: first mention of a verdict word anywhere.
        low = text.lower()
        for word in ("contradicted", "supported", "insufficient"):
            if word in low:
                verdict = word
                break
    return (verdict if verdict in VERDICTS else None), reason


# ---------------------------------------------------------------------------
# One call
# ---------------------------------------------------------------------------


def call_model(
    client: httpx.Client,
    model: str,
    messages: list[dict[str, str]],
    max_tokens: int,
    temperature: float,
    reasoning_effort: str,
) -> dict:
    """One chat-completion call with polite retry/backoff."""
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "reasoning_effort": reasoning_effort,
    }
    last_exc: Exception | None = None
    for attempt in range(4):
        try:
            resp = client.post(f"{ROUTER}/chat/completions", json=payload)
            if resp.status_code in (429, 500, 502, 503, 504):
                raise httpx.HTTPStatusError(
                    f"{resp.status_code} {resp.text[:200]}", request=resp.request, response=resp
                )
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as exc:
            last_exc = exc
            if attempt == 3:
                break
            time.sleep(2**attempt)
        except httpx.HTTPError as exc:
            last_exc = exc
            if attempt == 3:
                break
            time.sleep(2**attempt)
    raise last_exc if last_exc else RuntimeError("request failed")


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


@app.command()
def main(
    claims_file: Annotated[
        Path | None,
        typer.Argument(help="JSONL claims ledger to verify (required unless --list-models)"),
    ] = None,
    models: Annotated[
        list[str] | None,
        typer.Option(
            "--model", "-m", help="Model repo id; repeatable. Overrides CROSSCHECK_MODELS."
        ),
    ] = None,
    route: Annotated[
        str, typer.Option("--route", help="Routing suffix: auto|cheapest|fastest (default auto).")
    ] = "auto",
    max_tokens: Annotated[
        int, typer.Option("--max-tokens", help="Max output tokens per call.")
    ] = 2048,
    reasoning_effort: Annotated[
        str,
        typer.Option(
            "--reasoning-effort", help="none|minimal|low|medium|high|xhigh (default low)."
        ),
    ] = "low",
    temperature: Annotated[float, typer.Option("--temperature", min=0.0, max=2.0)] = 0.0,
    limit: Annotated[
        int, typer.Option("--limit", help="Only run the first N claims (0 = all).")
    ] = 0,
    dry_run: Annotated[
        bool, typer.Option("--dry-run", help="Print prompts, make no API calls.")
    ] = False,
    list_models_flag: Annotated[
        bool,
        typer.Option(
            "--list-models", help="List models served by HF Inference Providers and exit."
        ),
    ] = False,
) -> None:
    load_dotenv()

    if list_models_flag:
        list_models(_make_client())
        raise typer.Exit()

    if claims_file is None:
        typer.echo("missing claims_file (run with --help)", err=True)
        raise typer.Exit(1)

    claims = load_claims(claims_file)
    if limit:
        claims = claims[:limit]

    checkable = [c for c in claims if c.checkable and c.has_quote]
    skipped = [c for c in claims if c not in checkable]

    resolved = resolve_models(models, route)
    if dry_run:
        _dry_run(resolved, checkable, skipped)
        raise typer.Exit()

    if not resolved:
        typer.echo("no models resolved; set CROSSCHECK_MODELS or --model", err=True)
        raise typer.Exit(1)

    client = _make_client()

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    log_dir = Path(os.getenv("CROSSCHECK_LOG_DIR", "runs/crosscheck")) / run_id
    log_dir.mkdir(parents=True, exist_ok=True)

    typer.echo(f"run {run_id} — {len(checkable)} checkable claims x {len(resolved)} models\n")

    verdicts: list[Verdict] = []
    for claim in checkable:
        for model in resolved:
            v = _verify_one(
                client, claim, model, max_tokens, temperature, reasoning_effort, log_dir
            )
            verdicts.append(v)
            label = v.verdict or ("unparseable" if v.status == "ok" else "ERROR")
            flag = "" if v.status == "ok" else f"  [{v.status}] {v.error}"
            typer.echo(f"  [{claim.id}] {model.split('/')[-1]}: {label}{flag}")

    summary = RunSummary(run_id=run_id, models=resolved, verdicts=verdicts, claims=claims)
    _write_artefacts(
        log_dir,
        summary,
        resolved,
        claims_file,
        models,
        route,
        max_tokens,
        temperature,
        reasoning_effort,
    )
    _print_summary(summary, skipped)


def _make_client() -> httpx.Client:
    token = os.getenv("HF_TOKEN", "")
    if not token:
        typer.echo(
            "HF_TOKEN is not set. Put it in `.env` (see .env.example). "
            "The token needs the 'Inference Providers' permission.",
            err=True,
        )
        raise typer.Exit(1)
    return httpx.Client(
        base_url=ROUTER,
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx.Timeout(120.0),
    )


def _verify_one(
    client: httpx.Client,
    claim: Claim,
    model: str,
    max_tokens: int,
    temperature: float,
    reasoning_effort: str,
    log_dir: Path,
) -> Verdict:
    messages = build_messages(claim)
    started = time.monotonic()
    try:
        data = call_model(client, model, messages, max_tokens, temperature, reasoning_effort)
    except Exception as exc:
        return Verdict(
            claim_id=claim.id,
            model=model,
            verdict=None,
            reason="",
            status="error",
            latency_ms=int((time.monotonic() - started) * 1000),
            error=str(exc)[:400],
        )

    text = _extract_text(data)
    usage = data.get("usage", {}) or {}

    verdict, reason = parse_verdict(text)
    return Verdict(
        claim_id=claim.id,
        model=model,
        verdict=verdict,
        reason=reason,
        status="ok",
        prompt_tokens=int(usage.get("prompt_tokens", 0)),
        completion_tokens=int(usage.get("completion_tokens", 0)),
        latency_ms=int((time.monotonic() - started) * 1000),
        raw=json.dumps(data),
    )


def _extract_text(data: dict) -> str:
    """Content first, then reasoning as a fallback (some reasoning models put the
    verdict in `content` and the chain-of-thought in `reasoning`)."""
    message = {}
    with suppress(KeyError, IndexError, TypeError):
        message = data["choices"][0]["message"]
    content = message.get("content") or ""
    if content.strip():
        return content
    reasoning = message.get("reasoning") or ""
    if reasoning.strip():
        return reasoning
    for detail in message.get("reasoning_details") or []:
        text = detail.get("text") or ""
        if text.strip():
            return text
    return ""


def _dry_run(resolved: list[str], checkable: list[Claim], skipped: list[Claim]) -> None:
    typer.echo(f"dry run — {len(checkable)} checkable claims x {len(resolved)} models\n")
    for model in resolved:
        for claim in checkable:
            typer.echo(f"\n=== model={model} claim={claim.id} ===")
            for msg in build_messages(claim):
                typer.echo(f"[{msg['role']}] {msg['content']}")
    if skipped:
        typer.echo(f"\n{len(skipped)} claims skipped (no verbatim quote to verify):")
        for c in skipped:
            typer.echo(f"  [{c.id}] {c.claim_type}: {c.claim[:80]}")


def _write_artefacts(
    log_dir: Path,
    summary: RunSummary,
    models: list[str],
    claims_file: Path,
    explicit_models: list[str] | None,
    route: str,
    max_tokens: int,
    temperature: float,
    reasoning_effort: str,
) -> None:
    config = {
        "run_id": summary.run_id,
        "timestamp": datetime.now(UTC).isoformat(),
        "git_sha": _git_sha(),
        "schema_version": SCHEMA_VERSION,
        "models": models,
        "claims_file": str(claims_file),
        "route": route,
        "max_tokens": max_tokens,
        "reasoning_effort": reasoning_effort,
        "temperature": temperature,
        "command": " ".join(sys.argv),
    }
    config["config_hash"] = hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()[
        :16
    ]

    (log_dir / "config.json").write_text(json.dumps(config, indent=2) + "\n")

    with (log_dir / "requests.jsonl").open("w") as fh:
        for v in summary.verdicts:
            fh.write(json.dumps(v.__dict__) + "\n")

    (log_dir / "summary.json").write_text(json.dumps(_summary_dict(summary), indent=2) + "\n")


def _verdict_label(v: Verdict) -> str:
    if v.status != "ok":
        return "ERROR"
    return v.verdict or "unparseable"


def _summary_dict(summary: RunSummary) -> dict:
    rows = {}
    for v in summary.verdicts:
        rows.setdefault(v.claim_id, []).append(v)
    agreement = {}
    disagreements = []
    for claim_id, vs in rows.items():
        ok = [v for v in vs if v.status == "ok" and v.verdict is not None]
        unique = {v.verdict for v in ok}
        agreement[claim_id] = {
            "verdicts": {v.model: _verdict_label(v) for v in vs},
            "parseable": len(ok),
            "unanimous": len(unique) == 1 and len(ok) == len(vs),
        }
        if len(unique) >= 2:
            disagreements.append(
                {"claim_id": claim_id, "verdicts": {v.model: v.verdict for v in ok}}
            )
    return {
        "agreement": agreement,
        "disagreements": disagreements,
        "disagreement_count": len(disagreements),
    }


def _print_summary(summary: RunSummary, skipped: list[Claim]) -> None:
    rows: dict[str, list[Verdict]] = {}
    for v in summary.verdicts:
        rows.setdefault(v.claim_id, []).append(v)

    typer.echo(
        "\nAgreement (agreement across models raises confidence; disagreement -> human review):"
    )
    for claim_id, vs in rows.items():
        ok = [v for v in vs if v.status == "ok" and v.verdict is not None]
        unique = {v.verdict for v in ok}
        if len(unique) >= 2:
            state = "DISAGREE — human review"
        elif len(unique) == 1 and len(ok) >= 2:
            state = "AGREE"
        elif len(unique) == 1:
            state = "SINGLE VERDICT"
        else:
            state = "INCONCLUSIVE"
        typer.echo(f"  [{claim_id}] {state}")
        for v in vs:
            typer.echo(f"      {v.model.split('/')[-1]}: {_verdict_label(v)}")

    total_tokens = sum(v.prompt_tokens + v.completion_tokens for v in summary.verdicts)
    errors = [v for v in summary.verdicts if v.status != "ok"]
    unparseable = [v for v in summary.verdicts if v.status == "ok" and v.verdict is None]
    typer.echo(
        f"\ntotal tokens: {total_tokens} · errors: {len(errors)} · "
        f"unparseable: {len(unparseable)} · skipped (no quote): {len(skipped)} · "
        f"artefacts: runs/crosscheck/{summary.run_id}/"
    )


def _git_sha() -> str:
    import subprocess

    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except Exception:
        return "unknown"


if __name__ == "__main__":
    app()
