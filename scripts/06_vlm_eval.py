#!/usr/bin/env python3
"""Evaluate VLM-benchmark transcriptions against the born-digital text layer.

    uv run python scripts/06_vlm_eval.py

Ground truth for numeric fidelity is the PDF's own text layer (these RHPs are
born-digital, so the text layer is authoritative for *what* numbers are on the
page). The transcriptions are measured on:

  recall    — share of ground-truth numbers that appear in the transcription
  spurious  — numbers in the transcription that are NOT anywhere on the page
              (a hard hallucination; formatting-normalised)

Recall against the full page (including headers/footers/CIN) is strict for tools
that drop page furniture, so `missing` is also reported so a low recall can be
attributed to furniture vs. table data. The rotated-header page (p350) gets a
structural check because its column association is the whole point of O22.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pymupdf

RUN_DIR = Path("runs/2026-11-20-vlm-bench")

NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers(text: str) -> set[str]:
    # olmOCR emits HTML tables; strip tags so <th colspan="3"> attributes are not
    # mistaken for page content. Markdown tools are unaffected (no <...> tags).
    plain = re.sub(r"<[^>]+>", " ", text)
    out: set[str] = set()
    for tok in NUMBER_RE.findall(plain):
        norm = tok.replace(",", "")
        if norm:
            out.add(norm)
    return out


def ground_truth_numbers(page: dict) -> set[str]:
    doc = pymupdf.open(f"data/samples/{page['doc']}")
    text = doc[page["pdf_page"] - 1].get_text()
    doc.close()
    return numbers(text)


def load_outputs(page: dict) -> dict[str, str]:
    out: dict[str, str] = {}
    for tool in ("docling", "qwen", "olmocr"):
        p = RUN_DIR / tool / f"{page['id']}.md"
        if p.exists():
            out[tool] = p.read_text()
    return out


def structural_check(md: str) -> dict:
    """For the rotated-header shareholding table: are the six rows present?
    Format-agnostic — Docling/Qwen emit markdown, olmOCR emits HTML tables."""
    plain = re.sub(r"<[^>]+>", " ", md)
    return {
        "(A)": bool(re.search(r"\(A\)", plain)),
        "(B)": bool(re.search(r"\(B\)", plain)),
        "(C)": bool(re.search(r"\(C\)", plain) and "Non" in plain),
        "(C1)": bool(re.search(r"\(C1\)", plain)),
        "(C2)": bool(re.search(r"\(C2\)", plain)),
        "Total": "Total (A)" in plain.replace("\n", " ") or "Total(A)" in plain,
    }


def main() -> None:
    manifest = json.loads((RUN_DIR / "pages" / "manifest.json").read_text())
    tools = ["docling", "qwen", "olmocr"]

    results = {}
    print(f"{'page':30s} {'tool':8s} {'recall':>7s} {'spurious':>8s} {'rows':>5s}")
    print("-" * 65)
    for page in manifest:
        gt = ground_truth_numbers(page)
        outputs = load_outputs(page)
        results[page["id"]] = {"gt_count": len(gt), "tools": {}}
        for tool in tools:
            md = outputs.get(tool)
            if md is None:
                continue
            out_nums = numbers(md)
            common = gt & out_nums
            recall = len(common) / len(gt) if gt else 0.0
            spurious = sorted(out_nums - gt)
            missing = sorted(gt - out_nums)
            n_rows = md.count("| ---") + md.count("|---")
            results[page["id"]]["tools"][tool] = {
                "recall": round(recall, 3),
                "spurious": spurious,
                "missing": missing[:40],
            }
            print(
                f"{page['id']:30s} {tool:8s} {recall:7.3f} {len(spurious):8d} {n_rows:5d}"
            )
            if spurious:
                print(f"    SPURIOUS: {spurious[:8]}")
            if missing and recall < 0.95:
                print(f"    missing: {missing[:12]}")

    # rotated-header structural check
    print("\n=== rotated-header structural check (p350) ===")
    for tool in tools:
        p = RUN_DIR / tool / "JSW_Cement_RHP_p350.md"
        if not p.exists():
            continue
        md = p.read_text()
        rows = structural_check(md)
        totals_ok = all(x in numbers(md) for x in ("57597", "295000000", "294155932"))
        print(f"{tool:8s} rows={rows} totals(57597/295000000/294155932)={totals_ok}")

    out = RUN_DIR / "eval.json"
    out.write_text(json.dumps(results, indent=2) + "\n")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
