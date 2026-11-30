#!/usr/bin/env python3
"""Gold-set selection (P3, O4/D20). Deterministic, no LLM in the loop.

    python scripts/20_select_gold.py --write    # emit the 5-doc pilot list + verify (single-command app)

The gold set is 100 human-annotated documents drawn from the dev + test splits (the eval
splits; the train split is for model training and needs no gold). The PILOT is 5 documents
from the DEV split only (2024 H1), so that test is never touched before a release candidate
(AGENTS.md rule 3).

Selection is pinned, not generated: the 5 are chosen once for diversity and recorded here so
the pilot cannot drift. `verify` re-checks the pinned list against the current manifest.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()

# Pinned 2026-11-30. Five DEV-split DRHPs, one per sector, all ~mixed offers (the 2024-H1
# market is dominated by mixed offers — see docs/gold/FINDINGS-gold-pilot-2026-11-30.md).
PILOT_DOCS: tuple[tuple[str, str], ...] = (
    ("bajaj-housing-finance-limited_2024-06-14_drhp_v1", "housing finance (financial services)"),
    ("belstar-microfinance-limited_2024-05-06_drhp_v1", "NBFC-MFI (financial services)"),
    ("waaree-energies-limited_2024-01-02_drhp_v1", "solar manufacturing (industrial, capex)"),
    ("bazaar-style-retail-limited_2024-03-18_drhp_v1", "value retail (consumer)"),
    ("le-travenues-technology-limited_2024-02-15_drhp_v1", "travel technology (OFS-heavy)"),
)

# The 20 D28 gate docs are machine-touched and some are hand-checked; keep gold off them so a
# gold label is never mistaken for gate output.
GATE_DOCS = {
    "aster-dm-healthcare-limited_2017-08-14_drhp_v1",
    "sahara-prime-city-limited_2009-10-01_drhp_v1",
    "tata-capital-limited_2025-08-04_revised_drhp_v1",
    "nuziveedu-seeds-limited_2015-04-23_drhp_v1",
    "brainbees-solutions-limited_2024-05-06_drhp_v1",
    "tolins-tyres-limited_2024-02-26_drhp_v1",
    "hdfc-standard-life-insurance-company-limited_2017-08-21_drhp_v1",
    "hdb-financial-services-limited_2024-11-05_drhp_v1",
    "ircon-international-limited_2018-03-28_drhp_v1",
    "metropolis-healthcare-limited_2018-09-28_drhp_v1",
    "canara-hsbc-life-insurance-company-limited_2025-05-02_drhp_v1",
    "bptp-limited_2009-12-30_drhp_v1",
    "hathway-cable-and-datacom-limited_2009-09-30_drhp_v1",
    "house-of-pearl-fashions-limited_2006-11-02_drhp_v1",
    "coffee-day-enterprises-limited_2015-06-30_drhp_v1",
    "emaar-mgf-land-limited_2010-10-04_drhp_v1",
    "sael-industries-limited_2025-11-07_drhp_v1",
    "tvs-supply-chain-solutions-limited_2023-05-03_drhp_v1",
    "gmr-energy-limited_2014-04-03_drhp_v1",
    "pine-labs-limited_2025-07-07_drhp_v1",
}


def _split(filing_date: str) -> str:
    if filing_date <= "2023-12-31":
        return "train"
    if filing_date <= "2024-06-30":
        return "dev"
    return "test"


def _manifest() -> list[dict]:
    return [json.loads(line) for line in (Path("data") / "manifest.jsonl").open()]


@app.command()
def pilot(write: bool = typer.Option(False, "--write")) -> None:
    """Emit and verify the pinned 5-doc pilot list."""
    recs = _manifest()
    by_id = {r["doc_id"]: r for r in recs}
    rows = []
    for doc_id, sector in PILOT_DOCS:
        r = by_id.get(doc_id)
        parsed = (Path("data/parsed") / doc_id / "document.json").exists()
        sections = (Path("data/sections") / f"{doc_id}.json").exists()
        rows.append(
            {
                "doc_id": doc_id,
                "sector": sector,
                "filing_date": r.get("filing_date") if r else None,
                "split": _split(r["filing_date"]) if r else None,
                "page_count": r.get("page_count") if r else None,
                "parsed": parsed,
                "sections": sections,
                "in_gate": doc_id in GATE_DOCS,
            }
        )
    for row in rows:
        bad = []
        if row["split"] != "dev":
            bad.append(f"split={row['split']}")
        if row["in_gate"]:
            bad.append("in_gate")
        if not row["parsed"]:
            bad.append("no parse")
        if not row["sections"]:
            bad.append("no sections")
        flag = "" if not bad else f"  [red]BAD: {', '.join(bad)}[/red]"
        console.print(
            f"  {row['filing_date']}  {row['page_count']:>4}pp  "
            f"{row['doc_id'][:52]:52s}  {row['sector']}{flag}"
        )
    if write:
        out = Path("data/gold/pilot.json")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(rows, indent=2) + "\n")
        console.print(f"\nwrote {out}")
    console.print(f"\n{len(rows)} pilot documents (dev split, DRHP only).")


if __name__ == "__main__":
    app()
