#!/usr/bin/env python3
"""Teacher extraction for the Option-C spot-check (frontier reference + human verification).

    python scripts/21_teacher_extract.py le-travenues-technology-limited_2024-02-15_drhp_v1 \
        --sections offer,objects --max-usd 3

Runs ONE frontier teacher over the chosen sections of one document and emits a JSONL of
`{field, value, quote, page}` tuples — a *field path* (dotted, matching the schema), the value,
a verbatim quote, and the printed page number. This is the teacher's claim about the document;
`scripts/22_verify_report.py` turns it into a pack the human checks against the source.

The teacher is a REFERENCE, not gold (Option C). Its error rate is what the human spot-check
measures. Never merge teacher output into the gold set as if it were ground truth.
"""

from __future__ import annotations

import json
import os
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
import typer
from dotenv import load_dotenv
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()

OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"

# Which sections feed which field spec. Section keys match data/sections/<doc>.json.
FIELD_SPECS: dict[str, list[str]] = {
    "offer": [
        "offer.offer_type",
        "offer.total_issue_crore",
        "offer.fresh_issue_crore",
        "offer.offer_for_sale_crore",
        "offer.total_issue_shares",
        "offer.fresh_issue_shares",
        "offer.offer_for_sale_shares",
        "offer.face_value_rupees",
        "offer.price_band_low_rupees",
        "offer.price_band_high_rupees",
    ],
    "objects": [
        "use_of_proceeds.proceeds_received",
        "use_of_proceeds.gross_proceeds_crore",
        "use_of_proceeds.net_proceeds_crore",
        "use_of_proceeds.offer_expenses_crore",
        "use_of_proceeds.items[].purpose",
        "use_of_proceeds.items[].amount_from_proceeds",
        "use_of_proceeds.items[].total_project_cost",
        # The "who bears the Offer expenses" paragraph lives in the objects section, not the
        # cover front-matter, so these sit here (v0.10 adjudication, H27).
        "offer.expense_allocation.bearer",
        "offer.expense_allocation.basis",
    ],
    "capital": [
        "capital_structure.authorised_crore",
        "capital_structure.paid_up_pre_issue_crore",
        "capital_structure.paid_up_post_issue_crore",
        "capital_structure.shareholder_count",
        "capital_structure.shareholding[].holder_category",
        "capital_structure.shareholding[].pre_issue_pct",
    ],
    "financials": [
        "financials[].consolidation_basis",
        "financials[].years[].fiscal_year",
        "financials[].years[].revenue_crore",
        "financials[].years[].pat_crore",
        "financials[].years[].net_worth_crore",
    ],
}

# Field semantics, so the teacher extracts the MEANING, not a surface copy. The systematic
# demo errors (`offer_type` -> the composition, `proceeds_received` -> a sentence) are prompt
# defects: a typed schema task needs the types stated, or the "error" is ours, not the teacher's.
FIELD_HINTS: dict[str, str] = {
    "offer.offer_type": "enum: book_built_100 | book_built_75 | fixed_price | composite "
    "(the BOOK-BUILDING method — NOT the fresh-vs-OFS composition).",
    "offer.total_issue_crore": "money; total issue size = fresh + OFS.",
    "offer.fresh_issue_crore": "money; the fresh-issue portion.",
    "offer.offer_for_sale_crore": "money; the offer-for-sale portion.",
    "offer.total_issue_shares": "integer; total offer share count.",
    "offer.fresh_issue_shares": "integer; fresh-issue share count.",
    "offer.offer_for_sale_shares": "integer; offer-for-sale share count.",
    "offer.face_value_rupees": "number; rupees per share.",
    "offer.price_band_low_rupees": "number; rupees.",
    "offer.price_band_high_rupees": "number; rupees.",
    "offer.expense_allocation.bearer": "enum: company | selling_shareholders | shared | "
    "brlms | other — WHO bears the Offer expenses.",
    "offer.expense_allocation.basis": "text; the allocation basis in the filing's words "
    "(e.g. 'pro rata to Offered Shares').",
    "use_of_proceeds.proceeds_received": "boolean; false ONLY for a pure-OFS offer (no fresh "
    "issue) — true for fresh-issue or mixed offers.",
    "use_of_proceeds.gross_proceeds_crore": "money.",
    "use_of_proceeds.net_proceeds_crore": "money; usually a [●] placeholder at DRHP stage.",
    "use_of_proceeds.offer_expenses_crore": "money; a single scalar, never a list.",
    "use_of_proceeds.items[].purpose": "short text; the stated purpose of this object.",
    "use_of_proceeds.items[].amount_from_proceeds": "money; allocated to this object from proceeds.",
    "use_of_proceeds.items[].total_project_cost": "money; total project cost when stated.",
    "capital_structure.authorised_crore": "money; authorised share capital.",
    "capital_structure.paid_up_pre_issue_crore": "money; paid-up capital before the Issue.",
    "capital_structure.paid_up_post_issue_crore": "money; paid-up capital after the Issue.",
    "capital_structure.shareholder_count": "integer; number of shareholders.",
    "capital_structure.shareholding[].holder_category": "category label (e.g. Promoter, Public).",
    "capital_structure.shareholding[].pre_issue_pct": "number; percent held pre-Issue.",
    "financials[].consolidation_basis": "enum: consolidated | standalone | unknown.",
    "financials[].years[].fiscal_year": "text; the period label (e.g. 'March 31, 2024').",
    "financials[].years[].revenue_crore": "money; revenue.",
    "financials[].years[].pat_crore": "money; profit after tax.",
    "financials[].years[].net_worth_crore": "money; net worth.",
}

