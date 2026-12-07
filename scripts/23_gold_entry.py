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
import sys
import typing
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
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


def _canon(path: str) -> str:
    """`financials[0].years[2].revenue_crore` -> `financials[].years[].revenue_crore`."""
    import re as _re

    return _re.sub(r"\[\d+\]", "[]", path)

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


def _parse_value(kind: str, raw: typing.Any) -> typing.Any:
    if kind == "money":
        d = raw if isinstance(raw, dict) else {}
        kw: dict[str, typing.Any] = {}
        if d.get("currency"):
            kw["currency"] = str(d["currency"]).strip()
        if d.get("value_crore") not in (None, ""):
            kw["value_crore"] = Decimal(str(d["value_crore"]))
        if d.get("source_value") not in (None, ""):
            kw["source_value"] = Decimal(str(d["source_value"]))
        if d.get("source_unit"):
            kw["source_unit"] = str(d["source_unit"]).strip()
        if d.get("source_repr"):
            kw["source_repr"] = str(d["source_repr"]).strip()
        return _schema.Money(**kw)
    if kind == "str_list":
        if isinstance(raw, list):
            return [str(x).strip() for x in raw if str(x).strip()]
        return [s.strip() for s in str(raw).split(",") if s.strip()]
    s = str(raw).strip()
    if kind == "bool":
        return s.lower() in ("true", "1", "yes", "y")
    if kind == "int":
        return int(s)
    if kind == "decimal":
        return Decimal(s)
    if kind == "date":
        return date.fromisoformat(s)
    return s  # str / enum


# --- reconstruction -------------------------------------------------------


def _set_flat(data: dict, path: str, kind: str, raw: typing.Any) -> None:
    segs = _parse_dotted(path)
    cur: typing.Any = data
    cur_model: type[BaseModel] | None = DRHPExtraction
    value = _parse_value(kind, raw)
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
                span["quote"] = quote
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
    rows = doc.get("rows", [])
    extraction = _build_extraction(rows)
    extraction.evidence = _evidence_from(rows)
    gaps = doc.get("gaps", [])
    gap_models = []
    for g in gaps:
        pointer = g.get("pointer") or _to_pointer(g.get("path", ""))
        if not pointer or pointer == "/":
            continue
        gap_models.append(
            _schema.DisclosureGap(
                pointer=pointer,
                reason=g.get("reason", "not_disclosed"),
                note=(g.get("note") or "")[:400],
            )
        )
    extraction.disclosure_gaps = gap_models

    placeholders = doc.get("placeholders", [])
    ph_models = []
    for ph in placeholders:
        pointer = ph.get("pointer") or ""
        if not pointer or pointer == "/":
            continue
        kw = {"pointer": pointer, "token": "bullet"}
        if ph.get("page"):
            kw["page"] = int(ph["page"])
        if ph.get("quote"):
            kw["quote"] = str(ph["quote"])[:200]
        ph_models.append(_schema.Placeholder(**kw))
    extraction.placeholders = ph_models

    label = GoldLabel(
        doc_id=doc.get("doc_id") or p.parent.name,
        annotator=doc.get("annotator", ""),
        schema_version=GOLD_SCHEMA_VERSION,
        extraction=extraction,
        notes=doc.get("notes", "")[:2000],
    )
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
  return o;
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
function tally(){
  let f=0,g=0,u=0;
  document.querySelectorAll('.row').forEach(r=>{
    syncRow(r);
    const s=r.dataset.state;
    if(s==='gap')g++;else if(s==='filled')f++;else u++;
  });
  document.getElementById('n').textContent=f;
  document.getElementById('g').textContent=g;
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
function exportJSON(){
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
  document.getElementById('placeholders').value.split('\n').forEach(l=>{
    const t=l.trim();if(!t)return;
    const p=t.split('|');
    if(p.length>=1&&p[0].trim())phs.push({pointer:p[0].trim(),page:(p[1]||'').trim(),quote:(p.slice(2).join('|')||'').trim()});
  });
  const u=parseInt(document.getElementById('u').textContent||'0');
  if(u>0 && !confirm(u+' rows are still untouched (neither filled nor marked as a gap). Export anyway?'))return;
  const out={doc_id:DOCID,annotator:document.getElementById('annotator').value,
             schema_version:document.getElementById('sver').value,
             rows:rows,gaps:gaps,placeholders:phs,
             notes:document.getElementById('notes').value};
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
        'untouched <b id="u">0</b> '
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
        f'<div>{val_html} <input class="pg" placeholder="page"> </div>'
        f'<input class="qt" placeholder="verbatim quote (≤400 chars)">'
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
