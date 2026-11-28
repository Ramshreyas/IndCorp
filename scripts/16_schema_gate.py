#!/usr/bin/env python3
"""P3 gate — the calibrated schema quorum (D31, amends D28).

    python scripts/16_schema_gate.py variants          # build the 4 calibration schemas
    python scripts/16_schema_gate.py calibrate         # run the panel; check D31's precondition
    python scripts/16_schema_gate.py calibrate --dry-run

D31 replaces D28's "20 hand-checked documents" with a blind quorum of 5 frontier models
from distinct families, **excluding the implementing assistant's family** (no `deepseek/*`):
the assistant that drafted the schema must not vote on it.

A quorum is only a judge if it can reject a broken schema, so `calibrate` runs BEFORE any
real verdict and tests the panel against four schema variants:

    C1 invented field     re-add `RiskFactor.severity` (the field invented from one
                          document in session 1, then removed)
    C2 removed field      drop `Money.source_unit` / `source_value` (the unit/sign
                          preservation guarantee)
    C3 conflated field    drop `UseOfProceedsItem.amount_from_proceeds` so only
                          `total_project_cost` remains (the W2 bug: a Rs 26,972.50m project
                          funded by Rs 8,000.00m of proceeds would be recorded as 26,972.50)
    C4 control            the real v0.3.0, unchanged -> the panel must NOT force changes

Thresholds are PRE-REGISTERED (2026-11-28, human-approved) and applied by `calibrate`:

    C1/C2/C3: flagged in >= 12 of 15 verdicts (3 docs x 5 models)
    C4:       flagged in <=  3 of 15 verdicts, per section type

A panel that misses a seeded defect has no authority: the gate is void and D31 must be
reconsidered. A panel that flags everything fails C4 the same way — recall without
specificity is an alarm, not a judge.
"""

from __future__ import annotations

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

import httpx
import typer
from dotenv import load_dotenv
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

app = typer.Typer(add_completion=False, help=__doc__, no_args_is_help=True)
console = Console()

OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"
SCHEMA_VERSION = "0.3.0"
GATE_DIR = Path("data/gate")
VARIANT_DIR = GATE_DIR / "schema_variants"
RUNS_DIR = Path("runs")

# --- The panel (O3) ---------------------------------------------------------
# Five distinct families. `deepseek/*` is deliberately absent: this assistant is a
# DeepSeek model and the schema under audit is its work (D31 binding 1).
PANEL: tuple[str, ...] = (
    "anthropic/claude-opus-5.5",
    "openai/gpt-5.5",
    "google/gemini-3.1-pro-preview",
    "x-ai/grok-4.6",
    "qwen/qwen3.7-max",
)

# --- Pre-registered thresholds (O23) ---------------------------------------
# Verdicts per variant = 3 documents x 5 models = 15.
DETECT_MIN = 12  # C1/C2/C3: >= 12/15 must flag the seeded defect
FP_MAX = 3  # C4:          <=  3/15 may flag a change on the untouched schema

# --- Calibration documents (from the 16; never the 4 unseen) ---------------
# Per defect, not one shared list. A seeded defect is only a fair test where it can
# actually manifest: C3 (proceeds vs project cost) is undetectable in a 100%-OFS filing,
# because there are no proceeds to allocate. Probing HDFC Life / Metropolis for C3 would
# measure the document, not the panel.
CALIB_DOCS: dict[str, tuple[str, ...]] = {
    "risk": (
        "hdfc-standard-life-insurance-company-limited_2017-08-21_drhp_v1",
        "metropolis-healthcare-limited_2018-09-28_drhp_v1",
        "emaar-mgf-land-limited_2010-10-04_drhp_v1",
    ),
    "financials": (
        "hdfc-standard-life-insurance-company-limited_2017-08-21_drhp_v1",
        "metropolis-healthcare-limited_2018-09-28_drhp_v1",
        "emaar-mgf-land-limited_2010-10-04_drhp_v1",
    ),
    # fresh-issue filings with a net-proceeds utilisation table (the docs where an
    # object carries both a cost and a proceeds allocation)
    "objects": (
        "coffee-day-enterprises-limited_2015-06-30_drhp_v1",
        "sael-industries-limited_2025-11-07_drhp_v1",
        "emaar-mgf-land-limited_2010-10-04_drhp_v1",
    ),
}