SECTION_KEY = {
    "offer": "section:I",
    "objects": "objects",
    "capital": "capital_structure",
    "financials": "summ_financials",
}
SECTION_FALLBACK = {
    "offer": ("general_info",),
    "financials": ("financial_statements",),
}


def _tables_text(doc: dict, start: int, end: int) -> str:
    """Render the parsed 2D tables for pages in [start, end] as text.

    Financial summaries and shareholding patterns live in `document.json`'s `tables`, NOT in
    the page text layer; reading only `pages[].text` starves the teacher of every table-bound
    figure (revenue, PAT, net worth).
    """
    chunks: list[str] = []
    for t in doc.get("tables", []):
        page = t.get("page_no", 0)
        if start <= page <= end:
            lines: list[str] = []
            if t.get("caption"):
                lines.append(f"[Table: {t['caption']}]")
            for row in t.get("grid") or []:
                if row:
                    lines.append(" | ".join(str(c) for c in row))
            if lines:
                chunks.append(f"--- [table page {page}] ---\n" + "\n".join(lines))
    return "\n\n".join(chunks)


def _section_text(doc_id: str, kind: str) -> tuple[str, str]:
    secs = json.loads((Path("data/sections") / f"{doc_id}.json").read_text())
    doc = json.loads((Path("data/parsed") / doc_id / "document.json").read_text())
    pages = {p["page_no"]: p.get("text", "") for p in doc["pages"]}
    if kind == "offer":
        # The "DETAILS OF THE OFFER" table sits on the cover pages, before any named
        # section; SECTION I is definitions. Read the front matter directly.
        span = {"title": "cover / front matter", "start_page": 1, "end_page": 6}
    else:
        want = SECTION_KEY[kind]
        span = next((s for s in secs["sections"] if s["key"] == want), None)
        if span is None:
            for alt in SECTION_FALLBACK.get(kind, ()):
                span = next((s for s in secs["sections"] if s["key"] == alt), None)
                if span:
                    break
        if span is None:
            raise LookupError(f"{doc_id}: no section for {kind}")
    body = "\n\n".join(
        f"--- [page {p}] ---\n{pages.get(p, '')}"
        for p in range(span["start_page"], span["end_page"] + 1)
    )
    tables = _tables_text(doc, span["start_page"], span["end_page"])
    if tables:
        body += "\n\n" + tables
    # Keep the whole section for small ones; cap very large ones and note the truncation.
    if len(body) > 45_000:
        body = body[:45_000] + "\n\n[... truncated ...]"
    return f"{span['title']} (pp {span['start_page']}-{span['end_page']})", body


