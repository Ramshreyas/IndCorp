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

import importlib.util
import json
import sys
from collections import defaultdict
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

# The +25 test docs for the 30-doc pilot (5 pinned dev above + these). Frozen by `select30`
# on 2026-12-08: test split, born-digital, parsed+segmented, one per issuer, stratified by
# page-count tercile with sector round-robin. `verify30` re-checks the list against the manifest.
SELECT30_DOCS: tuple[str, ...] = (
    "dam-capital-advisors-limited_2024-09-10_drhp_v1",
    "ajax-engineering-limited_2024-10-04_drhp_v1",
    "advance-agrolife-limited_2025-04-02_drhp_v1",
    "amanta-healthcare-limited_2024-09-30_drhp_v1",
    "armee-infotech-limited_2025-10-06_drhp_v1",
    "aastha-spintex-limited_2025-10-09_drhp_v1",
    "grand-housing-limited_2025-10-08_drhp_v1",
    "emmvee-photovoltaic-power-limited_2025-07-15_drhp_v1",
    "anand-rathi-share-and-stock-brokers-limited_2024-12-23_drhp_v1",
    "allied-engineering-works-limited_2025-07-11_drhp_v1",
    "all-time-plastics-limited_2024-10-04_drhp_v1",
    "amagi-media-labs-limited_2025-07-31_drhp_v1",
    "aditya-infotech-limited_2024-10-03_drhp_v1",
    "aegis-vopak-terminals-limited_2024-11-25_drhp_v1",
    "avanse-financial-services-limited_2024-07-31_drhp_v1",
    "amir-chand-jagdish-kumar-exports-limited_2025-07-03_drhp_v1",
    "asset-reconstruction-company-india-limited_2025-08-04_drhp_v1",
    "aarvee-engineering-consultants-limited_2025-10-09_drhp_v1",
    "a-one-steels-india-limited_2025-01-10_drhp_v1",
    "nephrocare-health-services-limited_2025-08-12_drhp_v1",
    "capillary-technologies-india-limited_2025-06-20_drhp_v1",
    "acevector-limited_2025-12-09_revised_drhp_v1",
    "aye-finance-limited_2024-12-20_drhp_v1",
    "arisinfra-solutions-limited_2024-08-14_drhp_v1",
    "crystal-crop-protection-limited_2025-12-22_drhp_v1",
)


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


# --- 30-doc pilot selection (5 pinned dev + 25 stratified test) ------------------
# The pilot's job is to MEASURE hrs/doc and teacher error across the difficulty spread the
# 100-doc set will actually span, so the +25 are drawn from test (dev is covered by the 5
# pinned) and stratified by page-count tercile (the strongest hrs/doc driver) with sector
# round-robin within each tercile. Deterministic — no RNG, no LLM.


