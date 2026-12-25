#!/usr/bin/env python3
"""Human gold-label entry tool (D20 / AGENTS.md 2). Schema-driven, never hard-coded.

Three commands (multi-command app, so they are named subcommands):

    python scripts/23_gold_entry.py fields                 # print the fillable leaf list
    python scripts/23_gold_entry.py form <doc_id>          # emit a per-doc HTML entry form
    python scripts/23_gold_entry.py import <fill.json>     # reconstruct -> validate -> write label

The schema is the single source of truth: leaves are discovered by walking the Pydantic
model, so a schema bump automatically changes the form and the importer together. The human
fills the form (value + page + verbatim quote per leaf), exports JSON, and `import` rebuilds
the `DRHPExtraction`, wraps it in `GoldLabel`, and runs `validate_gold_label`.

This produces the human's OWN labels. It is independent of the teacher reference
(`scripts/21_teacher_extract.py` / `22_verify_report.py`): nothing here reads teacher output.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import typing
import zipfile
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from pathlib import Path

import typer
from pydantic import BaseModel
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.eval.gold import (
    GOLD_SCHEMA_VERSION,
    DRHPExtraction,
    GoldLabel,
    _schema,
    validate_gold_label,
)

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()

REPO = Path(__file__).resolve().parents[1]

# Number of concrete slots to expand each list-of-models into in the form. The human adds more
# via the "custom field" row if a document exceeds these.
SLOTS: dict[str, int] = {
    "financials": 2,                    # consolidated + standalone blocks
    "financials.years": 4,              # up to 4 restated periods
    "use_of_proceeds.items": 6,
    "risk_factors": 8,
    "litigation": 8,
    "selling_shareholders": 6,
    "promoters": 6,
    "board": 8,
    "group_companies": 6,
    "related_party_transactions": 6,
    "approvals": 6,
    "capital_structure.issued_capital_history": 6,
    "capital_structure.authorised_capital_history": 4,
    "capital_structure.preference_shares": 3,
    "capital_structure.convertible_debentures": 3,
}
DEFAULT_SLOTS = 3

# The pilot scope: EXACTLY the field list the teacher reference covers
# (scripts/21_teacher_extract.py FIELD_SPECS), so a human and the teacher are compared on the
# same fields. A paid annotator never sees the other ~1,700 schema leaves — a 1,700-row form is
# unusable and inflates hrs/doc by an order of magnitude.
PILOT_TEMPLATES: tuple[str, ...] = (
    # offer (cover page)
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
    # use of proceeds / objects
    "use_of_proceeds.proceeds_received",
    "use_of_proceeds.gross_proceeds_crore",
    "use_of_proceeds.net_proceeds_crore",
    "use_of_proceeds.offer_expenses_crore",
    "use_of_proceeds.items[].purpose",
    "use_of_proceeds.items[].amount_from_proceeds",
    "use_of_proceeds.items[].total_project_cost",
    "offer.expense_allocation.bearer",
    "offer.expense_allocation.basis",
    # capital structure
    "capital_structure.authorised_crore",
    "capital_structure.paid_up_pre_issue_crore",
    "capital_structure.paid_up_post_issue_crore",
    "capital_structure.shareholder_count",
    "capital_structure.shareholding[].holder_category",
    "capital_structure.shareholding[].pre_issue_pct",
    # financials
    "financials[].consolidation_basis",
    "financials[].years[].fiscal_year",
    "financials[].years[].revenue_crore",
    "financials[].years[].pat_crore",
    "financials[].years[].net_worth_crore",
)

# Human-facing field semantics — the meaning a paid annotator must extract, not a surface copy.
# Mirrors the teacher's FIELD_HINTS in scripts/21_teacher_extract.py; worded here for the
# person filling the dossier. The trap classes (offer_type, proceeds_received) are stated
# inline so a CA who never reads docs/gold/GUIDELINE.md still gets the critical distinctions.
FIELD_HINTS: dict[str, str] = {
    "offer.offer_type": "the BOOK-BUILDING method, not fresh-vs-OFS. One of: book_built_100 | "
    "book_built_75 | fixed_price | composite. The cover page states it (e.g. \"100% Book "
    "Building\").",
    "offer.total_issue_crore": "total issue size = fresh issue + offer for sale (both parts).",
    "offer.fresh_issue_crore": "the fresh-issue portion only.",
    "offer.offer_for_sale_crore": "the offer-for-sale portion only.",
    "offer.total_issue_shares": "total offer share count (fresh + OFS).",
    "offer.fresh_issue_shares": "fresh-issue share count.",
    "offer.offer_for_sale_shares": "offer-for-sale share count.",
    "offer.face_value_rupees": "rupees per share (e.g. 1 or 10).",
    "offer.price_band_low_rupees": "rupees; the lower end of the price band.",
    "offer.price_band_high_rupees": "rupees; the upper end of the price band.",
    "offer.expense_allocation.bearer": "WHO bears the Offer expenses — company | selling_shareholders | "
    "shared | brlms | other.",
    "offer.expense_allocation.basis": "the allocation basis in the filing's words (e.g. \"pro rata to "
    "Offered Shares\").",
    "use_of_proceeds.proceeds_received": "true/false — FALSE only for a pure offer-for-sale (no fresh "
    "issue). TRUE for a fresh issue or a mixed offer.",
    "use_of_proceeds.gross_proceeds_crore": "gross proceeds from the issue.",
    "use_of_proceeds.net_proceeds_crore": "net proceeds (gross minus offer expenses). Usually a [●] "
    "placeholder at DRHP stage — leave blank and record a placeholder, do not guess.",
    "use_of_proceeds.offer_expenses_crore": "a single total, never a list.",
    "use_of_proceeds.items[].purpose": "the stated purpose of this object of the issue.",
    "use_of_proceeds.items[].amount_from_proceeds": "the amount allocated to this object FROM proceeds "
    "(not the total project cost — keep those separate).",
    "use_of_proceeds.items[].total_project_cost": "the total project cost when stated (may exceed the "
    "amount from proceeds).",
    "capital_structure.authorised_crore": "authorised share capital (the ceiling), in INR crore.",
    "capital_structure.paid_up_pre_issue_crore": "paid-up capital before the Issue.",
    "capital_structure.paid_up_post_issue_crore": "paid-up capital after the Issue.",
    "capital_structure.shareholder_count": "number of shareholders.",
    "capital_structure.shareholding[].holder_category": "category label, e.g. Promoter / Public.",
    "capital_structure.shareholding[].pre_issue_pct": "percent held pre-Issue (a number, not text).",
    "financials[].consolidation_basis": "consolidated | standalone | unknown. Read the balance-sheet "
    "column headers to tell which basis a period is stated on.",
    "financials[].years[].fiscal_year": "the period label (e.g. \"March 31, 2024\").",
    "financials[].years[].revenue_crore": "revenue for that period.",
    "financials[].years[].pat_crore": "profit after tax for that period.",
    "financials[].years[].net_worth_crore": "net worth (share capital + reserves) from the balance sheet.",
}

# Which DRHP chapters a schema group's values live in, for the \"where to look\" quick links.
# Keywords are matched against section TITLES (case-insensitive); \"cover\" is the special
# pre-TOC front matter (pages before the first anchored section).
GROUP_CHAPTER_KEYWORDS: dict[str, list[str]] = {
    "offer": ["cover"],
    "use_of_proceeds": ["objects", "cover"],
    "capital_structure": ["capital structure"],
    "financials": ["summary of financial", "roman:V", "capitalisation"],
}


def _canon(path: str) -> str:
    """`financials[0].years[2].revenue_crore` -> `financials[].years[].revenue_crore`."""
    return re.sub(r"\[\d+\]", "[]", path)

# Sections rendered as collapsible groups, in the GUIDELINE's chapter order. Everything not
# listed here is appended under "Other" so no field is hidden.
SECTION_ORDER = [
    "doc",
    "issuer",
    "offer",
    "selling_shareholders",
    "use_of_proceeds",
    "capital_structure",
    "financials",
    "risk_factors",
    "related_party_transactions",
    "litigation",
    "promoters",
    "board",
    "group_companies",
    "intermediaries",
    "approvals",
    "reconciliation",
]


# --- type introspection ---------------------------------------------------


def _unwrap(ann):
    args = typing.get_args(ann)
    if args:
        non_none = [x for x in args if x is not type(None)]
        if non_none and len(non_none) < len(args):
            return non_none[0]
    return ann


def _classify(ann) -> tuple[str, typing.Any]:
    """Classify a field annotation into (kind, payload)."""
    a = _unwrap(ann)
    origin = typing.get_origin(ann)
    if origin is list:
        inner = typing.get_args(ann)[0]
        ikind, ipayload = _classify(inner)
        return ("list", (ikind, ipayload))
    if isinstance(a, type):
        if issubclass(a, BaseModel):
            if issubclass(a, _schema.Money):
                return ("money", None)
            return ("model", a)
        if issubclass(a, StrEnum):
            return ("enum", [m.value for m in a])
        if a is bool:
            return ("bool", None)
        if a is int:
            return ("int", None)
        if a is Decimal:
            return ("decimal", None)
        if a is date:
            return ("date", None)
        if a is str:
            return ("str", None)
    return ("str", None)  # fall back to free text; never drop a field


@dataclass
class Leaf:
    path: str        # dotted, list templates as `name[]`
    kind: str        # str|int|bool|decimal|date|enum|money|str_list
    values: list[str] | None = None   # enum members, when kind == "enum"
    description: str = ""


def _leaves(model_cls: type[BaseModel], prefix: str = "") -> list[Leaf]:
    out: list[Leaf] = []
    for name, field in model_cls.model_fields.items():
        path = f"{prefix}.{name}" if prefix else name
        kind, payload = _classify(field.annotation)
        desc = (field.description or "").strip()[:200]
        if kind == "model":
            out.extend(_leaves(payload, path))
        elif kind == "list":
            ikind, ipayload = payload
            if ikind == "model":
                out.extend(_leaves(ipayload, f"{path}[]"))
            else:
                out.append(Leaf(path, "str_list", description=desc))
        elif kind == "enum":
            out.append(Leaf(path, "enum", values=payload, description=desc))
        else:
            out.append(Leaf(path, kind, description=desc))
    return out


# --- path helpers ---------------------------------------------------------


def _parse_dotted(path: str) -> list[str]:
    """'financials[0].years[1].revenue_crore' -> ['financials','0','years','1','revenue_crore']"""
    segs: list[str] = []
    for seg in path.split("."):
        while "[" in seg:
            name, rest = seg.split("[", 1)
            idx, rest = rest.split("]", 1)
            segs.append(name)
            segs.append(idx)
            seg = rest
        if seg:
            segs.append(seg)
    return segs


def _to_pointer(dotted: str) -> str:
    return "/" + "/".join(_parse_dotted(dotted))


def _group_of(path: str) -> str:
    return path.split(".")[0].split("[")[0]


# --- value parsing --------------------------------------------------------


def _parse_number(raw: typing.Any) -> Decimal:
    """Parse a human-entered numeric string into Decimal.

    Annotators type figures exactly as printed: thousands separators (`1,200.00`), accounting
    negatives (`(210.94)`), unicode minus signs, and occasional currency prefixes. Rejecting
    those is a tooling bug, not an annotation error — normalize before handing to Decimal.
    """
    s = str(raw).strip().replace("\u00a0", " ")
    neg = False
    if len(s) >= 2 and ((s[0], s[-1]) in (("(", ")"), ("\uff08", "\uff09"))):
        neg = True
        s = s[1:-1].strip()
    s = s.replace(",", "").replace(" ", "").replace("_", "")
    for prefix in ("₹", "Rs.", "Rs", "INR", "inr", "$", "USD", "usd", "€", "EUR", "eur", "£", "GBP", "gbp"):
        if s.startswith(prefix):
            s = s[len(prefix) :]
            break
    s = s.replace("\u2212", "-").replace("\u2013", "-").replace("\u2014", "-")
    if s.endswith("-"):
        neg = True
        s = s[:-1]
    d = Decimal(s)
    return -abs(d) if neg else d


def _norm_pointer(raw: str) -> str | None:
    """Accept `/a/b/0` or `a.b[0]` and return a JSON Pointer; None if it is not a path."""
    s = (raw or "").strip()
    if not s:
        return None
    if s.startswith("/"):
        return s if re.fullmatch(r"^(/[^/]+)*$", s) else None
    if re.fullmatch(r"[A-Za-z_]\w*(\[\d+\])?(\.[A-Za-z_]\w*(\[\d+\])?)*", s):
        return _to_pointer(s)
    return None


def _pointer_is_schema_path(pointer: str) -> bool:
    """True when the pointer names an actual schema leaf path (not just any word)."""
    if not pointer or pointer == "/":
        return False
    segs = [seg for seg in pointer.strip("/").split("/") if seg]
    model: type[BaseModel] = DRHPExtraction
    i = 0
    while i < len(segs):
        seg = segs[i]
        if seg.isdigit():
            i += 1
            continue
        if seg not in model.model_fields:
            return False
        kind, payload = _classify(model.model_fields[seg].annotation)
        if kind == "model":
            model = payload
        elif kind == "list":
            ikind, ipayload = payload
            if ikind == "model":
                model = ipayload
            else:
                return i == len(segs) - 1
        else:
            return i == len(segs) - 1
        i += 1
    return True


# Scale factor to canonical INR crore (1 crore = 10^7 rupees). Unit scaling within INR is
# exact arithmetic, not a cross-currency conversion — the schema's "never convert" rule (v0.4,
# G2) forbids inventing an exchange rate, which this never does.
_UNIT_TO_CRORE: dict[str, Decimal] = {
    "whole": Decimal("0.0000001"),  # rupees -> crore (divide by 10^7)
    "lakh": Decimal("0.01"),  # 1 crore = 100 lakh
    "million": Decimal("0.1"),  # 1 crore = 10 million
    "crore": Decimal("1"),
    "billion": Decimal("100"),  # 1 billion = 100 crore
}


def _parse_value(kind: str, raw: typing.Any) -> typing.Any:
    if kind == "money":
        d = raw if isinstance(raw, dict) else {}
        # A money row with no amount fields at all (only the form's default currency) is
        # untouched, not a value. Leave it absent so it is not mistaken for an extracted leaf.
        if not any(d.get(k) not in (None, "") for k in ("value_crore", "source_value", "source_unit", "source_repr")):
            return None
        kw: dict[str, typing.Any] = {}
        if d.get("currency"):
            kw["currency"] = str(d["currency"]).strip()
        if d.get("value_crore") not in (None, ""):
            kw["value_crore"] = _parse_number(d["value_crore"])
        if d.get("source_value") not in (None, ""):
            kw["source_value"] = _parse_number(d["source_value"])
        if d.get("source_unit"):
            kw["source_unit"] = str(d["source_unit"]).strip()
        if d.get("source_repr"):
            kw["source_repr"] = str(d["source_repr"]).strip()
        # Auto-derive canonical INR crore when the annotator left it blank (the dossier told
        # them to leave non-crore units blank). Only for INR and a known unit; foreign currency
        # or an unknown unit stays None — never invent a rate. Rounded to 4 dp of a crore
        # (the schema's `decimal_places=4`); `source_value` keeps the exact printed figure.
        if kw.get("value_crore") is None and kw.get("source_value") is not None:
            factor = _UNIT_TO_CRORE.get(kw.get("source_unit", "unknown"))
            if factor is not None and kw.get("currency", "INR") == "INR":
                kw["value_crore"] = (kw["source_value"] * factor).quantize(
                    Decimal("0.0001"), rounding=ROUND_HALF_UP
                )
        return _schema.Money(**kw)
    if kind == "str_list":
        if isinstance(raw, list):
            return [str(x).strip() for x in raw if str(x).strip()]
        return [s.strip() for s in str(raw).split(",") if s.strip()]
    s = str(raw).strip()
    if kind == "bool":
        return s.lower() in ("true", "1", "yes", "y")
    if kind == "int":
        return int(_parse_number(s))
    if kind == "decimal":
        return _parse_number(s)
    if kind == "date":
        return date.fromisoformat(s)
    return s  # str / enum


# --- reconstruction -------------------------------------------------------


def _set_flat(data: dict, path: str, kind: str, raw: typing.Any) -> None:
    segs = _parse_dotted(path)
    cur: typing.Any = data
    cur_model: type[BaseModel] | None = DRHPExtraction
    value = _parse_value(kind, raw)
    if kind == "money" and value is None:
        return  # untouched money row (only the form's default currency) — leave the default
    i = 0
    while i < len(segs):
        seg = segs[i]
        if isinstance(cur, list):
            idx = int(seg)
            while len(cur) <= idx:
                cur.append({})
            cur = cur[idx]
            i += 1
            continue
        field = cur_model.model_fields[seg]
        fkind, fpayload = _classify(field.annotation)
        last = i == len(segs) - 1
        if fkind == "model":
            if last:
                raise ValueError(f"{path}: model field {seg} is not a leaf")
            cur = cur.setdefault(seg, {})
            cur_model = fpayload
            i += 1
        elif fkind == "list":
            ikind, ipayload = fpayload
            if last:
                cur[seg] = value
            else:
                cur = cur.setdefault(seg, [])
                cur_model = ipayload if ikind == "model" else None
            i += 1
        else:
            cur[seg] = value
            i += 1


def _build_extraction(rows: list[dict]) -> DRHPExtraction:
    data: dict = {}
    for r in rows:
        path = r["path"]
        if not path:
            continue
        _set_flat(data, path, r.get("kind", "str"), r.get("value"))
    return DRHPExtraction.model_validate(data)


def _evidence_from(rows: list[dict]) -> dict[str, _schema.Span]:
    ev: dict[str, _schema.Span] = {}
    for r in rows:
        if not r.get("path"):
            continue
        page = r.get("page")
        quote = (r.get("quote") or "").strip()
        if page or quote:
            span: dict = {}
            if page:
                span["page"] = int(page)
            if quote:
                span["quote"] = quote[:400]  # Span.quote max_length=400 (UI enforces too)
            if r.get("section"):
                span["section"] = str(r["section"])
            ev[_to_pointer(r["path"])] = _schema.Span(**span)
    return ev


# --- commands -------------------------------------------------------------


@app.command()
def fields(section: str = typer.Option("", "--section")) -> None:
    """Print the fillable leaf list (schema v{GOLD_SCHEMA_VERSION})."""
    leaves = _leaves(DRHPExtraction)
    console.print(f"[bold]{len(leaves)} leaves[/bold] — schema v{GOLD_SCHEMA_VERSION}")
    cur_group = None
    for leaf in leaves:
        g = _group_of(leaf.path)
        if section and g != section:
            continue
        if g != cur_group:
            cur_group = g
            console.print(f"\n[bold cyan]{g}[/bold cyan]")
        v = f"  (enum: {', '.join(leaf.values)})" if leaf.kind == "enum" else ""
        console.print(f"  {leaf.path:<52} {leaf.kind:<9}{v}")
        if leaf.description:
            console.print(f"      {leaf.description[:120]}")


@app.command("import")
def import_(fill: str) -> None:
    """Reconstruct a GoldLabel from an exported fill JSON, validate, and write it."""
    p = Path(fill)
    doc = json.loads(p.read_text())
    label = reconstruct_gold_label(doc)
    ok, errors, missing = validate_gold_label(label)
    console.print(f"[bold]{'OK' if ok else 'INVALID'}[/bold] schema v{label.schema_version}")
    if errors:
        for e in errors:
            console.print(f"  [red]error:[/red] {e}")
    if missing:
        console.print(f"  [yellow]{len(missing)} leaves filled but not evidenced:[/yellow]")
        for m in missing:
            console.print(f"    {m}")
    if ok:
        out = p.with_name(p.stem + ".label.json")
        out.write_text(label.model_dump_json(indent=2) + "\n")
        console.print(f"  -> wrote {out}")
        if missing:
            console.print("[yellow]  (missing evidence is advisory; clear it before 'done'.)[/yellow]")


def reconstruct_gold_label(doc: dict) -> GoldLabel:
    """Rebuild a `GoldLabel` from an exported fill JSON (rows/gaps/placeholders/notes).

    Shared by `import` (human workflow) and `scripts/24_submit_gold.py` (the submission gate), so
    the reconstruction and its pointer contract are defined in exactly one place.
    """
    rows = doc.get("rows", [])
    extraction = _build_extraction(rows)
    extraction.evidence = _evidence_from(rows)

    # Parse placeholders first: a field recorded as a [●] placeholder is disclosed-but-redacted,
    # which is the more specific signal when the (now-fixed) dossier tally also led the annotator
    # to tick the gap box for the same field. "Placeholder wins" — drop the duplicate gap.
    placeholders = doc.get("placeholders", [])
    ph_models = []
    merged: list[dict] = []
    for ph in placeholders:
        raw_ptr = str(ph.get("pointer") or "").strip()
        pointer = _norm_pointer(raw_ptr)
        if pointer and pointer != "/" and _pointer_is_schema_path(pointer):
            merged.append(
                {
                    "pointer": pointer,
                    "page": ph.get("page"),
                    "quote": str(ph.get("quote") or "").strip(),
                }
            )
        elif merged and raw_ptr:
            # A wrapped quote pasted into the line-based box arrives as extra lines; fold them
            # back into the preceding placeholder rather than treating words as pointers.
            prev = merged[-1]
            prev["quote"] = (prev["quote"] + " " + raw_ptr).strip()
    placeholder_ptrs = {m["pointer"] for m in merged}

    gaps = doc.get("gaps", [])
    gap_models = []
    for g in gaps:
        pointer = _norm_pointer(g.get("pointer") or g.get("path", ""))
        if not pointer or pointer == "/":
            continue
        if pointer in placeholder_ptrs:
            continue  # placeholder wins over the duplicate gap tick
        gap_models.append(
            _schema.DisclosureGap(
                pointer=pointer,
                reason=g.get("reason", "not_disclosed"),
                note=(g.get("note") or "")[:400],
            )
        )
    extraction.disclosure_gaps = gap_models

    for ph in merged:
        kw = {"pointer": ph["pointer"], "token": "bullet"}
        if ph.get("page"):
            kw["page"] = int(ph["page"])
        if ph.get("quote"):
            kw["quote"] = str(ph["quote"])[:200]
        ph_models.append(_schema.Placeholder(**kw))
    extraction.placeholders = ph_models

    return GoldLabel(
        doc_id=doc.get("doc_id") or "",
        annotator=doc.get("annotator", ""),
        schema_version=GOLD_SCHEMA_VERSION,
        extraction=extraction,
        notes=doc.get("notes", "")[:2000],
    )


@app.command()
def form(
    doc_id: str,
    scope: str = typer.Option("pilot", "--scope", help="pilot | full"),
) -> None:
    """Emit a self-contained HTML entry form for one document."""
    leaves = _leaves(DRHPExtraction)
    rows = _concretize_leaves(leaves)
    if scope == "pilot":
        wanted = set(PILOT_TEMPLATES)
        rows = [r for r in rows if _canon(r["path"]) in wanted]
        missing = wanted - {_canon(r["path"]) for r in rows}
        if missing:
            console.print(f"[yellow]pilot templates with no schema leaf: {sorted(missing)}[/yellow]")
    elif scope != "full":
        raise typer.BadParameter("scope must be 'pilot' or 'full'")
    html = _render_form(doc_id, rows)
    out = Path("data/gold") / f"{doc_id}.{scope}.form.html"
    out.write_text(html)
    console.print(f"{len(rows)} rows -> {out}")


@app.command()
def dossier(
    doc_id: str,
    scope: str = typer.Option("pilot", "--scope", help="pilot | full"),
    annotator: str = typer.Option("", "--annotator", help="pre-fill the annotator id (e.g. ca1)"),
    zip_it: typing.Annotated[bool, typer.Option("--zip", help="also emit a .zip for distribution")] = False,
) -> None:
    """Emit a self-contained per-document dossier: `dossier/<doc_id>/index.html` + `source.pdf`.

    One interface for a paid annotator: embedded instructions, per-field semantics, the source
    (chapter-tabbed page text + parsed tables), the entry form, autosave, and a
    Finish-&-submit step that writes the canonical fill file."""
    leaves = _leaves(DRHPExtraction)
    rows = _concretize_leaves(leaves)
    if scope == "pilot":
        wanted = set(PILOT_TEMPLATES)
        rows = [r for r in rows if _canon(r["path"]) in wanted]
        missing = wanted - {_canon(r["path"]) for r in rows}
        if missing:
            console.print(f"[yellow]pilot templates with no schema leaf: {sorted(missing)}[/yellow]")
    elif scope != "full":
        raise typer.BadParameter("scope must be 'pilot' or 'full'")

    pages = _page_texts(doc_id)
    tables = _load_tables(doc_id)
    sections = _load_sections(doc_id)
    pdf = _pdf_path(doc_id)
    if not pdf:
        console.print(f"[red]no manifest record for {doc_id}; cannot copy the source PDF[/red]")
        raise typer.Exit(1)

    outdir = REPO / "dossier" / doc_id
    outdir.mkdir(parents=True, exist_ok=True)
    html = _render_dossier(doc_id, rows, pages, tables, sections, annotator=annotator)
    (outdir / "index.html").write_text(html)
    shutil.copy2(pdf, outdir / "source.pdf")
    console.print(f"{len(rows)} rows -> {outdir / 'index.html'}")
    console.print(f"PDF -> {outdir / 'source.pdf'}")
    if zip_it:
        zipname = f"{doc_id}__{annotator}.zip" if annotator else f"{doc_id}.zip"
        zippath = REPO / "dossier" / zipname
        with zipfile.ZipFile(zippath, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(outdir / "index.html", arcname="index.html")
            zf.write(outdir / "source.pdf", arcname="source.pdf")
        console.print(f"zip -> {zippath}")
    console.print(f"open file://{outdir / 'index.html'} in Chrome/Edge")


# --- dossier data loading -------------------------------------------------


def _load_tables(doc_id: str) -> dict[int, list[list[list[str]]]]:
    doc = json.loads((REPO / "data" / "parsed" / doc_id / "document.json").read_text())
    out: dict[int, list[list[list[str]]]] = {}
    for t in doc.get("tables", []):
        out.setdefault(int(t.get("page_no", 0)), []).append(t.get("grid", []))
    return out


def _load_sections(doc_id: str) -> list[dict]:
    p = REPO / "data" / "sections" / f"{doc_id}.json"
    if p.exists():
        return json.loads(p.read_text()).get("sections", [])
    return []


# --- dossier rendering -----------------------------------------------------


def _assign_chapters(page_count: int, sections: list[dict]) -> tuple[list[dict], dict[int, str]]:
    """Chapters for the source panel: a `cover` chapter (pre-TOC front matter) plus one per
    section entry. Returns (chapters, page_no -> chapter id). Section keys can repeat across a
    document, so each entry gets a synthetic `sec{i}` id."""
    chaps: list[dict] = []
    if sections:
        first = min(s["start_page"] for s in sections)
        if first > 1:
            chaps.append({"ch": "cover", "title": "Cover", "start": 1, "end": first - 1})
        for i, s in enumerate(sections):
            chaps.append(
                {
                    "ch": f"sec{i}",
                    "title": (s.get("title") or s.get("key") or "?").strip(),
                    "roman": s.get("section_roman") or "",
                    "start": s["start_page"],
                    "end": s["end_page"],
                }
            )
    page_ch: dict[int, str] = {}
    fallback = chaps[-1]["ch"] if chaps else "sec0"
    for pno in range(1, page_count + 1):
        ch = fallback
        for c in chaps:
            if c["start"] <= pno <= c["end"]:
                ch = c["ch"]
                break
        page_ch[pno] = ch
    return chaps, page_ch


def _chapter_links(group: str, chaps: list[dict]) -> list[dict]:
    """Chapters whose title/roman matches the group's keywords — the 'where to look' quick links.
    A keyword prefixed `roman:` matches the Schedule-VI section roman numeral instead of the title."""
    kws = GROUP_CHAPTER_KEYWORDS.get(group, [])
    out: list[dict] = []
    for c in chaps:
        t = c["title"].lower()
        if c["ch"] == "cover" and "cover" in kws:
            out.append(c)
            continue
        for kw in kws:
            if kw.startswith("roman:") and c.get("roman", "") == kw[len("roman:"):]:
                out.append(c)
                break
            if kw not in ("cover",) and kw in t:
                out.append(c)
                break
    return out


def _render_grid(grid: list[list[str]]) -> str:
    if not grid:
        return '<table class="tb"></table>'
    rows_html = []
    for i, row in enumerate(grid):
        tag = "th" if i == 0 else "td"
        cells = "".join(f"<{tag}>{_esc(str(c))}</{tag}>" for c in row)
        rows_html.append(f"<tr>{cells}</tr>")
    return f'<table class="tb">{"".join(rows_html)}</table>'


def _render_dossier(
    doc_id: str, rows: list[dict], pages: dict[int, str],
    tables: dict[int, list[list[list[str]]]], sections: list[dict],
    annotator: str = "",
) -> str:
    chaps, page_ch = _assign_chapters(len(pages), sections)

    # --- source pane (chapter-tabbed page text + tables) ---
    src = ['<h2>Source</h2>', '<div class="controls">', '<select id="chap" onchange="setChapter(this.value)">',
           '<option value="all">All pages</option>']
    for c in chaps:
        title = _esc(c["title"])
        src.append(f'<option value="{c["ch"]}" data-title="{title}">{title} (pp {c["start"]}-{c["end"]})</option>')
    src.append('</select>')
    src.append('<input id="sq" placeholder="search page text + tables..." oninput="searchPages()">')
    src.append('</div>')
    src.append('<div id="pages">')
    for pno in sorted(pages):
        ch = page_ch.get(pno, "sec0")
        src.append(f'<div class="page" data-ch="{ch}" data-p="{pno}">')
        src.append(f'<b class="pgno">p.{pno}</b> <a href="source.pdf#page={pno}">pdf</a>')
        tbs = tables.get(pno, [])
        if tbs:
            src.append(f'<details class="tbwrap"><summary>{len(tbs)} table(s)</summary>')
            for grid in tbs:
                src.append(_render_grid(grid))
            src.append('</details>')
        src.append(f'<pre>{_esc(pages[pno])}</pre>')
        src.append('</div>')
    src.append('</div>')

    # --- form pane (fields grouped by schema section, with where-to-look links) ---
    by_sec: dict[str, list[dict]] = {}
    for r in rows:
        by_sec.setdefault(_group_of(r["path"]), []).append(r)
    order = [s for s in SECTION_ORDER if s in by_sec] + [s for s in by_sec if s not in SECTION_ORDER]

    body = [
        f'<h1>{_esc(doc_id)}</h1>',
        f'<p>Schema v{GOLD_SCHEMA_VERSION} · source <a href="source.pdf">PDF</a> ({len(pages)} pages)</p>',
        '<div id="tally">filled <b id="n">0</b> · gaps <b id="g">0</b> · '
        'placeholders <b id="p">0</b> · untouched <b id="u">0</b> '
        '<span id="donebadge" class="badge" style="display:none">✔ complete</span> · '
        '<input id="fq" placeholder="filter fields..." oninput="filter()"> · '
        f'annotator <input id="annotator" style="width:130px" placeholder="your id" value="{_esc(annotator)}"> '
        '<span id="saved" class="saved"></span>'
        '<input id="docid" type="hidden" value="' + _esc(doc_id) + '">' +
        '<input id="sver" type="hidden" value="' + GOLD_SCHEMA_VERSION + '"></div>',
        _HOWTO,
    ]
    for sec in order:
        links = _chapter_links(sec, chaps)
        where = ""
        if links:
            btns = " · ".join(
                f'<button onclick="gotoChapter(\'{c["ch"]}\')">{_esc(c["title"])} (pp {c["start"]}-{c["end"]})</button>'
                for c in links
            )
            where = f'<span class="where">→ look in: {btns}</span>'
        body.append(f'<h2 class="section">{_esc(sec)}{where}</h2>')
        body.append(f'<div id="sec-{_esc(sec)}">')
        for r in by_sec[sec]:
            body.append(_render_row(r))
        body.append('</div>')

    body.append('<h2 class="section">additional gaps (one per line: /pointer | reason | note) — prefer the per-field checkbox</h2>')
    body.append('<textarea id="gaps" style="width:100%;height:80px;font-family:monospace;font-size:12px"></textarea>')
    body.append('<h2 class="section">placeholders (one per line: /pointer | page | quote)</h2>')
    body.append('<textarea id="placeholders" style="width:100%;height:80px;font-family:monospace;font-size:12px"></textarea>')
    body.append('<h2 class="section">notes</h2>')
    body.append('<textarea id="notes" style="width:100%;height:60px"></textarea>')
    body.append('<p class="hint">Mark a row <b>“document does not disclose”</b> instead of guessing. '
                'Every filled row needs a page + a verbatim quote. Draft autosaves to this browser. '
                'When done, <b>Finish &amp; submit</b> writes the fill file and shows your receipt.</p>')
    body.append('<button onclick="submitFill()">Finish &amp; submit</button> '
                '<button onclick="pickSaveFile()">Save draft to file</button> '
                '<button onclick="clearDraft()">Clear saved draft</button>')
    body.append('<div id="receipt"></div>')

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>gold dossier {_esc(doc_id)}</title>
<style>{_DOSSIER_CSS}</style></head><body>
<div id="wrap">
<div id="src">{''.join(src)}</div>
<div id="form">{''.join(body)}</div>
</div>
<script>
const DOCID={json.dumps(doc_id)};
const KEY='gold-fill-'+DOCID;
{_JS}
{_DOSSIER_JS}
</script></body></html>"""


