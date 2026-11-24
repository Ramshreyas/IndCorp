#!/usr/bin/env python3
"""Probe a filing for the structural facts our schema claims depend on.

    python scripts/03_probe.py data/samples/JSW_Cement_RHP.pdf

Every number this prints is reproducible by re-running it, which is the point: claims
in the findings notes should be derivable from a script, not from an agent's prose.
Anything this cannot establish mechanically is left to `JUDGEMENT` in the note.

Output is JSON so it can be diffed between documents.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import typer

app = typer.Typer(add_completion=False)

# Chapter headings we care about, as they actually appear in these documents.
CHAPTERS = [
    "RISK FACTORS",
    "BASIS FOR OFFER PRICE",
    "OBJECTS OF THE OFFER",
    "CAPITAL STRUCTURE",
    "OUR BUSINESS",
    "OUR MANAGEMENT",
    "OUR PROMOTERS",
    "FINANCIAL INFORMATION",
    "RESTATED CONSOLIDATED FINANCIAL INFORMATION",
    "OUTSTANDING LITIGATION",
    "OTHER REGULATORY AND STATUTORY DISCLOSURES",
]

RISK_GROUPS = [
    r"INTERNAL\s+RISKS?",
    r"EXTERNAL\s+RISKS?",
    r"RISKS?\s+(?:RELATING|IN\s+RELATION)\s+TO\s+THE\s+(?:OFFER|ISSUE)",
]

# Placeholder glyphs vary by producer (see FINDINGS, step 5).
PLACEHOLDER_PATTERNS = ["[●]", "[•]", "[●]", "[*]", "[ ]"]

SIGN_PATTERNS = {
    "negative_parenthetical": r"\(\s*[\d,]+\.\d{2}\s*\)",
    "rupee_million": r"₹\s*[\d,]+(?:\.\d+)?\s*million",
    "rupee_crore": r"₹\s*[\d,]+(?:\.\d+)?\s*crore",
    "up_to": r"[Uu]p\s+to\s+₹",
}


def pdf_to_text(pdf: Path) -> list[str]:
    """Return per-page text. pdftotext's form feed is the page separator."""
    out = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return out.split("\f")


def page_label(page: str) -> str:
    """The printed page number is usually the last non-empty line."""
    lines = [ln.strip() for ln in page.splitlines() if ln.strip()]
    return lines[-1] if lines and len(lines[-1]) <= 8 else ""


def find_chapters(pages: list[str]) -> dict[str, list[int]]:
    """Locate chapter openings: heading near the top of a page, section header too."""
    found: dict[str, list[int]] = {}
    for name in CHAPTERS:
        # Headings may be bare ("RISK FACTORS") or prefixed ("SECTION II - RISK FACTORS").
        needle = re.compile(
            rf"^\s*(?:SECTION\s+[IVXL]+\s*[-–—]\s*)?{re.escape(name)}\s*$", re.I | re.M
        )
        hits = []
        for i, page in enumerate(pages):
            head = "\n".join(page.splitlines()[:12])
            if needle.search(head):
                hits.append(i + 1)
        if hits:
            found[name] = hits[:5]
    return found


def risk_structure(pages: list[str], start: int, end: int) -> dict[str, object]:
    groups = []
    for i in range(start - 1, min(end, len(pages))):
        for line in pages[i].splitlines():
            for pat in RISK_GROUPS:
                if re.match(rf"^\s*{pat}\s*$", line, re.I):
                    groups.append({"page": i + 1, "heading": line.strip()})
    numbers = []
    for i in range(start - 1, min(end, len(pages))):
        for line in pages[i].splitlines():
            m = re.match(r"^\s*(\d{1,3})\.\s{2,}\S", line)
            if m:
                numbers.append(int(m.group(1)))
    return {
        "groups": groups,
        "max_ordinal": max(numbers) if numbers else 0,
        "ordinal_resets": sum(1 for a, b in zip(numbers, numbers[1:]) if b == 1 and a != 1),
    }


def probe(pdf: Path) -> dict[str, object]:
    pages = pdf_to_text(pdf)
    text = "\n".join(pages)
    words = len(text.split())

    chapters = find_chapters(pages)
    result: dict[str, object] = {
        "file": pdf.name,
        "pages": len(pages),
        "words": words,
        "approx_tokens": int(words * 1.35),
        "chapters": chapters,
        "printed_page_offset": None,
    }

    # Risk-factor chapter span and internal structure.
    rf = chapters.get("RISK FACTORS", [])
    if rf:
        start = rf[0]
        # A chapter also ends at the next `SECTION <n>` opener, which may not be one of
        # the CHAPTERS we look for. Missing this made the probe over-report the risk
        # chapter by 22 pages on the reference document.
        section_openers = [
            i + 1
            for i, page in enumerate(pages)
            if re.search(
                r"^\s*SECTION\s+[IVXL]+\s*[-–—]", "\n".join(page.splitlines()[:4]), re.I | re.M
            )
        ]
        later = sorted(
            {p for hits in chapters.values() for p in hits if p > start}
            | {p for p in section_openers if p > start}
        )
        end = later[0] if later else min(start + 80, len(pages))
        result["risk_chapter"] = {"start": start, "end": end, "pages": end - start}
        result["risk_structure"] = risk_structure(pages, start, end)

    # Placeholder inventory.
    result["placeholders"] = {p: text.count(p) for p in PLACEHOLDER_PATTERNS if text.count(p)}
    result["placeholder_total"] = sum(v for k, v in result["placeholders"].items() if k != "[ ]")

    # Unit and sign conventions actually present.
    result["counts"] = {name: len(re.findall(pat, text)) for name, pat in SIGN_PATTERNS.items()}

    # Mixed units in one table is a real hazard; report both.
    result["uses_million"] = result["counts"]["rupee_million"] > 0
    result["uses_crore"] = result["counts"]["rupee_crore"] > 0

    # Cheap signal for "is this a financial-services issuer".
    fs_terms = [
        "non-banking financial",
        "NBFC",
        "insurance",
        "banking",
        "loan book",
        "gross non-performing",
        "capital adequacy",
        "Tier I",
    ]
    lowered = text.lower()
    result["financial_services_markers"] = [t for t in fs_terms if t.lower() in lowered]

    # OFS-heavy test: is the fresh issue zero or absent?
    result["offer_for_sale_mentions"] = lowered.count("offer for sale")
    result["fresh_issue_mentions"] = lowered.count("fresh issue")

    return result


@app.command()
def main(pdf: Path, out: Path | None = typer.Option(None, help="Write JSON here.")) -> None:
    data = probe(pdf)
    blob = json.dumps(data, indent=2)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(blob + "\n")
        typer.echo(f"wrote {out}")
    typer.echo(blob)


if __name__ == "__main__":
    sys.exit(app())
