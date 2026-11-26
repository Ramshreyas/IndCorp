"""P2 — born-digital PDF → structured text via Docling (D27).

This is the parsing layer that sits between the P1 snapshot (PDFs + manifest) and
P3 schema extraction. Its job, in order of importance:

1. Convert a born-digital PDF to markdown (the primary text artifact).
2. Preserve **page provenance** for every text chunk and table, so P3 can emit
   `evidence.quote` + page numbers (AGENTS.md rule 9: a span with no quote is
   worthless).
3. Recover tables as 2D string grids, not flattened text — restated financials and
   use-of-proceeds tables are the highest-value, hardest part (roadmap P2).

Born-digital only (D30): OCR is disabled. Documents whose text layer is absent are
excluded at P1 and never reach this layer; `text_layer=partial` documents still parse
(born-digital pages carry text), but any image-only page will come back empty.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

_LOCK = threading.Lock()
_CONVERTER = None


def _get_converter():
    """A process-wide Docling converter. Building it loads the layout/table models, so
    it is a lazy singleton: a corpus run reuses it rather than paying the load per doc."""
    global _CONVERTER
    if _CONVERTER is None:
        with _LOCK:
            if _CONVERTER is None:
                from docling.datamodel.base_models import InputFormat
                from docling.datamodel.pipeline_options import PdfPipelineOptions
                from docling.document_converter import DocumentConverter, PdfFormatOption

                # Born-digital only (D30): no OCR path, so do not initialise RapidOCR.
                # do_table_structure stays on — table recovery is the point of P2.
                opts = PdfPipelineOptions(
                    do_ocr=False,
                    do_table_structure=True,
                    generate_page_images=False,
                    generate_picture_images=False,
                )
                _CONVERTER = DocumentConverter(
                    format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
                )
    return _CONVERTER


@dataclass
class ParsedTable:
    """A recovered table, as a 2D grid of strings with provenance."""

    page_no: int
    caption: str = ""
    grid: list[list[str]] = field(default_factory=list)

    @property
    def n_rows(self) -> int:
        return len(self.grid)

    @property
    def n_cols(self) -> int:
        return max((len(r) for r in self.grid), default=0)


@dataclass
class ParsedDocument:
    """The structured output of one PDF.

    `pages` is reading-order text per page (provenance for P3). `markdown` is the
    full-document markdown with pipe tables, for the text pipeline and human review.
    `tables` are the recovered 2D grids, keyed by page.
    """

    doc_id: str
    page_count: int = 0
    sha256: str = ""
    markdown: str = ""
    pages: list[tuple[int, str]] = field(default_factory=list)  # (page_no, text)
    tables: list[ParsedTable] = field(default_factory=list)

    def text_for_page(self, page_no: int) -> str:
        return "\n".join(t for p, t in self.pages if p == page_no)


def to_dict(doc: ParsedDocument) -> dict:
    """A stable JSON shape for the parser output (feeds P3)."""
    return {
        "doc_id": doc.doc_id,
        "sha256": doc.sha256,
        "page_count": doc.page_count,
        "pages": [{"page_no": p, "text": t} for p, t in doc.pages],
        "tables": [
            {"page_no": t.page_no, "caption": t.caption, "grid": t.grid} for t in doc.tables
        ],
    }


def write_parsed(doc: ParsedDocument, out_dir: Path) -> None:
    """Write `document.md` + `document.json` atomically (crash-safe / resumable).

    Both files are written to a `.tmp` sibling and renamed into place, so a crash
    mid-write can only leave a `.tmp`, never a half-written final file. Existence of
    `document.json` is therefore a reliable "already parsed" marker for the batch run.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    md_tmp = out_dir / "document.md.tmp"
    json_tmp = out_dir / "document.json.tmp"
    md_tmp.write_text(doc.markdown)
    json_tmp.write_text(json.dumps(to_dict(doc), ensure_ascii=False, indent=2))
    os.replace(md_tmp, out_dir / "document.md")
    os.replace(json_tmp, out_dir / "document.json")