# --- form rendering -------------------------------------------------------


def _concretize_leaves(leaves: list[Leaf]) -> list[dict]:
    """Expand list templates into concrete slots for the form."""
    out: list[dict] = []
    for leaf in leaves:
        segs = leaf.path.split(".")
        concrete: list[str] = []
        _concretize(DRHPExtraction, segs, 0, [], [], concrete)
        for cpath in concrete:
            out.append(
                {"path": cpath, "kind": leaf.kind, "values": leaf.values, "description": leaf.description}
            )
    return out


def _concretize(model_cls, segs, i, conc, tmpl, out) -> None:
    if i == len(segs):
        out.append(".".join(conc))
        return
    seg = segs[i]
    name = seg[:-2] if seg.endswith("[]") else seg
    field = model_cls.model_fields[name]
    kind, payload = _classify(field.annotation)
    if kind == "list" and payload[0] == "model":
        n = SLOTS.get(".".join([*tmpl, name]), DEFAULT_SLOTS)
        for k in range(n):
            _concretize(payload[1], segs, i + 1, [*conc, f"{name}[{k}]"], [*tmpl, name], out)
    else:
        next_model = payload if kind == "model" else model_cls
        _concretize(next_model, segs, i + 1, [*conc, name], [*tmpl, name], out)