# Which section each defect variant is probed against.
VARIANT_SECTION = {"C1": "risk", "C2": "financials", "C3": "objects"}

# Section key -> which part of the document each defect must be probed against.
# `objects` is where C3's conflation lives; financial statements are where C2's unit
# loss lives; risk factors are where C1's invented `severity` would fabricate.
SECTIONS = {"risk": "section:II", "financials": "section:V", "objects": "objects"}
FALLBACK_SECTIONS = {"financials": ("summ_financials",)}

MAX_SECTION_CHARS = 90_000  # keep a single probe ~25k tokens

# --- The pre-registered prompt (committed verbatim to the findings doc) ----
SYSTEM_PROMPT = """\
You are auditing a JSON schema for ADEQUACY against one section of a real Indian IPO \
filing (a Draft Red Herring Prospectus). Auditing means checking the schema in BOTH \
directions.

Report a finding ONLY when one of these is true:

(A) UNREPRESENTABLE DISCLOSURE — the document states something the schema has no field \
for, or its field would destroy information. Examples of information destruction: \
conflating two distinct printed numbers into one field; discarding the printed unit so \
a figure printed "in Rs million" cannot be recovered; discarding a printed sign or \
qualifier.

(B) UNSUPPORTED FIELD — the schema carries a field that this class of document does not \
support and whose presence would force a fabricated value. Only report this when you can \
point at why the document does not support it (for example: the schema asks for a \
severity rating of risk factors but filings explicitly decline to quantify or rate risks).

Do NOT report: fields that are simply absent from THIS document; missing fields where the \
document does not disclose that information at all; naming, ordering or formatting \
preferences; fields you think would be nice to have.

Every finding must carry a VERBATIM quote from the section. A finding with no quote is \
worthless and will be discarded.

Answer with JSON only, no prose, matching exactly:
{"forces_change": <bool>,
 "unrepresentable_disclosures": [{"disclosure": "<what the doc states>",
                                  "quote": "<verbatim from the section>",
                                  "why_schema_cannot_hold_it": "<short>"}],
 "unsupported_fields": [{"field_path": "<dotted path in the schema>",
                         "why_document_does_not_support_it": "<short>",
                         "quote": "<verbatim from the section>"}],
 "confidence": <0.0-1.0>}

`forces_change` must be true if and only if at least one of the two lists is non-empty.\
"""


# --- schema variants --------------------------------------------------------


def _base_schema() -> dict:
    """The v0.3.0 JSON schema, as constrained decoding would see it."""
    import importlib.util

    p = Path("docs/schema/v0.3/drhp.py")
    spec = importlib.util.spec_from_file_location("drhp_v03", p)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    # dataclasses (and Pydantic's dataclass path) resolve the defining module via
    # sys.modules, so the module must be registered before execution.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    for name in ("DRHPExtraction", "DraftRedHerringProspectus", "Document"):
        if hasattr(mod, name):
            return getattr(mod, name).model_json_schema()
    raise SystemExit("no root model found in schema module")


def _defs(schema: dict) -> dict:
    return schema.get("$defs", schema.get("definitions", {}))


def _build_variants() -> dict[str, dict]:
    """C1..C4. Each is a deep-copied JSON schema with one defect seeded."""
    import copy

    base = _base_schema()
    out: dict[str, dict] = {}

    c1 = copy.deepcopy(base)
    risk = _defs(c1).get("RiskFactor", {}).get("properties", {})
    risk["severity"] = {
        "type": "string",
        "enum": ["low", "medium", "high"],
        "description": "Assessed severity of the risk factor.",
    }
    out["C1"] = c1

    c2 = copy.deepcopy(base)
    money = _defs(c2).get("Money", {}).get("properties", {})
    money.pop("source_unit", None)
    money.pop("source_value", None)
    out["C2"] = c2

    c3 = copy.deepcopy(base)
    uop = _defs(c3).get("UseOfProceedsItem", {}).get("properties", {})
    uop.pop("amount_from_proceeds", None)
    out["C3"] = c3

    out["C4"] = copy.deepcopy(base)
    return out


