#!/usr/bin/env python3
"""Benchmark ingestion-VLM candidates on table-heavy RHP pages (O22).

    uv run python scripts/05_vlm_bench.py --tool docling
    uv run python scripts/05_vlm_bench.py --tool qwen --model Qwen/Qwen2.5-VL-72B-Instruct
    uv run python scripts/05_vlm_bench.py --tool olmocr

Each tool transcribes the same 10 stratified table-heavy pages (manifest at
`runs/2026-11-20-vlm-bench/pages/manifest.json`) into GitHub-flavored markdown.
Output lands at `runs/2026-11-20-vlm-bench/<tool>/<page_id>.md`, with a JSONL log
recording timing, token usage and errors. Evaluation is a separate pass
(`scripts/06_*`), never folded into the runner — a transcription is a fact, a
verdict on it is a judgement.

Tools:
  docling — local deterministic layout/table-structure library (runs on the
            single-page PDF, i.e. the born-digital text layer + layout models).
  qwen    — Qwen2.5-VL / Qwen3-VL via HF Inference Providers (image input). The
            "Qwen2.5-VL class" from D12. Retries with backoff on upstream 429s.
  olmocr   — allenai/olmOCR-7B-0225-preview served locally via vLLM (image input).

Model ids are never hardcoded decisions (D24): pass --model or set
VLM_BENCH_MODEL. The default is the D12 class representative.
"""

from __future__ import annotations

import base64
import json
import os
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import httpx
import typer
from dotenv import load_dotenv

app = typer.Typer(add_completion=False, pretty_exceptions_show_locals=False)

ROUTER = "https://router.huggingface.co/v1"
RUN_DIR = Path("runs/2026-11-20-vlm-bench")
DEFAULT_QWEN_MODEL = "Qwen/Qwen2.5-VL-72B-Instruct"

SYSTEM_PROMPT = (
    "You are a document parsing assistant. Transcribe the page image into "
    "GitHub-flavored markdown. Render every table as a pipe table with all rows, "
    "columns, header text and numbers exactly as shown, left-to-right and "
    "top-to-bottom. Do not summarize, do not elide rows, do not add commentary. "
    "Output markdown only."
)
USER_PROMPT = "Transcribe this page into markdown, preserving every table and number exactly."


# ---------------------------------------------------------------------------
# Docling
# ---------------------------------------------------------------------------


def run_docling(page: dict) -> tuple[str, dict]:
    import warnings

    warnings.filterwarnings("ignore")
    from docling.document_converter import DocumentConverter

    conv = DocumentConverter()
    src = RUN_DIR / "pages" / "pdf" / f"{page['id']}.pdf"
    started = time.monotonic()
    result = conv.convert(str(src))
    md = result.document.export_to_markdown()
    meta = {"latency_s": round(time.monotonic() - started, 2)}
    return md, meta


# ---------------------------------------------------------------------------
# Qwen VLM (HF Inference Providers)
# ---------------------------------------------------------------------------


def _make_client() -> httpx.Client:
    token = os.getenv("HF_TOKEN", "")
    if not token:
        typer.echo("HF_TOKEN not set (see .env.example).", err=True)
        raise typer.Exit(1)
    return httpx.Client(
        base_url=ROUTER,
        headers={"Authorization": f"Bearer {token}"},
        timeout=httpx.Timeout(600.0),
    )


def run_qwen(
    client: httpx.Client,
    page: dict,
    model: str,
    max_tokens: int,
    temperature: float,
    route: str,
) -> tuple[str, dict]:
    png = (RUN_DIR / "pages" / f"{page['id']}.png").read_bytes()
    data_uri = "data:image/png;base64," + base64.b64encode(png).decode()

    suffix = "" if route == "auto" else f":{route}"
    resolved = model if ":" in model or not suffix else f"{model}{suffix}"

    payload = {
        "model": resolved,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": USER_PROMPT},
                    {"type": "image_url", "image_url": {"url": data_uri}},
                ],
            },
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }

    last: Exception | None = None
    started = time.monotonic()
    for attempt in range(5):
        try:
            resp = client.post("/chat/completions", json=payload)
            if resp.status_code == 429:
                raise httpx.HTTPStatusError(
                    f"429 {resp.text[:160]}", request=resp.request, response=resp
                )
            resp.raise_for_status()
            data = resp.json()
            msg = data["choices"][0]["message"]
            text = msg.get("content") or msg.get("reasoning") or ""
            meta = {
                "model": resolved,
                "latency_s": round(time.monotonic() - started, 2),
                "prompt_tokens": (data.get("usage") or {}).get("prompt_tokens"),
                "completion_tokens": (data.get("usage") or {}).get("completion_tokens"),
                "attempts": attempt + 1,
            }
            return text, meta
        except httpx.HTTPStatusError as exc:
            last = exc
            if attempt == 4:
                break
            time.sleep(5 * (2**attempt))
        except httpx.HTTPError as exc:
            last = exc
            if attempt == 4:
                break
            time.sleep(5 * (2**attempt))
    raise last if last else RuntimeError("request failed")