def _page_texts(doc_id: str) -> dict[int, str]:
    doc = json.loads((REPO / "data" / "parsed" / doc_id / "document.json").read_text())
    return {p["page_no"]: p.get("text", "") for p in doc["pages"]}


def _pdf_path(doc_id: str) -> str:
    for line in (REPO / "data" / "manifest.jsonl").open():
        rec = json.loads(line)
        if rec["doc_id"] == doc_id:
            return str((REPO / "data" / rec["local_path"]).resolve())
    return ""


_CSS = """
body{font:14px/1.45 system-ui,sans-serif;margin:0;color:#1a1a1a}
#wrap{display:grid;grid-template-columns:420px 1fr;height:100vh}
#src{border-right:1px solid #ddd;display:flex;flex-direction:column;background:#f7f7f7}
#src h2{font-size:14px;padding:8px 12px;margin:0;border-bottom:1px solid #ddd}
#search{padding:8px 12px;border-bottom:1px solid #ddd}
#search input{width:100%;padding:6px;box-sizing:border-box}
#pages{overflow:auto;flex:1;padding:8px 12px}
.page{border-top:1px solid #eee;padding:8px 0;font-size:12px}
.page b{color:#2563eb}
.page pre{white-space:pre-wrap;margin:4px 0 0;font-size:12px;color:#333;max-height:220px;overflow:auto}
#form{overflow:auto;padding:0 16px 40px}
#tally{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #ccc;z-index:5}
h2.section{font-size:16px;margin:22px 0 6px;border-bottom:2px solid #333;padding-bottom:2px}
.row{border:1px solid #e6e6e6;border-radius:6px;padding:8px 10px;margin:6px 0;background:#fafafa}
.row .p{font-family:monospace;font-size:12px;font-weight:700}
.row .h{font-size:11px;color:#555;margin:2px 0 4px}
.row .d{font-size:11px;color:#777;margin:2px 0 4px}
.row input,.row select{padding:3px 5px;font-size:13px;box-sizing:border-box}
.row .val{min-width:180px}
.row .pg{width:56px}
.row .qt{width:100%;margin-top:4px;font-family:monospace;font-size:12px}
.money{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.money input,.money select{width:auto}
.money label{font-size:10px;color:#777;display:flex;flex-direction:column;gap:1px}
button{margin-top:10px;padding:7px 16px;cursor:pointer}
.hidden{display:none}
.badge{background:#e6f6ea;color:#0a7d32;border:1px solid #b6e2c3;border-radius:10px;padding:1px 8px;font-weight:700}
.saved{font-size:11px;color:#888}
.row.gaprow{background:#fff8e6;border-color:#e6d08a}
.row .gapwrap{font-size:11px;color:#8a6d00;margin-top:5px}
.hint{font-size:12px;color:#555;background:#f4f7ff;border-left:3px solid #b9c8ff;padding:6px 10px;border-radius:0 4px 4px 0}
</style>"""