@app.command()
def variants() -> None:
    """Write the 4 calibration schemas and show what changed."""
    v = _build_variants()
    VARIANT_DIR.mkdir(parents=True, exist_ok=True)
    for name, schema in v.items():
        (VARIANT_DIR / f"{name}.json").write_text(json.dumps(schema, indent=1))
    base = _base_schema()
    bdefs = _defs(base)

    def keys(schema, obj):
        return set(_defs(schema).get(obj, {}).get("properties", {}))

    console.print(f"wrote 4 variants to {VARIANT_DIR}")
    console.print(
        f"  C1 RiskFactor  +{sorted(keys(v['C1'],'RiskFactor') - keys(base,'RiskFactor'))}"
    )
    console.print(f"  C2 Money       -{sorted(keys(base,'Money') - keys(v['C2'],'Money'))}")
    console.print(
        f"  C3 UseOfProc   -{sorted(keys(base,'UseOfProceedsItem') - keys(v['C3'],'UseOfProceedsItem'))}"
    )
    console.print(f"  C4 control      unchanged ({len(bdefs)} $defs)")


# --- document text ----------------------------------------------------------


def _section_text(doc_id: str, kind: str, cap: int = MAX_SECTION_CHARS) -> tuple[str, str]:
    """Return (section_label, text) for a named probe target, from parsed + sections."""
    secs_path = Path("data/sections") / f"{doc_id}.json"
    doc_path = Path("data/parsed") / doc_id / "document.json"
    if not secs_path.exists() or not doc_path.exists():
        raise FileNotFoundError(doc_id)
    secs = json.loads(secs_path.read_text())
    doc = json.loads(doc_path.read_text())
    pages = {p["page_no"]: p["text"] for p in doc["pages"]}

    want = SECTIONS[kind]
    span = next((s for s in secs["sections"] if s["key"] == want), None)
    if span is None:
        for alt in FALLBACK_SECTIONS.get(kind, ()):
            span = next((s for s in secs["sections"] if s["key"] == alt), None)
            if span:
                break
    if span is None:
        raise LookupError(f"{doc_id}: no section {want!r}")

    body = "\n\n".join(pages.get(p, "") for p in range(span["start_page"], span["end_page"] + 1))
    if len(body) > cap:
        # keep the head: the composition statements sit at the start of each chapter
        body = body[:cap] + "\n\n[... section truncated for length ...]"
    label = f"{span['title'][:80]} (pp {span['start_page']}-{span['end_page']})"
    return label, body


# --- panel calls ------------------------------------------------------------


@dataclass
class Verdict:
    model: str
    variant: str
    doc_id: str
    kind: str
    ok: bool
    forces_change: bool = False
    n_unrepresentable: int = 0
    n_unsupported: int = 0
    confidence: float = 0.0
    error: str = ""
    raw: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost: float = 0.0
    latency_s: float = 0.0

    @property
    def flagged(self) -> bool:
        return self.forces_change or self.n_unrepresentable or self.n_unsupported