# ---------------------------------------------------------------------------
# olmOCR (local vLLM) — placeholder until the server is up
# ---------------------------------------------------------------------------


def run_olmocr(client: httpx.Client, page: dict, max_tokens: int) -> tuple[str, dict]:
    """olmOCR is served locally, not through HF Inference Providers.

    The vLLM OpenAI-compatible server exposes `/v1/chat/completions` with the
    olmOCR prompt template baked into the model's chat template; we send the page
    image and read back the markdown.
    """
    png = (RUN_DIR / "pages" / f"{page['id']}.png").read_bytes()
    data_uri = "data:image/png;base64," + base64.b64encode(png).decode()
    payload = {
        "model": "olmocr",
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Render the page as markdown."},
                    {"type": "image_url", "image_url": {"url": data_uri}},
                ],
            }
        ],
        "max_tokens": max_tokens,
        "temperature": 0.0,
    }
    started = time.monotonic()
    resp = client.post("/chat/completions", json=payload)
    resp.raise_for_status()
    data = resp.json()
    msg = data["choices"][0]["message"]
    text = msg.get("content") or ""
    meta = {"latency_s": round(time.monotonic() - started, 2)}
    return text, meta


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


@app.command()
def main(
    tool: Annotated[str, typer.Argument(help="docling | qwen | olmocr")],
    model: Annotated[
        str | None, typer.Option("--model", "-m", help="Model repo id (qwen/olmocr).")
    ] = None,
    route: Annotated[
        str, typer.Option("--route", help="HF/OpenRouter routing suffix (auto|cheapest|fastest).")
    ] = "auto",
    max_tokens: Annotated[int, typer.Option("--max-tokens", help="Max output tokens.")] = 6000,
    temperature: Annotated[float, typer.Option("--temperature", min=0.0, max=2.0)] = 0.0,
    limit: Annotated[int, typer.Option("--limit", help="Only run the first N pages (0=all).")] = 0,
    page_id: Annotated[
        str | None, typer.Option("--page", help="Run only one page id (e.g. JSW_Cement_RHP_p350).")
    ] = None,
    olmocr_url: Annotated[
        str, typer.Option("--olmocr-url", help="Local vLLM base URL for olmOCR.")
    ] = "http://localhost:8000/v1",
) -> None:
    load_dotenv(".env")

    if tool not in {"docling", "qwen", "olmocr"}:
        typer.echo("tool must be docling | qwen | olmocr", err=True)
        raise typer.Exit(1)

    manifest = json.loads((RUN_DIR / "pages" / "manifest.json").read_text())
    if page_id:
        manifest = [m for m in manifest if m["id"] == page_id]
        if not manifest:
            typer.echo(f"page {page_id!r} not in manifest", err=True)
            raise typer.Exit(1)
    if limit:
        manifest = manifest[:limit]

    out_dir = RUN_DIR / tool
    out_dir.mkdir(exist_ok=True)

    client = None
    if tool == "qwen":
        client = _make_client()
    elif tool == "olmocr":
        client = httpx.Client(base_url=olmocr_url, timeout=httpx.Timeout(600.0))

    resolved_model = model or (DEFAULT_QWEN_MODEL if tool == "qwen" else "olmocr")

    log_path = RUN_DIR / f"{tool}.jsonl"
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    typer.echo(f"tool={tool} model={resolved_model} pages={len(manifest)} run={run_id}\n")

    with log_path.open("a") as log:
        for page in manifest:
            started = time.monotonic()
            try:
                if tool == "docling":
                    md, meta = run_docling(page)
                elif tool == "qwen":
                    md, meta = run_qwen(
                        client, page, resolved_model, max_tokens, temperature, route
                    )
                else:
                    md, meta = run_olmocr(client, page, max_tokens)
                (out_dir / f"{page['id']}.md").write_text(md)
                status = "ok"
                error = ""
            except Exception as exc:
                md, meta, status, error = (
                    "",
                    {"latency_s": round(time.monotonic() - started, 2)},
                    "error",
                    str(exc)[:400],
                )

            row = {
                "run_id": run_id,
                "page": page["id"],
                "tool": tool,
                "model": resolved_model,
                "status": status,
                "error": error,
                "chars": len(md),
                "wall_s": round(time.monotonic() - started, 2),
                **meta,
            }
            log.write(json.dumps(row) + "\n")
            log.flush()
            tag = "OK" if status == "ok" else "ERROR"
            extra = f" ({meta.get('completion_tokens', '')} tok, {meta.get('latency_s', '')}s)"
            typer.echo(
                f"  [{tag}] {page['id']} {len(md)} chars{extra if status == 'ok' else ''} {error}"
            )

    typer.echo(f"\noutput: {out_dir}/ · log: {log_path}")


if __name__ == "__main__":
    app()