def _prompt(fields: list[str]) -> str:
    lines = []
    for f in fields:
        hint = FIELD_HINTS.get(f, "")
        lines.append(f"  - {f}" + (f"  ({hint})" if hint else ""))
    joined = "\n".join(lines)
    return f"""\
You are extracting facts from one section of an Indian DRHP (draft red herring prospectus).

Extract ONLY these fields, with the type/semantics noted:

{joined}

For each field you can actually find, produce one JSON object. Rules:

1. `value` must match the field's stated type: boolean -> `true`/`false` (never a sentence);
   enum -> exactly one of the listed tokens; number -> the bare number; money -> the amount as
   printed, keeping its unit words (e.g. "₹ 1,200.00 million"). Never invent or compute. If the
   value is a placeholder like `[●]` or `[·]`, output the literal placeholder.
2. `quote` is a VERBATIM run of text from the section (page text or a `--- [table page N] ---`
   block) that supports the value. No paraphrasing.
3. `page` is the page number from the `--- [page N] ---` / `--- [table page N] ---` marker where
   the quote appears.
4. Omit a field entirely if the section does not state it. Do not pad with empty values.
5. `field` must be one of the listed paths (or an indexed form like `use_of_proceeds.items[0].purpose`).

Answer with JSON only, a flat list:
[{{"field": "offer.total_issue_crore", "value": "1234.5", "quote": "...", "page": 12}}, ...]"""


def _call(model: str, label: str, body: str, fields: list[str], key: str) -> list[dict]:
    user = f"SECTION: {label}\n\n```\n{body}\n```"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": _prompt(fields)},
            {"role": "user", "content": user},
        ],
        "temperature": 0,
        "max_tokens": 8000,
        "response_format": {"type": "json_object"},
    }
    last_err = ""
    for attempt in range(3):
        r = httpx.post(
            OPENROUTER,
            headers={"Authorization": f"Bearer {key}"},
            json=payload,
            timeout=600,
        )
        r.raise_for_status()
        data = r.json()
        content = (data["choices"][0]["message"].get("content") or "").strip()
        if not content:
            last_err = "empty content"
            time.sleep(2 * (attempt + 1))
            continue
        try:
            obj = json.loads(content)
        except json.JSONDecodeError as e:
            last_err = f"unparseable JSON ({e})"
            time.sleep(2 * (attempt + 1))
            continue
        # the model may wrap the list under a key; find the list
        if isinstance(obj, dict):
            for v in obj.values():
                if isinstance(v, list):
                    obj = v
                    break
            else:
                obj = []
        out = []
        for item in obj:
            if isinstance(item, dict) and item.get("field") and item.get("quote"):
                out.append(
                    {
                        "field": str(item["field"]),
                        "value": str(item.get("value", "")),
                        "quote": str(item["quote"]),
                        "page": int(item.get("page") or 0),
                    }
                )
        return out
    raise RuntimeError(f"{label}: teacher returned {last_err or 'no rows'} after 3 attempts")


@app.command()
def run(
    doc_id: str,
    sections: str = typer.Option("offer,objects", "--sections"),
    model: str = typer.Option("anthropic/claude-fable-5.2", "--model"),
    max_usd: float = typer.Option(5.0, "--max-usd"),
) -> None:
    """Extract the fixed field list from the chosen sections with one frontier teacher."""
    load_dotenv(".env", override=False)
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        console.print("[red]OPENROUTER_API_KEY not set[/red]")
        raise typer.Exit(code=2)
    kinds = [k.strip() for k in sections.split(",") if k.strip()]
    t0 = time.time()
    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    outdir = Path("runs") / f"{run_id}-teacher" / doc_id
    outdir.mkdir(parents=True, exist_ok=True)

    all_rows: list[dict] = []
    for kind in kinds:
        try:
            label, body = _section_text(doc_id, kind)
        except LookupError as e:
            console.print(f"[yellow]{e}[/yellow]")
            continue
        rows = _call(model, label, body, FIELD_SPECS[kind], key)
        for r in rows:
            r["section"] = kind
        all_rows.extend(rows)
        console.print(f"  {kind:<11} {len(rows):>3} extractions  [{label[:60]}]")

    with (outdir / "extractions.jsonl").open("w") as fh:
        for r in all_rows:
            fh.write(json.dumps(r) + "\n")
    (outdir / "meta.json").write_text(
        json.dumps({"doc_id": doc_id, "model": model, "sections": kinds}, indent=2)
    )
    console.print(f"\n{len(all_rows)} extractions in {time.time() - t0:.1f}s -> {outdir}/extractions.jsonl")


if __name__ == "__main__":
    app()