def _load_gate():
    spec = importlib.util.spec_from_file_location(
        "select_gate", Path(__file__).parent / "15_select_gate.py"
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sector_of(name: str, doc_id: str = "") -> str:
    return _load_gate().sector_of(name, doc_id)


def _gold_candidates() -> list[dict]:
    """Offer-family, born-digital, dev+test docs that parse + segment and are not gate/pilot."""
    recs = _manifest()
    gate: set[str] = set()
    for slot in _load_gate().PINNED.values():
        gate.update(slot)
    pilot = {d for d, _ in PILOT_DOCS}
    out: list[dict] = []
    for r in recs:
        if r.get("excluded_reason"):
            continue
        if r.get("doc_type") not in ("drhp", "revised_drhp"):
            continue
        if r.get("text_layer") != "born_digital":
            continue
        doc_id = r["doc_id"]
        if doc_id in gate or doc_id in pilot:
            continue
        # SEBI sometimes files an addendum under the base DRHP entry (doc_type == "drhp" while
        # the slug says "addendum"). An addendum is not a full offer document — the 30-field core
        # is not present — so exclude by slug, not just by doc_type.
        if "addendum" in doc_id.lower():
            continue
        # A full offer document is 100+ pages (D30); anything smaller is an addendum/notice/abridged
        # prospectus mislabelled, and a poor gold candidate.
        if r.get("page_count", 0) < 100:
            continue
        if not (Path("data/parsed") / doc_id / "document.json").exists():
            continue
        if not (Path("data/sections") / f"{doc_id}.json").exists():
            continue
        out.append(
            {
                "doc_id": doc_id,
                "issuer_slug": r.get("issuer_slug") or doc_id,
                "filing_date": r["filing_date"],
                "split": _split(r["filing_date"]),
                "pages": r.get("page_count", 0),
                "sector": _sector_of(r.get("issuer_name", ""), doc_id),
            }
        )
    return out


def _diversify(tier: list[dict], tgt: int, seen: set[str]) -> list[dict]:
    """Round-robin across sectors (classified first, `unknown` last), doc_id-stable order,
    one document per issuer across the whole pick."""
    by_sector: dict[str, list[dict]] = defaultdict(list)
    for c in tier:
        by_sector[c["sector"]].append(c)
    for sec in by_sector:
        by_sector[sec].sort(key=lambda c: c["doc_id"])
    sectors = sorted(by_sector, key=lambda s: (s == "unknown", s))
    picked: list[dict] = []
    while len(picked) < tgt and any(by_sector.values()):
        progressed = False
        for s in sectors:
            if len(picked) >= tgt:
                break
            bucket = by_sector[s]
            while bucket and bucket[0]["issuer_slug"] in seen:
                bucket.pop(0)
            if bucket:
                c = bucket.pop(0)
                seen.add(c["issuer_slug"])
                picked.append(c)
                progressed = True
        if not progressed:
            break
    return picked


def _pick25(cands: list[dict]) -> list[dict]:
    test = sorted(
        [c for c in cands if c["split"] == "test"], key=lambda c: (c["pages"], c["doc_id"])
    )
    m = len(test)
    thirds = [test[: m // 3], test[m // 3: 2 * m // 3], test[2 * m // 3:]]
    targets = [8, 8, 9]
    seen: set[str] = set()
    picked: list[dict] = []
    for tgt, tier in zip(targets, thirds, strict=True):
        picked.extend(_diversify(tier, tgt, seen))
    return picked


@app.command()
def select30() -> None:
    """Exploratory: compute and report the 25-doc stratified test pick (write select30.json)."""
    cands = _gold_candidates()
    picked = _pick25(cands)
    rows = []
    for c in picked:
        rows.append(
            {
                "doc_id": c["doc_id"],
                "filing_date": c["filing_date"],
                "split": c["split"],
                "pages": c["pages"],
                "sector": c["sector"],
            }
        )
    for r in rows:
        console.print(f"  {r['filing_date']}  {r['sector']:<13} {r['pages']:>4}pp  {r['doc_id']}")
    console.print(f"\n{len(rows)} test docs + 5 pinned dev = 30.")
    from collections import Counter

    console.print("sector spread:", dict(Counter(r["sector"] for r in rows)))
    pcs = sorted(r["pages"] for r in rows)
    console.print("page spread:", pcs[0], "->", pcs[-1])
    out = Path("data/gold/select30.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rows, indent=2) + "\n")
    console.print(f"wrote {out}")


@app.command()
def verify30() -> None:
    """Verify the pinned +25 (SELECT30_DOCS) against the manifest: test split, born-digital,
    parsed, segmented, 100+ pages, unique issuer, not a gate/pilot doc."""
    recs = _manifest()
    by_id = {r["doc_id"]: r for r in recs}
    gate: set[str] = set()
    for slot in _load_gate().PINNED.values():
        gate.update(slot)
    pilot = {d for d, _ in PILOT_DOCS}
    bad: list[str] = []
    for doc_id in SELECT30_DOCS:
        r = by_id.get(doc_id)
        probs: list[str] = []
        if not r:
            probs.append("missing from manifest")
        else:
            if _split(r["filing_date"]) != "test":
                probs.append(f"split={_split(r['filing_date'])}")
            if r.get("page_count", 0) < 100:
                probs.append(f"pages={r.get('page_count')}")
            if r.get("text_layer") != "born_digital":
                probs.append(f"text_layer={r.get('text_layer')}")
            if "addendum" in doc_id.lower():
                probs.append("addendum")
            if doc_id in gate or doc_id in pilot:
                probs.append("gate/pilot")
        if not (Path("data/parsed") / doc_id / "document.json").exists():
            probs.append("no parse")
        if not (Path("data/sections") / f"{doc_id}.json").exists():
            probs.append("no sections")
        sec = _sector_of((r or {}).get("issuer_name", ""), doc_id) if r else "?"
        flag = "" if not probs else f"  [red]BAD: {', '.join(probs)}[/red]"
        console.print(
            f"  {_split(r['filing_date']) if r else '?':<5} {sec:<13} "
            f"{(r or {}).get('page_count', 0):>4}pp  {doc_id[:52]}{flag}"
        )
        if probs:
            bad.append(doc_id)
    slugs = [by_id[d].get("issuer_slug") for d in SELECT30_DOCS if d in by_id]
    dups = sorted({s for s in slugs if slugs.count(s) > 1})
    if dups:
        console.print(f"[red]duplicate issuers: {dups}[/red]")
        bad.extend(dups)
    console.print(f"\n{len(SELECT30_DOCS)} test docs; {len(bad)} bad. +5 pinned dev = 30 total.")


if __name__ == "__main__":
    app()
