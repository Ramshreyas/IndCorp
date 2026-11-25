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
from datetime import date
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest import DocType, DocumentRecord, Manifest, PoliteFetcher
from indcorp.ingest.manifest import ExclusionReason, TextLayer
from indcorp.ingest.sources import ADAPTERS

app = typer.Typer(add_completion=False, help=__doc__)
console = Console()

# A page below this many characters is treated as having no usable text layer. Scanned
# pages yield ~0; a born-digital page with a single small table still clears this.
MIN_TEXT_CHARS_PER_PAGE = 25

# Thresholds turning per-page emptiness into a document verdict. Both are JUDGEMENT, not
# observation, recorded here so they can be argued with.
#
# Observed 2026-11-21 on three 2013 DRHPs (386-434pp): 0-2 pages per document fell below
# the character threshold — under 0.6% — which is a cover or divider page, not a scan.
# Classifying 1/434 pages as "partial" made every real filing look mixed, so the ratio,
# not the existence of one sparse page, decides.
ABSENT_PAGE_RATIO = 0.90  # >= 90% of pages empty: a scan, and D30 excludes it
PARTIAL_PAGE_RATIO = 0.02  # > 2% empty: materially mixed, worth flagging


def _adapter_ready(cls: type) -> bool:
    """An adapter is 'ready' once it is verified against the live site (no network)."""
    return bool(getattr(cls, "implemented", False))


def pending_retries(manifest: Manifest) -> list[DocumentRecord]:
    """Records worth a second fetch attempt: failed downloads that have a URL."""
    return sorted(
        (r for r in manifest if r.excluded_reason is ExclusionReason.FETCH_FAILED and r.source_url),
        key=lambda r: r.doc_id,
    )


def probe_pdf(body: bytes) -> tuple[int, TextLayer, list[str]]:
    """Return (page_count, text_layer, notes) for a PDF.

    D30 makes this load-bearing: v1 has no OCR path, so the verdict here decides whether
    a document may enter the corpus at all. The raw evidence (how many pages fell below
    the threshold) goes into `notes` so the call is auditable rather than a bare label.

    A PDF that opens but whose page tree cannot be walked (e.g. a cycle in the page
    tree) is reported as `UNKNOWN` with a `pdf_corrupt` note, keeping the declared page
    count but claiming no verdict for pages that could not be loaded. The caller treats
    `UNKNOWN` as unreadable — a corrupt structure, not a scan — and must not let it
    enter the corpus silently.
    """
    import pymupdf

    try:
        doc = pymupdf.open(stream=body, filetype="pdf")
    except Exception as exc:  # corrupt / not really a PDF
        return 0, TextLayer.UNKNOWN, [f"pdf_unopenable:{type(exc).__name__}:{exc}"]

    try:
        pages = doc.page_count
        if pages == 0:
            return 0, TextLayer.UNKNOWN, ["pdf_zero_pages"]
        sparse = 0
        read = 0
        try:
            for page in doc:
                text = (page.get_text("text") or "").strip()
                read += 1
                if len(text) < MIN_TEXT_CHARS_PER_PAGE:
                    sparse += 1
        except Exception as exc:  # corrupt page tree: opened, but not fully walkable
            notes = [
                f"pdf_corrupt:read {read}/{pages} pages then {type(exc).__name__}: {exc}"
            ]
            if read:
                ratio = sparse / read
                notes.append(
                    f"text_layer:{sparse}/{read} read-pages < {MIN_TEXT_CHARS_PER_PAGE} "
                    f"chars ({ratio:.2%}) — unverified beyond page {read - 1}"
                )
            return pages, TextLayer.UNKNOWN, notes

        ratio = sparse / pages
        if ratio >= ABSENT_PAGE_RATIO:
            layer = TextLayer.ABSENT
        elif ratio > PARTIAL_PAGE_RATIO:
            layer = TextLayer.PARTIAL
        else:
            layer = TextLayer.BORN_DIGITAL
        return (
            pages,
            layer,
            [f"text_layer:{sparse}/{pages} pages < {MIN_TEXT_CHARS_PER_PAGE} chars ({ratio:.2%})"],
        )
    finally:
        doc.close()


@app.command()
def adapters() -> None:
    """List registered source adapters and whether they are implemented."""
    table = Table("adapter", "index url", "status")
    for name, cls in ADAPTERS.items():
        table.add_row(
            name, cls.index_url, "ready" if _adapter_ready(cls) else "stub (verify at P1)"
        )
    console.print(table)


