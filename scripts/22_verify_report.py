#!/usr/bin/env python3
"""Render a teacher-extraction JSONL into a self-contained verification pack (HTML).

    python scripts/22_verify_report.py runs/<ts>-teacher/<doc_id>/extractions.jsonl

The pack lists every teacher claim — field, value, verbatim quote, page — with a click-to-open
link to the PDF page and the page's parsed text inline, plus a per-row OK/FLAG toggle and a
running tally. The human reads each row, checks the value against the quote (and, when in doubt,
the source page), and marks it. Verdicts can be exported as JSON.

This is the Option-C spot-check instrument: it measures the TEACHER's error rate, not a gold set.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

import typer
from rich.console import Console

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()


def _pdf_path(doc_id: str) -> Path:
    for line in (Path("data") / "manifest.jsonl").open():
        rec = json.loads(line)
        if rec["doc_id"] == doc_id:
            # manifest local_path is relative to data/ (see scripts/01_snapshot.py)
            return (Path.cwd() / "data" / rec["local_path"]).resolve()
    raise LookupError(doc_id)


def _page_texts(doc_id: str) -> dict[int, str]:
    doc = json.loads((Path("data/parsed") / doc_id / "document.json").read_text())
    return {p["page_no"]: p.get("text", "") for p in doc["pages"]}


_CSS = """
body{font:14px/1.5 system-ui,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;color:#1a1a1a}
h1{font-size:20px}h2{font-size:16px;margin-top:28px;border-bottom:1px solid #ddd;padding-bottom:4px}
.row{border:1px solid #e4e4e4;border-radius:6px;padding:10px 12px;margin:8px 0;background:#fafafa}
.row.flag{background:#fff3f0;border-color:#f5b8a8}
.f{font-family:monospace;font-size:13px;font-weight:700}
.v{font-family:monospace;font-size:13px;background:#eef;padding:1px 5px;border-radius:3px}
.q{color:#444;font-style:italic;margin:6px 0 2px}
.q:before{content:"\\201C";}.q:after{content:"\\201D"}
.pg a{font-size:12px;text-decoration:none;color:#2563eb}
details{margin-top:6px}details summary{cursor:pointer;font-size:12px;color:#666}
details pre{white-space:pre-wrap;font-size:12px;background:#fff;border:1px solid #eee;padding:8px;max-height:300px;overflow:auto}
label{font-size:12px;margin-right:14px;cursor:pointer}
#tally{position:sticky;top:0;background:#fff;padding:10px 0;border-bottom:1px solid #ccc}
button{margin-top:10px;padding:6px 14px;cursor:pointer}
"""


def _render(rows: list[dict], doc_id: str, pdf: Path) -> str:
    pages = _page_texts(doc_id)
    by_section: dict[str, list[dict]] = {}
    for r in rows:
        by_section.setdefault(r.get("section", "?"), []).append(r)

    body: list[str] = []
    for section, items in by_section.items():
        body.append(f"<h2>{html.escape(section)}</h2>")
        for r in items:
            page = r.get("page") or 0
            pdf_link = f"file://{pdf}#page={page}" if page else "#"
            field = html.escape(str(r["field"]))
            value = html.escape(str(r.get("value", "")))
            quote = html.escape(str(r.get("quote", "")))
            page_text = html.escape(pages.get(page, "(page not found in parse)"))
            body.append(
                f"""
<div class="row" id="r{len(body)}">
  <span class="f">{field}</span> = <span class="v">{value}</span>
  <span class="pg"> · <a href="{pdf_link}">PDF p.{page}</a></span>
  <div class="q">{quote}</div>
  <details><summary>show parsed page text</summary><pre>{page_text}</pre></details>
  <label><input type="radio" name="r{len(body)}" value="ok" onchange="tally()"> ✓ correct</label>
  <label><input type="radio" name="r{len(body)}" value="flag" onchange="tally()"> ✗ wrong</label>
</div>"""
            )

    total = len(rows)
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><title>verify {html.escape(doc_id)}</title>
<style>{_CSS}</style></head><body>
<h1>Verification pack — {html.escape(doc_id)}</h1>
<p>PDF: <a href="file://{pdf}">{pdf.name}</a> · {total} teacher extractions · group-by-section</p>
<div id="tally"><strong>marked</strong>: <span id="n">0</span>/<span id="tot">{total}</span>
 · <strong>flagged</strong>: <span id="f">0</span></div>
{''.join(body)}
<button onclick="exportV()">Export verdicts (JSON)</button>
<pre id="out" style="display:none"></pre>
<script>
function tally() {{
  let n=0,f=0; document.querySelectorAll('.row').forEach(row=>{{
    const on=row.querySelector('input:checked');
    if(on){{n++; if(on.value==='flag')f++; row.classList.toggle('flag', on.value==='flag');}}
  }});
  document.getElementById('n').textContent=n; document.getElementById('f').textContent=f;
}}
function exportV() {{
  const v=[]; document.querySelectorAll('.row').forEach(row=>{{
    const on=row.querySelector('input:checked');
    if(on) v.push({{field:row.querySelector('.f').textContent, verdict:on.value}});
  }});
  const pre=document.getElementById('out'); pre.style.display='block';
  pre.textContent=JSON.stringify(v,null,2);
  navigator.clipboard?.writeText(JSON.stringify(v));
}}
</script></body></html>"""


@app.command()
def render(extractions: str) -> None:
    """extractions: path to extractions.jsonl from scripts/21_teacher_extract.py"""
    p = Path(extractions)
    rows = [json.loads(line) for line in p.open() if line.strip()]
    doc_id = p.parent.name
    pdf = _pdf_path(doc_id)
    html_out = p.parent / "verify.html"
    html_out.write_text(_render(rows, doc_id, pdf))
    console.print(f"{len(rows)} rows -> {html_out}")
    console.print(f"PDF: {pdf}")


if __name__ == "__main__":
    app()