_JS = r"""
function moneyVal(row){
  const o={};
  row.querySelectorAll('.money input,.money select').forEach(e=>{if(e.value.trim())o[e.dataset.k]=e.value.trim();});
  // Currency has a default of INR; it is not a value on its own. Treat a row that has nothing
  // but the default currency as untouched, otherwise every money row counts as "filled".
  const hasAmount=Object.keys(o).some(k=>k!=='currency');
  return hasAmount?o:{};
}
function rowVal(row){
  const k=row.dataset.kind;
  if(k==='money') return moneyVal(row);
  const v=row.querySelector('.val');
  return v?v.value.trim():'';
}
function rowHas(row){
  const k=row.dataset.kind;
  if(k==='money'){if(Object.keys(moneyVal(row)).length)return true;}
  else{const v=row.querySelector('.val');if(v&&v.value.trim())return true;}
  return !!(row.querySelector('.pg').value.trim()||row.querySelector('.qt').value.trim());
}
function syncRow(row){
  if(!row)return;
  const chk=row.querySelector('.gapchk');
  const gap=!!(chk&&chk.checked);
  row.dataset.state=gap?'gap':(rowHas(row)?'filled':'');
  row.classList.toggle('gaprow',gap);
}
function placeholderPointers(){
  const known=new Set([...document.querySelectorAll('.row')].map(r=>'/'+ptr(r.dataset.path)));
  const out=new Set();
  document.getElementById('placeholders').value.split('\n').forEach(l=>{
    const t=l.trim();if(!t)return;
    const head=(t.split('|')[0]||'').trim();
    const pointer=head.startsWith('/')?head:('/'+head.replace(/\[(\d+)\]/g,'.$1').split('.').join('/'));
    if(known.has(pointer))out.add(pointer);
  });
  return out;
}
function tally(){
  const phs=placeholderPointers();
  let f=0,g=0,p=0,u=0;
  document.querySelectorAll('.row').forEach(r=>{
    syncRow(r);
    const s=r.dataset.state;
    if(s==='gap')g++;else if(s==='filled')f++;
    else if(phs.has('/'+ptr(r.dataset.path)))p++;
    else u++;
  });
  document.getElementById('n').textContent=f;
  document.getElementById('g').textContent=g;
  document.getElementById('p').textContent=p;
  document.getElementById('u').textContent=u;
  document.getElementById('donebadge').style.display=u===0?'inline-block':'none';
}
let _tt=null;
function scheduleTally(){clearTimeout(_tt);_tt=setTimeout(tally,120);}
let _st=null;
function save(){
  clearTimeout(_st);
  _st=setTimeout(()=>{
    try{
      localStorage.setItem(KEY,JSON.stringify(collectState()));
      document.getElementById('saved').textContent='saved '+new Date().toLocaleTimeString();
    }catch(e){document.getElementById('saved').textContent='autosave failed';}
  },500);
}
function collectState(){
  const rows={};
  document.querySelectorAll('.row').forEach(r=>{
    const k=r.dataset.kind;
    const o={gap:!!(r.querySelector('.gapchk')&&r.querySelector('.gapchk').checked),
             page:r.querySelector('.pg').value.trim(),
             quote:r.querySelector('.qt').value.trim()};
    if(k==='money'){o.money=moneyVal(r);}
    else{const v=r.querySelector('.val');o.value=v?v.value.trim():'';}
    rows[r.dataset.path]=o;
  });
  return {docid:DOCID,annotator:document.getElementById('annotator').value,
          notes:document.getElementById('notes').value,
          gapsText:document.getElementById('gaps').value,
          phText:document.getElementById('placeholders').value,
          rows:rows,ts:Date.now()};
}
function hydrate(){
  let st;
  try{const raw=localStorage.getItem(KEY);if(!raw)return;st=JSON.parse(raw);}catch(e){return;}
  if(st.annotator)document.getElementById('annotator').value=st.annotator;
  document.getElementById('notes').value=st.notes||'';
  document.getElementById('gaps').value=st.gapsText||'';
  document.getElementById('placeholders').value=st.phText||'';
  document.querySelectorAll('.row').forEach(r=>{
    const s=(st.rows||{})[r.dataset.path];if(!s)return;
    if(s.page)r.querySelector('.pg').value=s.page;
    if(s.quote)r.querySelector('.qt').value=s.quote;
    if(r.dataset.kind==='money'){
      if(s.money)r.querySelectorAll('.money input,.money select').forEach(e=>{
        if(s.money[e.dataset.k]!=null)e.value=s.money[e.dataset.k];
      });
    }else{
      const v=r.querySelector('.val');if(v&&s.value!=null)v.value=s.value;
    }
    const c=r.querySelector('.gapchk');if(c&&s.gap)c.checked=true;
  });
  tally();
  document.getElementById('saved').textContent='restored draft';
}
function filter(){
  const q=document.getElementById('fq').value.toLowerCase();
  document.querySelectorAll('.row').forEach(r=>{
    const t=r.querySelector('.p').textContent.toLowerCase();
    r.classList.toggle('hidden',!t.includes(q));
  });
}
function searchPages(){
  const q=document.getElementById('sq').value.toLowerCase();
  document.querySelectorAll('.page').forEach(p=>{
    p.style.display=p.textContent.toLowerCase().includes(q)?'':'none';
  });
}
function ptr(p){return p.replace(/\[(\d+)\]/g,'.$1').split('.').join('/');}
function buildFill(){
  const rows=[],gaps=[];
  document.querySelectorAll('.row').forEach(r=>{
    syncRow(r);
    const kind=r.dataset.kind,path=r.dataset.path;
    const pg=r.querySelector('.pg').value.trim(),qt=r.querySelector('.qt').value.trim();
    if(r.dataset.state==='gap'){
      gaps.push({pointer:'/'+ptr(path),reason:'not_disclosed',note:''});
      return;
    }
    let val=kind==='money'?moneyVal(r):(r.querySelector('.val')?r.querySelector('.val').value.trim():'');
    if((val&&(typeof val!=='object'||Object.keys(val).length))||pg||qt){
      rows.push({path:path,kind:kind,value:val,page:pg?parseInt(pg):null,quote:qt});
    }
  });
  document.getElementById('gaps').value.split('\n').forEach(l=>{
    const t=l.trim();if(!t)return;
    const m=t.match(/^(\S+)\s*(?:\|\s*([^|]*)\s*\|\s*([^|]*))?$/);
    if(m)gaps.push({pointer:m[1],reason:(m[2]||'not_disclosed').trim(),note:(m[3]||'').trim()});
  });
  const phs=[];
  const knownPaths=new Set([...document.querySelectorAll('.row')].map(r=>'/'+ptr(r.dataset.path)));
  document.getElementById('placeholders').value.split('\n').forEach(l=>{
    const t=l.trim();if(!t)return;
    const p=t.split('|');
    const head=(p[0]||'').trim();
    const pointer=head.startsWith('/')?head:('/'+head.replace(/\[(\d+)\]/g,'.$1').split('.').join('/'));
    if(knownPaths.has(pointer)){
      phs.push({pointer:pointer,page:(p[1]||'').trim(),quote:(p.slice(2).join('|')||'').trim()});
    }else if(phs.length){
      const last=phs[phs.length-1];
      last.quote=(last.quote?last.quote+' ':'')+t;
    }
  });
  return {doc_id:DOCID,annotator:document.getElementById('annotator').value,
          schema_version:document.getElementById('sver').value,
          rows:rows,gaps:gaps,placeholders:phs,
          notes:document.getElementById('notes').value};
}
function exportJSON(){
  const u=parseInt(document.getElementById('u').textContent||'0');
  if(u>0 && !confirm(u+' rows are still untouched (neither filled nor marked as a gap). Export anyway?'))return;
  const out=buildFill();
  const blob=new Blob([JSON.stringify(out,null,2)],{type:'application/json'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);
  a.download=DOCID+'.fill.json';a.click();
}
function clearDraft(){
  if(!confirm('Clear the saved draft for this document? The form will reset on reload.'))return;
  try{localStorage.removeItem(KEY);}catch(e){}
  location.reload();
}
document.addEventListener('DOMContentLoaded',()=>{hydrate();});
document.addEventListener('input',e=>{
  const r=e.target.closest&&e.target.closest('.row');
  if(r)syncRow(r);
  scheduleTally();save();
});
document.addEventListener('change',e=>{
  const r=e.target.closest&&e.target.closest('.row');
  if(r)syncRow(r);
  tally();save();
});
"""

