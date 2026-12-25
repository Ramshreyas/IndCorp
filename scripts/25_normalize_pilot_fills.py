#!/usr/bin/env python3
"""Normalise the five O25 pilot fills before the submission gate (session 17).

The vendor typed printed-folio page numbers while the teacher reference and the dossier's
`source.pdf#page=N` links use the PDF page index (`page_no`). The two agree on the cover (page 1)
and differ by a constant per document — the front-matter count before the first numbered footer.
This script applies that offset plus the three hand-checked corrections recorded in
`docs/gold/FINDINGS-pilot-fills-2026-12-23.md` (and session 16's agreed typo fix), and writes a
normalised copy — the raw `.fill.json` in `~/Downloads/fills-shivakumar-ca/` is never touched.

    python scripts/25_normalize_pilot_fills.py \
        --source ~/Downloads/fills-shivakumar-ca \
        --out runs/<date>-normalize-pilot-fills

`value_crore` is *not* handled here — it is auto-derived at import in
`scripts/23_gold_entry.py::_parse_value` (INR + known unit only). Placeholder-vs-gap
reconciliation ("placeholder wins") is also done at import in `reconstruct_gold_label`.
"""

from __future__ import annotations

import json
import typing
from pathlib import Path

import typer
from rich.console import Console

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()

# OBSERVED per-doc front-matter offset (page_no = printed folio + offset). Verified by matching
# every evidenced quote against the parsed page text/tables (see session 16/17 notes).
PAGE_OFFSET: dict[str, int] = {
    "bajaj-housing-finance-limited_2024-06-14_drhp_v1": 5,
    "bazaar-style-retail-limited_2024-03-18_drhp_v1": 0,  # printed folio == page_no
    "belstar-microfinance-limited_2024-05-06_drhp_v1": 4,
    "le-travenues-technology-limited_2024-02-15_drhp_v1": 5,
    "waaree-energies-limited_2024-01-02_drhp_v1": 4,
}

# Hand-checked, one-off corrections (OBSERVED in the raw fills). Each is applied only when the
# recorded "before" state matches, so a changed fill fails loudly instead of silently drifting.
LE_TRAVENUES = "le-travenues-technology-limited_2024-02-15_drhp_v1"
WAAREE = "waaree-energies-limited_2024-01-02_drhp_v1"

# Vendor-confirmed typo (2026-12-23): FY2021 revenue 1,355.6 -> 1,355.66. Fix source_value and
# the matching source_repr; keep the raw fill untouched and record it in the label notes.
TYPO_CORRECTION = {
    LE_TRAVENUES: {
        "path": "financials[0].years[3].revenue_crore",
        "source_value_before": "1,355.6",
        "source_value_after": "1,355.66",
        "source_repr_before": "1,355.6",
        "source_repr_after": "1,355.66",
        "note": "agreed correction: financials[0].years[3].revenue_crore 1,355.6 -> 1,355.66 (vendor-confirmed typo)",
    }
}

# le-travenues: `offer.offer_for_sale_shares` is filled (66,677,674) *and* also recorded as a
# placeholder — a stray. Remove the stray placeholder, keep the value. Pointers are given in the
# fill's dotted form (placeholders are dotted; gaps are slash) and matched by normalisation.
STRAY_PLACEHOLDERS: dict[str, list[str]] = {
    LE_TRAVENUES: ["offer.offer_for_sale_shares"],
}

# shareholding[] is the NON-ZERO distribution (GUIDELINE §6, session 17). Every SEBI summary
# table lists three categories — (A) Promoter, (B) Public, (C) Non-Promoter-Non-Public — and
# prints the zero categories as `-` (or `0`). Those are disclosed-but-empty: omit them — neither
# a row nor a gap ("not_disclosed" is false for a category the table lists).
#
# DROP_ROWS: annotators who *added* a zero-category row (waaree gap-marked it, belstar wrote `0`).
# DROP_GAPS: zero categories the annotators *gap-marked* instead (bajaj/bazaar/le-travenues).
DROP_ROWS: dict[str, list[str]] = {
    WAAREE: ["capital_structure.shareholding[2].holder_category"],
    "belstar-microfinance-limited_2024-05-06_drhp_v1": [
        "capital_structure.shareholding[2].holder_category",
        "capital_structure.shareholding[2].pre_issue_pct",
    ],
}
DROP_GAPS: dict[str, list[str]] = {
    WAAREE: ["/capital_structure/shareholding/2/pre_issue_pct"],
    "bajaj-housing-finance-limited_2024-06-14_drhp_v1": [
        "/capital_structure/shareholding/1/holder_category",
        "/capital_structure/shareholding/1/pre_issue_pct",
        "/capital_structure/shareholding/2/holder_category",
        "/capital_structure/shareholding/2/pre_issue_pct",
    ],
    "bazaar-style-retail-limited_2024-03-18_drhp_v1": [
        "/capital_structure/shareholding/2/holder_category",
        "/capital_structure/shareholding/2/pre_issue_pct",
    ],
    "le-travenues-technology-limited_2024-02-15_drhp_v1": [
        "/capital_structure/shareholding/1/holder_category",
        "/capital_structure/shareholding/1/pre_issue_pct",
        "/capital_structure/shareholding/2/holder_category",
        "/capital_structure/shareholding/2/pre_issue_pct",
    ],
}


def _offset_page(page: typing.Any, k: int) -> typing.Any:
    """Add the offset to a page field, preserving its original JSON type (int vs str)."""
    if page in (None, ""):
        return page
    n = int(page)
    if n <= 1 or k == 0:
        return page
    shifted = n + k
    return str(shifted) if isinstance(page, str) else shifted