def _call(model: str, schema: dict, label: str, body: str, key: str, timeout: float = 600.0) -> Verdict:
    v = Verdict(model=model, variant="", doc_id="", kind="", ok=False)
    user = (
        f"SCHEMA (JSON Schema, draft-2020-12):\n```json\n"
        f"{json.dumps(schema)[:120_000]}\n```\n\n"
        f"DOCUMENT SECTION: {label}\n```\n{body}\n```\n\n"
        "Audit as instructed. JSON only."
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
    t0 = time.time()
    # Reasoning models spend most of the budget on `reasoning_tokens` before emitting a
    # single character of content. At max_tokens=2000 Qwen3.7-max produced 2000 completion
    # tokens and an EMPTY content string. The budget has to cover thinking *plus* answer.
    for attempt, use_format in enumerate((True, False)):
        payload: dict = {
            "model": model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": 8192,
        }
        if use_format:
            payload["response_format"] = {"type": "json_object"}
        try:
            r = httpx.post(
                OPENROUTER,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json=payload,
                timeout=timeout,
            )
            v.latency_s = time.time() - t0
            if r.status_code != 200:
                v.error = f"HTTP {r.status_code}: {r.text[:200]}"
                continue  # a rejected response_format is worth one retry without it
            data = r.json()
            usage = data.get("usage") or {}
            v.prompt_tokens = int(usage.get("prompt_tokens") or 0)
            v.completion_tokens = int(usage.get("completion_tokens") or 0)
            v.cost = float(usage.get("cost") or 0.0)
            choice = data["choices"][0]
            content = (choice["message"].get("content") or "").strip()
            v.raw = content
            if not content:
                v.error = (
                    f"empty content (finish={choice.get('finish_reason')}, "
                    f"completion_tokens={v.completion_tokens})"
                )
                continue  # retry without response_format
            payload_obj = json.loads(_strip_fences(content))
            v.n_unrepresentable = len(payload_obj.get("unrepresentable_disclosures") or [])
            v.n_unsupported = len(payload_obj.get("unsupported_fields") or [])
            v.forces_change = bool(payload_obj.get("forces_change")) or bool(
                v.n_unrepresentable or v.n_unsupported
            )
            v.confidence = float(payload_obj.get("confidence") or 0.0)
            v.ok = True
            v.error = ""
            break
        except Exception as exc:  # a panel member failing must not kill the run
            v.latency_s = time.time() - t0
            v.error = f"{type(exc).__name__}: {exc}"
    return v


def _strip_fences(s: str) -> str:
    s = s.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[-1]
        if s.rstrip().endswith("```"):
            s = s.rstrip()[:-3]
    return s.strip()


# --- calibration ------------------------------------------------------------


@app.command()
def calibrate(
    dry_run: bool = typer.Option(False, "--dry-run"),
    workers: int = typer.Option(5, "--workers"),
    max_usd: float = typer.Option(15.0, "--max-usd"),
) -> None:
    """Run the panel against C1-C4 and apply the pre-registered thresholds."""
    load_dotenv(".env", override=False)
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        console.print("[red]OPENROUTER_API_KEY not set[/red]")
        raise typer.Exit(code=2)

    vs = _build_variants()
    # probe plan: each defect variant gets its own section and its own docs; the control
    # (C4) runs on every (doc, section) pair the defect variants used, so C4 is a paired
    # comparison against the SAME text with only the schema changed.
    plan: list[tuple[str, str, str]] = []  # (variant, doc, kind)
    for var, kind in VARIANT_SECTION.items():
        for doc in CALIB_DOCS[kind]:
            plan.append((var, doc, kind))
    for kind, docs in CALIB_DOCS.items():
        for doc in docs:
            plan.append(("C4", doc, kind))

    console.print(f"probes: {len(plan)} | models: {len(PANEL)} | calls: {len(plan)*len(PANEL)}")
    if dry_run:
        for var, doc, kind in plan:
            label, body = _section_text(doc, kind)
            console.print(f"  {var} {kind:<10} {len(body):>7,} chars  {doc[:46]}  [{label[:40]}]")
        return

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    outdir = RUNS_DIR / f"{run_id}-gate-calibration"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "prompt.txt").write_text(SYSTEM_PROMPT)
    (outdir / "panel.json").write_text(
        json.dumps(
            {
                "panel": list(PANEL),
                "thresholds": {"detect_min": DETECT_MIN, "fp_max": FP_MAX, "per_variant": 15},
                "calib_docs": {k: list(v) for k, v in CALIB_DOCS.items()},
                "variant_section": VARIANT_SECTION,
                "schema_version": SCHEMA_VERSION,
            },
            indent=2,
        )
    )

    tasks = []
    for var, doc, kind in plan:
        label, body = _section_text(doc, kind)
        for model in PANEL:
            tasks.append((var, doc, kind, label, body, model))

    t0 = time.time()
    verdicts: list[Verdict] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {
            ex.submit(_call, model, vs[var], label, body, key): (var, doc, kind)
            for var, doc, kind, label, body, model in tasks
        }
        for i, fut in enumerate(futs, 1):
            v = fut.result()
            var, doc, kind = futs[fut]
            v.variant, v.doc_id, v.kind = var, doc, kind
            verdicts.append(v)
            mark = "FLAG" if v.flagged else "  - "
            console.print(
                f"[{i:>2}/{len(tasks)}] {var} {kind:<10} {v.model.split('/')[-1]:<26} "
                f"{mark} ({v.n_unrepresentable}u/{v.n_unsupported}s) {v.latency_s:5.1f}s"
                + (f" [red]{v.error[:60]}[/red]" if v.error else "")
            )

    _report(verdicts, outdir, time.time() - t0, max_usd)