_DOSSIER_CSS = """
body{font:14px/1.45 system-ui,sans-serif;margin:0;color:#1a1a1a}
#wrap{display:grid;grid-template-columns:minmax(380px,44%) 1fr;height:100vh}
#src{border-right:1px solid #ddd;display:flex;flex-direction:column;background:#f7f7f7;min-width:0}
#src h2{font-size:14px;padding:8px 12px;margin:0;border-bottom:1px solid #ddd}
.controls{padding:8px 10px;border-bottom:1px solid #ddd;display:flex;gap:8px;flex-wrap:wrap}
.controls select,.controls input{padding:4px 6px;font-size:13px}
.controls input{flex:1;min-width:120px}
#pages{overflow:auto;flex:1;padding:8px 12px}
.page{border-top:1px solid #eee;padding:10px 0;font-size:12px}
.page b.pgno{color:#2563eb;font-size:13px}
.page pre{white-space:pre-wrap;margin:4px 0 0;font-size:12px;color:#333}
table.tb{border-collapse:collapse;margin:6px 0;font-size:11px;background:#fff;max-width:100%}
table.tb td,table.tb th{border:1px solid #ccc;padding:2px 6px;vertical-align:top}
details.tbwrap{margin:6px 0}
details.tbwrap summary{cursor:pointer;font-size:12px;color:#666}
#form{overflow:auto;padding:0 16px 40px}
#tally{position:sticky;top:0;background:#fff;padding:8px 0;border-bottom:1px solid #ccc;z-index:5}
#howto{background:#f4f7ff;border:1px solid #b9c8ff;border-radius:6px;padding:10px 14px;margin:14px 0}
#howto summary{cursor:pointer;font-weight:700}
#howto table{border-collapse:collapse;font-size:12px;margin:8px 0;width:100%}
#howto td,#howto th{border:1px solid #ddd;padding:4px 8px;text-align:left;vertical-align:top}
#howto code{background:#eef;padding:0 3px;border-radius:3px}
h2.section{font-size:16px;margin:22px 0 6px;border-bottom:2px solid #333;padding-bottom:2px}
.where{font-size:12px;font-weight:400;color:#2563eb;margin-left:8px}
.where button{cursor:pointer;border:none;background:none;color:#2563eb;text-decoration:underline;padding:0;font-size:12px}
.row{border:1px solid #e6e6e6;border-radius:6px;padding:8px 10px;margin:6px 0;background:#fafafa}
.row .p{font-family:monospace;font-size:12px;font-weight:700}
.row .h{font-size:11px;color:#555;margin:2px 0 4px}
.row .d{font-size:11px;color:#777;margin:2px 0 4px}
.row input,.row select{padding:3px 5px;font-size:13px;box-sizing:border-box}
.row .val{min-width:180px}
.row .pg{width:56px}
.row .qt{width:100%;margin-top:4px;font-family:monospace;font-size:12px}
.money{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
.money input,.money select{width:auto}
.money label{font-size:10px;color:#777;display:flex;flex-direction:column;gap:1px}
button{margin-top:10px;padding:7px 16px;cursor:pointer}
.hidden{display:none}
.badge{background:#e6f6ea;color:#0a7d32;border:1px solid #b6e2c3;border-radius:10px;padding:1px 8px;font-weight:700}
.saved{font-size:11px;color:#888}
.row.gaprow{background:#fff8e6;border-color:#e6d08a}
.row .gapwrap{font-size:11px;color:#8a6d00;margin-top:5px}
.hint{font-size:12px;color:#555;background:#f4f7ff;border-left:3px solid #b9c8ff;padding:6px 10px;border-radius:0 4px 4px 0}
#receipt{display:none;margin-top:14px;background:#e6f6ea;border:1px solid #b6e2c3;border-radius:8px;padding:12px 16px;font-size:13px}
#receipt pre{white-space:pre-wrap;font-family:monospace;font-size:12px;background:#fff;padding:8px;border:1px solid #ccc;max-height:200px;overflow:auto}
"""