def _grid_from_table(t) -> list[list[str]]:
    """Rebuild a table's 2D grid from its raw cells, **keeping the header row**.

    `TableItem.export_to_dataframe()` uses the header cells as the pandas *column
    index*, so `df.values` silently drops the header row. On a restated financials
    statement that is fatal downstream: without the header you cannot tell which
    column is which period. Measured 2026-11-26 on Akums p258 — the raw table is a
    correct 42x7 with a full 'Particulars | Notes | Six months ended … | Year ended …'
    header, but the old extractor emitted 41 rows starting at 'Revenue from operations'.

    Reconstructing from `data.table_cells` keeps every row, header included. Spanned
    cells (row_span/col_span > 1) keep their text in the anchor cell and leave the
    covered cells empty, which preserves column alignment without fabricating repeats.
    """
    data = t.data
    n_rows = data.num_rows
    n_cols = data.num_cols
    if n_rows <= 0 or n_cols <= 0:
        return []
    grid: list[list[str]] = [['' for _ in range(n_cols)] for _ in range(n_rows)]
    for cell in data.table_cells:
        r = cell.start_row_offset_idx
        c = cell.start_col_offset_idx
        if not (0 <= r < n_rows and 0 <= c < n_cols):
            continue
        grid[r][c] = (cell.text or '').strip()
    return grid


def _table_grid(t, doc) -> list[list[str]]:  # type: ignore[no-untyped-def]
    """Prefer the raw-cell grid (keeps the header); fall back to the dataframe."""
    try:
        grid = _grid_from_table(t)
        if grid:
            return grid
    except Exception:  # older/newer docling shape — fall through
        pass
    try:
        df = t.export_to_dataframe(doc=doc)
    except TypeError:  # older signature without `doc`
        df = t.export_to_dataframe()
    # Keep the header row too: prepend the column names as a row.
    body = df.astype(str).fillna('').values.tolist()
    return [[str(c) for c in df.columns], *body]


def parse_pdf_bytes(body: bytes, *, doc_id: str = "") -> ParsedDocument:
    """Convert PDF bytes to a `ParsedDocument`.

    Raises `ValueError` on unopenable input rather than half-producing output; the
    P1 probe already gates what reaches this layer, so a failure here is a bug.
    """
    converter = _get_converter()
    # Docling accepts bytes via a temp file; passing a path is the stable path.
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as fh:
        fh.write(body)
        tmp_path = fh.name
    try:
        result = converter.convert(tmp_path)
        doc = result.document
        return _to_parsed(doc, doc_id=doc_id, sha256=hashlib.sha256(body).hexdigest())
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def parse_pdf_path(path: str | Path, *, doc_id: str = "") -> ParsedDocument:
    """Convert a PDF file on disk."""
    converter = _get_converter()
    doc = converter.convert(str(path)).document
    body = Path(path).read_bytes()
    return _to_parsed(doc, doc_id=doc_id or Path(path).stem, sha256=hashlib.sha256(body).hexdigest())


def _to_parsed(doc, *, doc_id: str, sha256: str) -> ParsedDocument:
    d = doc.export_to_dict()

    # Text, grouped by page in reading order. `texts` is already in reading order;
    # `prov[0].page_no` is the page the text sits on.
    pages: list[tuple[int, str]] = []
    seen_pages: dict[int, list[str]] = {}
    for item in d.get("texts", []):
        prov = item.get("prov") or []
        page_no = prov[0].get("page_no") if prov else None
        if page_no is None:
            continue
        text = (item.get("orig") or "").strip()
        if not text:
            continue
        if page_no not in seen_pages:
            seen_pages[page_no] = []
        seen_pages[page_no].append(text)
    for page_no in sorted(seen_pages):
        pages.append((page_no, "\n".join(seen_pages[page_no])))

    # Tables, as 2D string grids with provenance.
    tables: list[ParsedTable] = []
    for t in doc.tables:
        prov = t.prov or []
        page_no = prov[0].page_no if prov else None
        if page_no is None:
            continue
        try:
            grid = _table_grid(t, doc)
        except Exception:  # a bad table must not lose the whole document
            grid = []
        tables.append(
            ParsedTable(
                page_no=page_no,
                caption=(t.caption_text(doc) if t.caption_text else ""),
                grid=grid,
            )
        )

    return ParsedDocument(
        doc_id=doc_id,
        page_count=len(doc.pages),
        sha256=sha256,
        markdown=doc.export_to_markdown(),
        pages=pages,
        tables=tables,
    )
