#!/usr/bin/env python3
"""P1 — snapshot the corpus and write the manifest.

    python scripts/01_snapshot.py adapters
    python scripts/01_snapshot.py fetch --adapter sebi --out data/manifest.jsonl
    python scripts/01_snapshot.py stats --manifest data/manifest.jsonl

The `fetch` path is intentionally inert until the source adapters in
`src/indcorp/ingest/sources.py` have been verified against the live sites — see
AGENTS.md, "Status". Running it today tells you so rather than half-working.
"""

from __future__ import annotations

import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest import DocumentRecord, DocType, Manifest, PoliteFetcher  # noqa: E402
from indcorp.ingest.sources import ADAPTERS  # noqa: E402

app = typer.Typer(add_completion=False, help=__doc__)
console = Console()


def _adapter_ready(cls: type) -> bool:
    """An adapter is 'ready' only if discover() yields something without raising."""
    try:
        next(iter(cls().discover()))
        return True
    except StopIteration:
        return True
    except NotImplementedError:
        return False
    except Exception:
        return False


@app.command()
def adapters() -> None:
    """List registered source adapters and whether they are implemented."""
    table = Table("adapter", "index url", "status")
    for name, cls in ADAPTERS.items():
        table.add_row(name, cls.index_url, "ready" if _adapter_ready(cls) else "stub (verify at P1)")
    console.print(table)


@app.command()
def fetch(
    adapter: str = typer.Option("sebi", help="Adapter key; see `adapters`."),
    out: Path = typer.Option(Path("data/manifest.jsonl"), help="Manifest output path."),
    limit: int = typer.Option(5, help="Max documents to fetch in this run."),
    delay: float = typer.Option(2.0, help="Seconds between requests to one host."),
) -> None:
    """Discover and download documents, appending to the manifest."""
    if adapter not in ADAPTERS:
        raise typer.BadParameter(f"unknown adapter {adapter!r}; have {sorted(ADAPTERS)}")

    manifest = Manifest.load(out)
    with PoliteFetcher(delay_s=delay) as fetcher:
        cls = ADAPTERS[adapter]
        try:
            candidates = list(cls().discover())  # type: ignore[call-arg]
        except NotImplementedError as exc:
            console.print(f"[yellow]{adapter} adapter is a stub:[/yellow] {exc}")
            console.print("Confirm the live page shape first — see AGENTS.md Status.")
            raise typer.Exit(code=2) from exc

        for cand in candidates[:limit]:
            result = fetcher.fetch(cand.url)
            doc_id, slug = DocumentRecord.build_identity(
                cand.issuer_name, cand.filing_date, cand.doc_type
            )
            rel = Path("archive") / slug / f"{doc_id}.pdf"
            target = Path("data") / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result.body)

            manifest.add(
                DocumentRecord(
                    doc_id=doc_id,
                    issuer_name=cand.issuer_name,
                    issuer_slug=slug,
                    doc_type=cand.doc_type if cand.doc_type != DocType.UNKNOWN else DocType.DRHP,
                    filing_date=cand.filing_date,
                    source_url=cand.url,
                    source_site=cand.source_site,
                    http_status=result.status,
                    sha256=result.sha256,
                    size_bytes=len(result.body),
                    local_path=str(rel),
                    content_type=result.content_type,
                )
            )
            console.print(f"[green]+[/green] {doc_id} ({result.size_kb} KB)")

    manifest.save(out)
    console.print(f"manifest: {len(manifest)} documents -> {out}")


@app.command()
def stats(manifest_path: Path = typer.Option(Path("data/manifest.jsonl"), "--manifest")) -> None:
    """Summarise a manifest."""
    m = Manifest.load(manifest_path)
    table = Table("metric", "value")
    for key, value in m.stats().items():
        table.add_row(key, str(value))
    console.print(table)


if __name__ == "__main__":
    app()