_HOWTO = """<details id="howto" open>
<summary>How to label this document — read me first</summary>
<p>Fill each field below from the <b>source PDF</b> (left panel: page text + tables). Every value you
fill needs its <b>page number</b> and a <b>verbatim quote</b> from that page — a value without a quote is
worthless and will be rejected on submission. If the document does <b>not</b> disclose a field, tick
<b>“document does not disclose → record gap”</b> — never invent a number, never type 0 or a guess.</p>
<table>
<tr><th>Rule</th><th>What to do</th></tr>
<tr><td><b>Money</b></td><td>Put the printed number in <code>source_value</code> + <code>source_unit</code>
(lakh / million / billion / crore / whole rupees) and its <code>currency</code>. The INR-crore
<code>value_crore</code> is computed for you automatically for INR amounts — leave it blank unless the
document itself already prints the crore figure. Never convert a foreign currency; leave
<code>value_crore</code> blank for non-INR amounts.</td></tr>
<tr><td><b>Shareholding</b></td><td>The summary table always lists three categories: (A) Promoter and
Promoter Group, (B) Public, (C) Non-Promoter-Non-Public. Enter <b>only</b> the categories that actually
hold shares (more than 0%). When a category shows <code>-</code> or <code>0</code> (no holding), leave it
out entirely — do not add a row for it and do not tick “document does not disclose”.</td></tr>
<tr><td><b>[●] placeholders</b></td><td>A <code>[●]</code> / <code>[·]</code> is not a number. Leave the field
blank and record it under <b>placeholders</b> (bottom of the form). Never type the bullet or a guess.</td></tr>
<tr><td><b>offer_type</b></td><td>The <b>book-building method</b> (book_built_100 / book_built_75 / fixed_price /
composite) — NOT whether the offer is fresh vs OFS. It is stated on the cover page.</td></tr>
<tr><td><b>proceeds_received</b></td><td>A true/false switch. <b>false</b> only for a pure offer-for-sale
(no fresh issue). <b>true</b> for a fresh issue or a mixed offer. Never paste a sentence.</td></tr>
<tr><td><b>Absent ≠ null</b></td><td>Something the document is silent about is a <b>gap</b>, never a
plausible-looking invented value.</td></tr>
</table>
<p><b>Workflow:</b> work section by section, top to bottom. The <b>“look in”</b> link under each section
jumps the source panel to the right chapter. Your draft autosaves in this browser; use
<b>Finish &amp; submit</b> when every row is either filled or gap-marked.</p>
</details>"""