@app.command()
def fetch(
    adapter: str = typer.Option("sebi", help="Adapter key; see `adapters`."),
    out: Path = typer.Option(Path("data/manifest.jsonl"), help="Manifest output path."),
    limit: int = typer.Option(5, help="Max documents to fetch in this run."),
    delay: float = typer.Option(2.0, help="Seconds between requests to one host."),
    from_date: str = typer.Option("", help="Earliest filing date, YYYY-MM-DD."),
    to_date: str = typer.Option("", help="Latest filing date, YYYY-MM-DD."),
) -> None:
    """Discover and download documents, appending to the manifest.

    Documents with no text layer are recorded as excluded, not skipped (D30) — the
    exclusion rate is the number that decides whether born-digital-only was the right
    call, so it has to be visible.
    """
    if adapter not in ADAPTERS:
        raise typer.BadParameter(f"unknown adapter {adapter!r}; have {sorted(ADAPTERS)}")

    try:
        lo = date.fromisoformat(from_date) if from_date else None
        hi = date.fromisoformat(to_date) if to_date else None
    except ValueError as exc:
        raise typer.BadParameter(f"dates must be YYYY-MM-DD: {exc}") from exc
    if lo and hi and lo > hi:
        raise typer.BadParameter("--from-date is after --to-date")

    manifest = Manifest.load(out)
    outside_range = 0

    def on_event(kind: str, payload: dict[str, object]) -> None:
        nonlocal outside_range
        if kind == "row_outside_range":
            outside_range += 1
        elif kind == "discovery_summary":
            outside_range = int(payload.get("rows_outside_range") or 0)  # type: ignore[arg-type]
        elif kind == "paged_past_from_date":
            console.print(
                f"[dim]paged past {from_date} on smid={payload['smid']} — stopping that list[/dim]"
            )

    with PoliteFetcher(delay_s=delay) as fetcher:
        cls = ADAPTERS[adapter]
        try:
            candidates = cls().discover(  # type: ignore[call-arg]
                max_entries=limit,
                from_date=lo,
                to_date=hi,
                on_event=on_event,
            )
        except NotImplementedError as exc:
            console.print(f"[yellow]{adapter} adapter is a stub:[/yellow] {exc}")
            console.print("Confirm the live page shape first — see AGENTS.md Status.")
            raise typer.Exit(code=2) from exc

        # Manual iteration so a transport failure inside `discover` (which yields
        # lazily, mid-page) stops the run with a message instead of a traceback that
        # loses the manifest. Everything already saved stays; re-running resumes.
        cursor = iter(candidates)
        interrupted = ""
        while True:
            try:
                cand = next(cursor)
            except StopIteration:
                break
            except Exception as exc:  # listing or detail page failed for good
                interrupted = f"{type(exc).__name__}: {exc}"
                break

            doc_id, slug = DocumentRecord.build_identity(
                cand.issuer_name, cand.filing_date, cand.doc_type
            )
            rel = Path("archive") / slug / f"{doc_id}.pdf"
            target = Path("data") / rel

            # Declared out of scope by the adapter (corrigendum, public announcement):
            # recorded as excluded and never downloaded. Skipping the fetch is the point
            # — these are 1-page notices, and fetching them made the D30 exclusion rate
            # look like a scanning problem when it was a typing problem.
            if cand.out_of_scope_reason:
                manifest.add(
                    DocumentRecord(
                        doc_id=doc_id,
                        issuer_name=cand.issuer_name,
                        issuer_slug=slug,
                        doc_type=DocType.UNKNOWN,
                        filing_date=cand.filing_date,
                        source_url=cand.url,
                        source_site=cand.source_site,
                        excluded_reason=ExclusionReason.NOT_AN_OFFER_DOCUMENT,
                        notes=[
                            f"out_of_scope:{cand.out_of_scope_reason}",
                            f"listing_label:{cand.listing_label}",
                        ],
                    )
                )
                manifest.save(out)
                console.print(
                    f"[dim]·[/dim] {doc_id} not an offer document ({cand.out_of_scope_reason}), "
                    "not downloaded"
                )
                continue
            try:
                result = fetcher.fetch(cand.url)
            except Exception as exc:  # network / robots — a fact worth recording
                manifest.add(
                    DocumentRecord(
                        doc_id=doc_id,
                        issuer_name=cand.issuer_name,
                        issuer_slug=slug,
                        doc_type=cand.doc_type
                        if cand.doc_type != DocType.UNKNOWN
                        else DocType.DRHP,
                        filing_date=cand.filing_date,
                        source_url=cand.url,
                        source_site=cand.source_site,
                        excluded_reason=ExclusionReason.FETCH_FAILED,
                        notes=[f"fetch_error:{type(exc).__name__}:{exc}"],
                    )
                )
                console.print(f"[red]-[/red] {doc_id} fetch failed: {type(exc).__name__}")
                continue

            if not result.ok:
                manifest.add(
                    DocumentRecord(
                        doc_id=doc_id,
                        issuer_name=cand.issuer_name,
                        issuer_slug=slug,
                        doc_type=cand.doc_type
                        if cand.doc_type != DocType.UNKNOWN
                        else DocType.DRHP,
                        filing_date=cand.filing_date,
                        source_url=cand.url,
                        source_site=cand.source_site,
                        http_status=result.status,
                        excluded_reason=ExclusionReason.FETCH_FAILED,
                        notes=[f"http_status:{result.status}"],
                    )
                )
                console.print(f"[red]-[/red] {doc_id} HTTP {result.status}")
                continue

            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result.body)
            page_count, text_layer, probe_notes = probe_pdf(result.body)
            notes = [f"listing_label:{cand.listing_label}"] if cand.listing_label else []
            notes.extend(probe_notes)

            # D30: no OCR path, so a document without a text layer is recorded as
            # excluded. It keeps its bytes and hash — the fact that it exists is data.
            # UNKNOWN with a declared page count means the PDF opened but its page tree
            # could not be walked (pdf_corrupt) — unreadable, not a scan.
            excluded = None
            if text_layer is TextLayer.ABSENT:
                excluded = ExclusionReason.NO_TEXT_LAYER
            elif page_count == 0 or text_layer is TextLayer.UNKNOWN:
                excluded = ExclusionReason.UNREADABLE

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
                    page_count=page_count,
                    text_layer=text_layer,
                    excluded_reason=excluded,
                    local_path=str(rel),
                    content_type=result.content_type,
                    notes=notes,
                )
            )
            if excluded:
                console.print(
                    f"[yellow]~[/yellow] {doc_id} excluded ({excluded.value}), "
                    f"{page_count}pp, {text_layer.value}"
                )
            else:
                console.print(
                    f"[green]+[/green] {doc_id} ({result.size_kb} KB, {page_count}pp, "
                    f"{text_layer.value})"
                )
            # Save per document, not at the end: a mid-crawl network failure once threw
            # away a whole run. Re-running resumes cheaply because both the fetch cache
            # and the manifest dedupe by sha256 — that is the resume story.
            manifest.save(out)

    manifest.save(out)
    if interrupted:
        console.print(f"[red]crawl interrupted:[/red] {interrupted}")
        console.print(
            f"{len(manifest)} records are saved in {out} — re-run the same command to "
            "resume (fetch cache + sha256 dedupe make it idempotent)."
        )
        raise typer.Exit(code=1)
    if outside_range:
        console.print(
            f"[yellow]warning:[/yellow] {outside_range} listing rows fell outside the "
            "requested window and were filtered locally — the server is not honouring "
            "fromDate/toDate (format unverified), so the local filter is the authority."
        )
    stats = manifest.stats()
    console.print(
        f"manifest: {stats['documents']} records, {stats['in_corpus']} in corpus, "
        f"{stats['excluded']} excluded ({stats['exclusion_rate']:.1%}) -> {out}"
    )


