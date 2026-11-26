#!/usr/bin/env python3
"""P2 — table-recovery accuracy probe: V1-default vs TableFormer V2.

    python scripts/11_table_accuracy.py            # run the bounded probe
    python scripts/11_table_accuracy.py --render    # also render target pages

Measures, per target table, whether the recovered grid carries the same *financial
values* as the page's own text layer — an independent source, so the score is not the
parser grading itself. Restricted to tokens containing a `.` or `,` so years, note
numbers, CIN/DIN and page numbers are excluded; what is left is the money.

Metrics per (table, variant):
  * recall / precision  — bag-level match of normalised financial values against the page
  * merged_cells        — cells holding >=2 values (the row/column-merge failure mode)
  * rows / cols / header — shape and whether a header row survived

This is a measurement (JUDGEMENT on the target set, OBSERVED on the numbers), not the
gold set. Gold stays human (AGENTS.md rule 2); this only decides which table model the
one re-parse should use.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

app = typer.Typer(add_completion=False, help=__doc__, no_args_is_help=True)
console = Console()

# (doc_id, page_no 1-indexed, human label)
TARGETS = [
    ("20-microns-limited_2008-03-25_drhp_v1", 136, "A&L 2008"),
    ("20-microns-limited_2008-03-25_drhp_v1", 137, "P&L 2008"),
    ("aadhar-housing-finance-limited_2021-01-25_drhp_v1", 199, "A&L 2021"),
    ("aadhar-housing-finance-limited_2021-01-25_drhp_v1", 200, "P&L 2021"),
    ("akums-drugs-and-pharmaceuticals-limited_2024-02-13_drhp_v1", 257, "A&L 2024"),
    ("akums-drugs-and-pharmaceuticals-limited_2024-02-13_drhp_v1", 258, "P&L 2024"),
    ("a-one-steels-india-limited_2025-01-10_drhp_v1", 429, "Results 2025"),
]

# A financial value: has a thousands-comma or a decimal point. Excludes years, note
# numbers, CIN/DIN, page numbers — leaving the money.
_FIN = re.compile(r"\(?-?\d[\d,]*(?:\.\d+)?\)?")


def financial_values(text: str) -> list[float]:
    out: list[float] = []
    for tok in _FIN.findall(text):
        if "." not in tok and "," not in tok:
            continue
        neg = tok.startswith("(") and tok.endswith(")")
        t = tok.strip("()").replace(",", "").replace("\u2212", "-").replace("\u2013", "-")
        try:
            v = round(float(t), 2)
        except ValueError:
            continue
        out.append(-v if neg else v)
    return out


def grid_values(grid: list[list[str]]) -> list[float]:
    return financial_values(" ".join(c for row in grid for c in row))


def merged_cells(grid: list[list[str]]) -> int:
    n = 0
    for row in grid:
        for cell in row:
            if len(financial_values(cell)) >= 2:
                n += 1
    return n


def main_table(tables):
    """Largest table on the page by rows*cols."""
    best = None
    for t in tables:
        d = t.data
        score = d.num_rows * d.num_cols
        if best is None or score > best[0]:
            best = (score, d, t)
    return best[2] if best else None


def grid_of(t) -> list[list[str]]:
    d = t.data
    grid = [[""] * d.num_cols for _ in range(d.num_rows)]
    for c in d.table_cells:
        if 0 <= c.start_row_offset_idx < d.num_rows and 0 <= c.start_col_offset_idx < d.num_cols:
            grid[c.start_row_offset_idx][c.start_col_offset_idx] = (c.text or "").strip()
    return grid


def _converters():
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import (
        PdfPipelineOptions,
        TableFormerMode,
        TableStructureOptions,
        TableStructureV2Options,
    )
    from docling.document_converter import DocumentConverter, PdfFormatOption

    def make(tso):
        opts = PdfPipelineOptions(
            do_ocr=False,
            do_table_structure=True,
            generate_page_images=False,
            generate_picture_images=False,
        )
        opts.table_structure_options = tso
        return DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
        )

    v1 = make(TableStructureOptions(mode=TableFormerMode.ACCURATE, do_cell_matching=True))
    v2 = make(TableStructureV2Options())
    return {"v1_default": v1, "v2": v2}


def score(variant_grids: dict[str, tuple[list[list[str]], list[float]]]) -> dict:
    out = {}
    for name, (grid, truth) in variant_grids.items():
        pred = grid_values(grid)
        tc, pc = Counter(truth), Counter(pred)
        overlap = sum((tc & pc).values())
        recall = overlap / sum(tc.values()) if tc else 0.0
        precision = overlap / sum(pc.values()) if pc else 0.0
        out[name] = {
            "rows": len(grid),
            "cols": max((len(r) for r in grid), default=0),
            "n_truth": sum(tc.values()),
            "n_pred": sum(pc.values()),
            "recall": round(recall, 3),
            "precision": round(precision, 3),
            "merged_cells": merged_cells(grid),
            "header": grid[0] if grid else [],
        }
    return out


@app.command()
def run(
    out: Path = typer.Option(Path("runs/2026-11-26-table-audit/accuracy.json"), "--out"),
    render: bool = typer.Option(False, "--render", help="Also render target pages to PNG."),
) -> None:
    import pymupdf

    docs = {d["doc_id"]: d for d in (json.loads(line) for line in open("data/manifest.jsonl"))}
    convs = _converters()
    results = []

    for doc_id, page_no, label in TARGETS:
        pdf = Path("data") / docs[doc_id]["local_path"]
        src = pymupdf.open(pdf)
        if render:
            pix = src[page_no - 1].get_pixmap(dpi=120)
            rdir = Path("runs/2026-11-26-table-audit/pages")
            rdir.mkdir(parents=True, exist_ok=True)
            pix.save(rdir / f"{doc_id[:34]}_p{page_no}.png")
        truth = financial_values(src[page_no - 1].get_text("text"))
        small = pymupdf.open()
        small.insert_pdf(src, from_page=page_no - 1, to_page=page_no - 1)
        tmp = Path(f"/tmp/acc_{doc_id[:16]}_{page_no}.pdf")
        small.save(tmp)
        src.close()
        small.close()

        per = {}
        for name, conv in convs.items():
            doc = conv.convert(str(tmp)).document
            t = main_table(doc.tables)
            per[name] = (grid_of(t) if t else [], truth)
        scored = score(per)
        results.append({"target": label, "doc_id": doc_id, "page": page_no, "variants": scored})
        console.print(f"[bold]{label}[/bold]  ({doc_id.split('_')[0]} p{page_no})")
        for name, s in scored.items():
            console.print(
                f"   {name:11s} {s['rows']}x{s['cols']}  "
                f"recall={s['recall']:.3f} prec={s['precision']:.3f} "
                f"merged={s['merged_cells']}  hdr={s['header'][:4]}"
            )

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    console.print(f"\nwrote {out}")


if __name__ == "__main__":
    app()