_DOSSIER_JS = """
let _fsHandle=null;
function annotatorId(){return document.getElementById('annotator').value.trim();}
function fileName(){return (annotatorId()||'anonymous')+'__'+DOCID+'.fill.json';}
async function pickSaveFile(){
  try{
    const h=await window.showSaveFilePicker({
      suggestedName:fileName(),
      types:[{description:'Gold fill JSON',accept:{'application/json':['.json']}}]
    });
    _fsHandle=h;
    await writeFile(buildFill());
    document.getElementById('saved').textContent='saving to '+h.name;
  }catch(e){
    if(e && e.name!=='AbortError'){
      console.error(e);
      alert('Save-to-file needs Chrome or Edge. Otherwise use Finish & submit, which downloads the file.');
    }
  }
}
async function writeFile(obj){
  if(!_fsHandle)return;
  const w=await _fsHandle.createWritable();
  await w.write(JSON.stringify(obj,null,2));
  await w.close();
}
function setChapter(ch){document.getElementById('chap').value=ch;searchPages();}
function gotoChapter(ch){setChapter(ch);}
function searchPages(){
  const q=document.getElementById('sq').value.toLowerCase();
  const ch=document.getElementById('chap').value;
  document.querySelectorAll('.page').forEach(p=>{
    const inCh=(ch==='all'||p.dataset.ch===ch);
    const inQ=(!q||p.textContent.toLowerCase().includes(q));
    p.style.display=(inCh&&inQ)?'':'none';
  });
}
function submitFill(){
  const u=parseInt(document.getElementById('u').textContent||'0');
  if(u>0 && !confirm(u+' rows are still untouched (neither filled nor marked as a gap). Submit anyway?'))return;
  if(!annotatorId() && !confirm('Annotator id is empty. Submit as \"anonymous\"?'))return;
  const out=buildFill();
  const blob=new Blob([JSON.stringify(out,null,2)],{type:'application/json'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);
  a.download=fileName();a.click();
  writeFile(out).catch(()=>{});
  const f=parseInt(document.getElementById('n').textContent||'0');
  const g=parseInt(document.getElementById('g').textContent||'0');
  const r=document.getElementById('receipt');
  r.style.display='block';
  r.innerHTML='<b>Submitted (draft):</b> '+fileName()+
    '<br>rows filled: '+f+' · gaps: '+g+' · schema '+out.schema_version+
    '<br>Hand the <code>.fill.json</code> to the operator, who runs '+
    '<code>python scripts/24_submit_gold.py</code> to validate and open the pull request.'+
    '<pre>'+JSON.stringify({doc_id:out.doc_id,annotator:out.annotator,rows:out.rows.length,gaps:out.gaps.length,placeholders:out.placeholders.length},null,2)+'</pre>';
}
"""