@app.command()
def retry(
    manifest_path: Path = typer.Option(Path("data/manifest.jsonl"), "--manifest"),
    delay: float = typer.Option(1.5, help="Seconds between requests to one host."),
    limit: int = typer.Option(0, help="Max records to retry; 0 means all."),
) -> None:
    """Re-fetch documents recorded as `fetch_failed`.

    A transport blip during a long crawl records a failure and moves on — deliberately,
    since waiting is worse than returning. This is the other half: a cheap, targeted
    second pass over just those URLs, rather than re-paging whole years.
    """
    manifest = Manifest.load(manifest_path)
    pending = pending_retries(manifest)
    if limit:
        pending = pending[:limit]

    if not pending:
        console.print("nothing to retry")
        return
    console.print(f"retrying {len(pending)} record(s)")

    recovered = 0
    with PoliteFetcher(delay_s=delay) as fetcher:
        for rec in pending:
            try:
                result = fetcher.fetch(rec.source_url, force=True)
            except Exception as exc:
                console.print(f"[red]-[/red] {rec.doc_id} still failing: {type(exc).__name__}")
                continue
            if not result.ok:
                console.print(f"[red]-[/red] {rec.doc_id} HTTP {result.status}")
                continue

            page_count, text_layer, probe_notes = probe_pdf(result.body)
            excluded = (
                ExclusionReason.NO_TEXT_LAYER
                if text_layer is TextLayer.ABSENT
                else ExclusionReason.UNREADABLE
                if page_count == 0 or text_layer is TextLayer.UNKNOWN
                else None
            )
            rel = rec.local_path or str(Path("archive") / rec.issuer_slug / f"{rec.doc_id}.pdf")
            target = Path("data") / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result.body)

            kept = [n for n in rec.notes if not n.startswith("fetch_error:")]
            manifest.add(
                rec.model_copy(
                    update={
                        "http_status": result.status,
                        "sha256": result.sha256,
                        "size_bytes": len(result.body),
                        "page_count": page_count,
                        "text_layer": text_layer,
                        "excluded_reason": excluded,
                        "local_path": rel,
                        "content_type": result.content_type,
                        "notes": kept + probe_notes,
                    }
                )
            )
            manifest.save(manifest_path)
            recovered += 1
            console.print(
                f"[green]+[/green] {rec.doc_id} recovered ({page_count}pp, {text_layer.value})"
            )

    manifest.save(manifest_path)
    stats = manifest.stats()
    console.print(
        f"recovered {recovered}/{len(pending)}; {stats['in_corpus']} in corpus, "
        f"{stats['excluded']} excluded -> {manifest_path}"
    )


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