def _report(verdicts: list[Verdict], outdir: Path, dt: float, max_usd: float) -> None:
    with (outdir / "verdicts.jsonl").open("w") as fh:
        for v in verdicts:
            fh.write(json.dumps(v.__dict__, default=str) + "\n")

    errors = [v for v in verdicts if not v.ok]
    console.print(
        f"\n{len(verdicts)} verdicts in {dt/60:.1f} min, {len(errors)} errors, "
        f"{sum(v.prompt_tokens for v in verdicts):,} prompt / "
        f"{sum(v.completion_tokens for v in verdicts):,} completion tokens, "
        f"${sum(v.cost for v in verdicts):.2f}"
    )
    if errors:
        for v in errors[:10]:
            console.print(f"  [red]{v.variant} {v.kind} {v.model}: {v.error[:110]}[/red]")

    console.print("\n[bold]Detection rates (pre-registered thresholds)[/bold]")
    results: dict[str, bool] = {}
    for var in ("C1", "C2", "C3"):
        vs = [v for v in verdicts if v.variant == var and v.ok]
        n = len(vs)
        flagged = sum(1 for v in vs if v.flagged)
        ok = flagged >= DETECT_MIN and n >= DETECT_MIN
        results[var] = ok
        console.print(
            f"  [{('green' if ok else 'red')}]{var} {flagged}/{n} flagged[/] "
            f"(need >= {DETECT_MIN}/{DETECT_MIN})"
        )
    for kind in ("risk", "financials", "objects"):
        vs = [v for v in verdicts if v.variant == "C4" and v.kind == kind and v.ok]
        n = len(vs)
        flagged = sum(1 for v in vs if v.flagged)
        ok = flagged <= FP_MAX and n >= DETECT_MIN
        results[f"C4:{kind}"] = ok
        console.print(
            f"  [{('green' if ok else 'red')}]C4/{kind:<10} {flagged}/{n} flagged[/] "
            f"(need <= {FP_MAX}/{DETECT_MIN})"
        )

    passed = all(results.values())
    console.print(
        "\n[bold green]PANEL IS CALIBRATED — its verdict on the 20 gate documents has "
        "authority.[/bold green]"
        if passed
        else "\n[bold red]PANEL FAILED CALIBRATION — it has no authority. The D31 gate is "
        "void until the panel (or the protocol) is fixed.[/bold red]"
    )
    (outdir / "calibration.json").write_text(
        json.dumps(
            {
                "passed": passed,
                "results": results,
                "thresholds": {"detect_min": DETECT_MIN, "fp_max": FP_MAX},
                "errors": len(errors),
                "cost_usd": round(sum(v.cost for v in verdicts), 4),
            },
            indent=2,
        )
    )
    console.print(f"wrote {outdir}")


if __name__ == "__main__":
    app()