def _render_form(doc_id: str, rows: list[dict]) -> str:
    pages = _page_texts(doc_id)
    pdf = _pdf_path(doc_id)

    # source pane
    src = ['<h2>Source pages</h2>', '<div id="search"><input id="sq" placeholder="search page text..." oninput="searchPages()"></div>', '<div id="pages">']
    for pno in sorted(pages):
        src.append(f'<div class="page" data-p="{pno}"><b>p.{pno}</b> <a href="file://{pdf}#page={pno}">pdf</a><pre>{_esc(pages[pno][:4000])}</pre></div>')
    src.append("</div>")

    # group rows by section
    by_sec: dict[str, list[dict]] = {}
    for r in rows:
        by_sec.setdefault(_group_of(r["path"]), []).append(r)
    order = [s for s in SECTION_ORDER if s in by_sec] + [s for s in by_sec if s not in SECTION_ORDER]

    body = [
        f'<h1>Gold label — {_esc(doc_id)}</h1>',
        f'<p>Schema v{GOLD_SCHEMA_VERSION} · PDF <a href="file://{pdf}">{Path(pdf).name}</a></p>',
        '<div id="tally">filled <b id="n">0</b> · gaps <b id="g">0</b> · '
        'placeholders <b id="p">0</b> · untouched <b id="u">0</b> '
        '<span id="donebadge" class="badge" style="display:none">✔ complete</span> · '
        '<input id="fq" placeholder="filter fields..." oninput="filter()"> · '
        'annotator <input id="annotator" style="width:120px" value="human"> '
        '<span id="saved" class="saved"></span>'
        '<input id="docid" type="hidden" value="' + _esc(doc_id) + '">' +
        '<input id="sver" type="hidden" value="' + GOLD_SCHEMA_VERSION + '"></div>',
    ]
    for sec in order:
        body.append(f'<h2 class="section">{_esc(sec)}</h2>')
        body.append(f'<div id="sec-{_esc(sec)}">')
        for r in by_sec[sec]:
            body.append(_render_row(r))
        body.append("</div>")

    body.append('<h2 class="section">additional gaps (one per line: /pointer | reason | note) — prefer the per-field checkbox</h2>')
    body.append('<textarea id="gaps" style="width:100%;height:80px;font-family:monospace;font-size:12px"></textarea>')
    body.append('<h2 class="section">placeholders (one per line: /pointer | page | quote)</h2>')
    body.append('<textarea id="placeholders" style="width:100%;height:80px;font-family:monospace;font-size:12px"></textarea>')
    body.append('<h2 class="section">notes</h2>')
    body.append('<textarea id="notes" style="width:100%;height:60px"></textarea>')
    body.append('<p class="hint">Mark a row <b>“document does not disclose”</b> instead of guessing. '
                'Every filled row needs a page + a verbatim quote. Draft autosaves to this browser; '
                'export the JSON when complete.</p>')
    body.append('<button onclick="exportJSON()">Export fill JSON</button> '
                '<button onclick="clearDraft()">Clear saved draft</button>')

    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>gold {_esc(doc_id)}</title>
<style>{_CSS}</style></head><body>
<div id="wrap">
<div id="src">{''.join(src)}</div>
<div id="form">{''.join(body)}</div>
</div>
<script>
const DOCID={json.dumps(doc_id)};
const KEY='gold-fill-'+DOCID;
{_JS}
</script></body></html>"""


def _render_row(r: dict) -> str:
    p = _esc(r["path"])
    d = _esc(r["description"]) if r["description"] else ""
    hint = _esc(FIELD_HINTS.get(_canon(r["path"]), ""))
    hint_html = f'<div class="h">{hint}</div>' if hint else ""
    kind = r["kind"]
    val_html = ""
    if kind == "money":
        val_html = (
            '<div class="money">'
            '<label>value_crore <input data-k="value_crore" placeholder="INR crore"></label>'
            '<label>source_value <input data-k="source_value"></label>'
            '<label>unit <select data-k="source_unit"><option value=""></option>'
            '<option>whole</option><option>lakh</option><option>million</option><option>crore</option>'
            '<option>billion</option><option>unknown</option></select></label>'
            '<label>currency <input data-k="currency" value="INR" style="width:56px"></label>'
            '<label>repr <input data-k="source_repr" style="width:180px"></label>'
            "</div>"
        )
    elif kind == "enum":
        opts = "".join(f'<option value="{_esc(v)}">{_esc(v)}</option>' for v in (r["values"] or []))
        val_html = f'<select class="val"><option value=""></option>{opts}</select>'
    elif kind == "bool":
        val_html = '<select class="val"><option value=""></option><option value="true">true</option><option value="false">false</option></select>'
    else:
        ph = {"int": "integer", "decimal": "Decimal", "date": "YYYY-MM-DD", "str_list": "comma-separated"}.get(kind, "value")
        val_html = f'<input class="val" placeholder="{ph}">'
    return (
        f'<div class="row" data-path="{p}" data-kind="{kind}">'
        f'<div class="p">{p}</div>'
        f'<div class="d">{d}</div>'
        f'{hint_html}'
        f'<div>{val_html} <input class="pg" placeholder="page"> </div>'
        f'<input class="qt" maxlength="400" placeholder="verbatim quote (≤400 chars)">'
        f'<div class="gapwrap"><label><input type="checkbox" class="gapchk"> '
        f'document does not disclose → record gap</label></div>'
        "</div>"
    )


def _esc(s: str) -> str:
    return (
        str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    )


if __name__ == "__main__":
    app()