def _norm_ptr(p: str) -> str:
    """Normalise a pointer to slash form (`a.b[0]` -> `/a/b/0`); `/a/b` passes through."""
    s = (p or "").strip()
    if s.startswith("/"):
        return s
    import re

    if re.fullmatch(r"[A-Za-z_]\w*(\[\d+\])?(\.[A-Za-z_]\w*(\[\d+\])?)*", s):
        segs = re.findall(r"[A-Za-z_]\w*|\[\d+\]", s)
        return "/" + "/".join(seg.replace("[", "").replace("]", "") for seg in segs)
    return s


def _normalise_doc(doc: dict) -> list[str]:
    doc_id = doc.get("doc_id") or ""
    offset = PAGE_OFFSET.get(doc_id)
    if offset is None:
        raise KeyError(f"no page offset recorded for {doc_id!r}")
    changes: list[str] = []

    n_rows = 0
    for r in doc.get("rows", []):
        pg = r.get("page")
        if pg not in (None, ""):
            new = _offset_page(pg, offset)
            if new != pg:
                r["page"] = new
                n_rows += 1
    n_ph = 0
    for ph in doc.get("placeholders", []):
        pg = ph.get("page")
        if pg not in (None, ""):
            new = _offset_page(pg, offset)
            if new != pg:
                ph["page"] = new
                n_ph += 1
    if n_rows or n_ph or offset:
        changes.append(f"page numbers normalised printed-folio -> page_no (offset +{offset}; {n_rows} rows, {n_ph} placeholders)")

    # --- one-off corrections -------------------------------------------------
    typo = TYPO_CORRECTION.get(doc_id)
    if typo:
        target = typo["path"]
        for r in doc.get("rows", []):
            if r.get("path") == target and isinstance(r.get("value"), dict):
                v = r["value"]
                assert v.get("source_value") == typo["source_value_before"], (
                    f"{target}: expected source_value {typo['source_value_before']!r}, got {v.get('source_value')!r}"
                )
                v["source_value"] = typo["source_value_after"]
                if v.get("source_repr") == typo["source_repr_before"]:
                    v["source_repr"] = typo["source_repr_after"]
                changes.append(typo["note"])
                break
        else:
            raise AssertionError(f"{doc_id}: typo correction target {target!r} not found in rows")

    def _is_path(pointer: str) -> bool:
        p = _norm_ptr(pointer)
        return p.startswith("/") and len(p) > 1

    for ptr in STRAY_PLACEHOLDERS.get(doc_id, []):
        target = _norm_ptr(ptr)
        kept: list[dict] = []
        dropping = False
        removed = 0
        for ph in doc.get("placeholders", []):
            raw = str(ph.get("pointer") or "").strip()
            if dropping and not _is_path(raw):
                # wrapped continuation line belonging to the removed placeholder
                removed += 1
                continue
            dropping = False
            if _norm_ptr(raw) == target:
                dropping = True
                removed += 1
                continue
            kept.append(ph)
        if removed:
            doc["placeholders"] = kept
            changes.append(
                f"removed stray placeholder on filled row {ptr} (+{removed - 1} wrapped continuation line(s))"
            )

    for path in DROP_ROWS.get(doc_id, []):
        before = len(doc.get("rows", []))
        doc["rows"] = [r for r in doc.get("rows", []) if r.get("path") != path]
        assert len(doc["rows"]) == before - 1, f"{doc_id}: expected to drop exactly one row {path}"
        changes.append(f"dropped zero-holding row {path} (matches teacher; FINDINGS §3)")

    for ptr in DROP_GAPS.get(doc_id, []):
        before = len(doc.get("gaps", []))
        doc["gaps"] = [
            g for g in doc.get("gaps", [])
            if (g.get("pointer") or g.get("path", "")).strip().lstrip("/") != ptr.lstrip("/")
        ]
        assert len(doc["gaps"]) == before - 1, f"{doc_id}: expected to drop exactly one gap {ptr}"
        changes.append(f"dropped gap for zero-holding category {ptr} (disclosed as '-'/0, not 'not_disclosed')")

    # Record the changes in the label notes (truncated by the importer to 2000 chars).
    note = "normalise-pilot-fills: " + "; ".join(changes)
    existing = (doc.get("notes") or "").strip()
    doc["notes"] = (existing + "\n" + note).strip() if existing else note
    return changes


@app.command()
def run(
    source: str = typer.Option("~/Downloads/fills-shivakumar-ca", "--source"),
    out: str = typer.Option("", "--out", help="output dir (default: runs/<date>-normalize-pilot-fills)"),
) -> None:
    src = Path(source).expanduser()
    if not src.is_dir():
        console.print(f"[red]source dir not found: {src}[/red]")
        raise typer.Exit(1)

    if not out:
        out = f"runs/{__import__('datetime').datetime.now():%Y-%m-%d}-normalize-pilot-fills"
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)

    fills = sorted(src.glob("*.fill.json"))
    if not fills:
        console.print(f"[yellow]no *.fill.json under {src}[/yellow]")
        raise typer.Exit(0)

    for f in fills:
        doc = json.loads(f.read_text())
        changes = _normalise_doc(doc)
        out_path = out_dir / f.name
        out_path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
        console.print(f"[green]✓[/green] {f.name}")
        for c in changes:
            console.print(f"    · {c}")

    console.print(f"\n[b]wrote {len(fills)} normalised fill(s) to {out_dir}[/b]")
    console.print(f'next: python scripts/24_submit_gold.py --dry-run --glob "{out_dir}/*.fill.json"')


if __name__ == "__main__":
    app()
