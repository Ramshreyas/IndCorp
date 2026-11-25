#!/usr/bin/env python3
"""P2 — batch-parse the corpus with Docling (D27), resumable and parallel.

    python scripts/09_parse_batch.py --workers 6             # full corpus
    python scripts/09_parse_batch.py --limit 10 --workers 2  # smoke test
    python scripts/09_parse_batch.py --dry-run               # list what would run

Parses every in-corpus document (born-digital or partial — exclusions are already out)
once, writing `data/parsed/<doc_id>/document.{md,json}`. Idempotent: a document whose
`document.json` already exists is skipped, so the run can be killed and restarted at any
point without redoing work.

Each worker loads its own Docling converter (models are process-local), so worker count
is bounded by RAM, not by anything shared. ~4 threads/worker on a 20-core box means
5-6 workers saturate CPU without oversubscribing.
"""

from __future__ import annotations

import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.manifest import Manifest
from indcorp.ingest.parse import parse_pdf_path, write_parsed

app = typer.Typer(add_completion=False, help=__doc__, no_args_is_help=True)
console = Console()

# Progress goes to a log file when run unattended; force line-buffering so `+` lines
# are visible in `tail -f` instead of sitting in a block buffer until exit.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)


def _is_done(out_dir: Path) -> bool:
    # `write_parsed` renames document.json into place atomically, so existence is a
    # reliable "completed" marker (a crash leaves only the .tmp, never a partial final).
    return (out_dir / "document.json").exists()


def _parse_one(job: tuple[str, Path, Path]) -> dict:
    doc_id, pdf_path, out_dir = job
    try:
        doc = parse_pdf_path(pdf_path, doc_id=doc_id)
        write_parsed(doc, out_dir)
        return {"doc_id": doc_id, "status": "ok", "pages": doc.page_count, "tables": len(doc.tables)}
    except Exception as exc:  # a bad PDF must not kill the batch
        return {"doc_id": doc_id, "status": "error", "error": f"{type(exc).__name__}: {exc}"}


@app.command()
def run(
    workers: int = typer.Option(6, "--workers", help="Parallel worker processes."),
    limit: int = typer.Option(0, "--limit", help="Max docs to parse; 0 = all."),
    manifest_path: Path = typer.Option(Path("data/manifest.jsonl"), "--manifest"),
    out_dir: Path = typer.Option(Path("data/parsed"), "--out-dir"),
    dry_run: bool = typer.Option(False, "--dry-run", help="List jobs and exit."),
) -> None:
    """Parse the corpus in parallel. Idempotent — safe to kill and restart."""
    manifest = Manifest.load(manifest_path)
    jobs: list[tuple[str, Path, Path]] = []
    for rec in manifest.corpus():
        pdf = Path("data") / rec.local_path
        if not pdf.exists():
            continue
        target = out_dir / rec.doc_id
        if _is_done(target):
            continue
        jobs.append((rec.doc_id, pdf, target))

    if limit:
        jobs = jobs[:limit]

    console.print(
        f"corpus: {len(manifest.corpus())} in-corpus docs; "
        f"{len(jobs)} to parse (already-done skipped)"
    )

    if dry_run:
        for doc_id, _, _ in jobs:
            console.print(f"  [dim]{doc_id}[/dim]")
        return

    if not jobs:
        console.print("nothing to do")
        return

    ok = err = 0
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as ex:
        futures = [ex.submit(_parse_one, j) for j in jobs]
        for fut in as_completed(futures):
            r = fut.result()
            if r["status"] == "ok":
                ok += 1
                console.print(f"[green]+[/green] {r['doc_id']} ({r['pages']}pp, {r['tables']} tables)")
            else:
                err += 1
                console.print(f"[red]-[/red] {r['doc_id']}: {r['error']}")

    dt = time.time() - t0
    console.print(f"done: {ok} ok, {err} errors in {dt / 60:.1f} min")


if __name__ == "__main__":
    app()
