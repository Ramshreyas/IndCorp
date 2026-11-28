#!/usr/bin/env python3
"""P2 exit gate — select the 20 stratified documents for hand-checking (D28).

    python scripts/15_select_gate.py select
    python scripts/15_select_gate.py show

D28 locks the *count and strata*, not the specific documents:

* >= 2 financial-services issuers (NBFC / bank / insurer)
* >= 2 OFS-heavy (100% offer-for-sale, exercising C3's counts-vs-amounts reversal)
* >= 2 pre-2019 filings and >= 1 pre-2013 (older Schedule VI layouts)
* spread across manufacturing / services / infra / pharma
* the final ~4 documents must never have been read before parsing

Selection is deterministic (no LLM in the loop). Every pick carries the evidence that put
it in its stratum, so the list is auditable rather than asserted.

**The unseen clause is enforced, not promised.** `READ_BEFORE` lists every document this
project has opened *content* from in sessions 1-8; the 4 unseen picks are drawn only from
outside it. A document whose content shaped the schema cannot test the schema.

The 4 unseen are spread one-per-sector on purpose: the convergence test is "does a
document I have never seen, in a layout I already handled, force a schema change?" — if
all 4 came from one sector the test would only probe that sector.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

app = typer.Typer(add_completion=False, help=__doc__, no_args_is_help=True)
console = Console()

GATE_DIR = Path("data/gate")

# -- The unseen clause, enforced ---------------------------------------------
# Every document whose *content* has been read in sessions 1-8 (tables, sections,
# offer sentences). Filenames and near-dup scores alone do not count as reading.
READ_BEFORE: set[str] = {
    # P0 / session 1: the three-document read + W1-W11 walkthrough
    "jsw-cement-limited_2024-08-21_drhp_v1",
    "laxmi-india-finance-limited_2024-12-24_drhp_v1",
    "studds-accessories-limited_2018-08-29_drhp_v1",
    # session 8: header-fix spot checks across eras
    "akums-drugs-and-pharmaceuticals-limited_2024-02-13_drhp_v1",
    "20-microns-limited_2008-03-25_drhp_v1",
    "3i-infotech-limited_2005-02-11_drhp_v1",
    "godrej-agrovet-limited_2017-07-21_drhp_v1",
    "zenith-birla-india-limited_2006-05-12_drhp_v1",
    "calyx-chemicals-and-pharmaceuticals-limited_2012-10-01_drhp_v1",
    "indus-fila-limited_2006-12-08_drhp_v1",
    # session 8: table-fidelity false-positive audit
    "niraj-cement-structurals-limited_2007-04-05_drhp_v1",
    "tubeknit-fashions-limited_2006-05-24_drhp_v1",
    "allcargo-global-logistics-limited_2006-03-27_drhp_v1",
    # session 8: near-dup / offer-composition verification
    "narmada-biochem-limited_2018-09-28_drhp_v1",
    "jas-toll-company-limited_2006-06-21_drhp_v1",
    "syngene-international-limited_2015-04-23_drhp_v1",
    # session 8: offer-composition probe (easy-trip front matter was grepped)
    "easy-trip-planners-limited_2019-12-13_drhp_v1",
    "suraksha-diagnostic-limited_2024-07-31_drhp_v1",
}

# -- Sector classification (JUDGEMENT: issuer-name patterns + domain knowledge) -
SECTOR_RULES: list[tuple[str, str]] = [
    (
        "financial",
        r"financ|housing|bank|insur|nbfc|capital|credit|chit|investment|asset management|"
        r"stock brok|securities|micro ?finance|gold loan|finserv|asset reconstruction|"
        r"clearing corporation|depositor|brokers",
    ),
    (
        "pharma",
        r"pharma|drug|lab\b|labs\b|health|medic|biotech|life scien|hospital|diagnostic|"
        r"biolog|biochem|therap|nutra",
    ),
    (
        "infra",
        r"infra|project|construct|engineer|power|energy|road|port|rail|toll|transmission|"
        r"tele ?power|logistic|realty|renewable|properties|estates|\bland\b|"
        r"prime city|buildcon|builders|housing development",
    ),
    (
        "services",
        r"software|technolog|solution|system|service|consult|digital|info|media|entertain|"
        r"travel|tour|hotel|retail|\bedu\b|fintech|communication|telecom|planners|coffee|"
        r"beverage|restaurant|stores|exchange of india",
    ),
    (
        "manufacturing",
        r"chem|paper|textile|auto|industr|product|manufact|metal|food|sugar|machin|"
        r"equipment|transform|cable|fashion|apparel|footwear|packag|polymer|plastic|"
        r"rubber|paint|fertil|agro|seafood|brewer|distill|tobacco|accessories|steel|"
        r"refractories|alloys|extrusion|crop protection|agrochem|pesticide|seeds\b",
    ),
]

OFS_ONLY_EXPLICIT = [
    r"there is no fresh issue",
    r"no fresh issue of",
    r"offer for sale of existing shares",
    r"consists of an offer for sale",
]
# A *defined term* `(the "Fresh Issue")` is the high-precision signal that the offer HAS a
# fresh-issue component. Mentioning "fresh issue" in boilerplate is not enough — many
# 100%-OFS documents discuss fresh issues generically.
OFS_DEFINED_FRESH = re.compile(r'\(\s*(the\s+)?["\u201c]fresh issue["\u201d]\s*\)')
OFS_COVER = re.compile(r"(comprises|comprising|consists of|consisting of)[^.]{0,500}?offer for sale")

_WS = re.compile(r"\s+")


def sector_of(name: str, doc_id: str = "") -> str:
    n = name.lower()
    for key, sec in CURATED_SECTOR.items():
        if key in n or key in doc_id.lower():
            return sec
    for sec, pat in SECTOR_RULES:
        if re.search(pat, n):
            return sec
    return "unknown"


# Manual sector overrides (JUDGEMENT, from public domain knowledge of the issuer).
# The keyword rules cannot classify every name; rather than leave `unknown` (which weakens
# the sector spread) or broaden a regex until it over-matches, curate the exceptions.
CURATED_SECTOR: dict[str, str] = {
    "ircon-international": "infra",  # Indian Railway Construction (rail/EPC)
    "embassy-property-developments": "infra",  # real-estate developer
    "sahara-prime-city": "infra",  # real-estate developer
    "omaxe": "infra",  # real-estate developer
    "coffee-day-enterprises": "services",  # cafe chain / retail F&B
    "nuziveedu-seeds": "manufacturing",  # agri-seed production
    "waaree-energies": "manufacturing",  # solar module manufacturing
    "hathway": "services",  # cable-TV / broadband distributor ("cable" here is a pipe)
    "sanstar": "manufacturing",  # maize starch / agro-processing
    "lodha-developers": "infra",  # real-estate developer
}


# -- The pinned gate (frozen 2026-11-28) -------------------------------------
# `select` is exploratory and its greedy pick is sensitive to sector labels; a *gate*
# must not move between runs. This is the accepted 20, verified by `verify`.
# Slot -> doc_id. Order within a slot is the order it was selected.
PINNED: dict[str, tuple[str, ...]] = {
    "unseen": (
        "aster-dm-healthcare-limited_2017-08-14_drhp_v1",
        "sahara-prime-city-limited_2009-10-01_drhp_v1",
        "tata-capital-limited_2025-08-04_revised_drhp_v1",
        "nuziveedu-seeds-limited_2015-04-23_drhp_v1",
    ),
    "dev": (
        "brainbees-solutions-limited_2024-05-06_drhp_v1",
        "tolins-tyres-limited_2024-02-26_drhp_v1",
    ),
    "fin": (
        "hdfc-standard-life-insurance-company-limited_2017-08-21_drhp_v1",
        "hdb-financial-services-limited_2024-11-05_drhp_v1",
    ),
    "ofs": (
        "ircon-international-limited_2018-03-28_drhp_v1",
        "metropolis-healthcare-limited_2018-09-28_drhp_v1",
        "canara-hsbc-life-insurance-company-limited_2025-05-02_drhp_v1",
    ),
    "pre2013": (
        "bptp-limited_2009-12-30_drhp_v1",
        "hathway-cable-and-datacom-limited_2009-09-30_drhp_v1",
        "house-of-pearl-fashions-limited_2006-11-02_drhp_v1",
    ),
    "pre2019": (
        "coffee-day-enterprises-limited_2015-06-30_drhp_v1",
        "emaar-mgf-land-limited_2010-10-04_drhp_v1",
    ),
    "manufacturing": ("sael-industries-limited_2025-11-07_drhp_v1",),
    "services": ("tvs-supply-chain-solutions-limited_2023-05-03_drhp_v1",),
    "infra": ("gmr-energy-limited_2014-04-03_drhp_v1",),
    "pharma": ("pine-labs-limited_2025-07-07_drhp_v1",),
}


@dataclass
class Candidate:
    doc_id: str
    issuer: str
    issuer_slug: str
    filing_date: str
    pages: int
    sector: str
    ofs_only: bool = False
    ofs_quote: str = ""

    @property
    def issuer_key(self) -> str:
        """Issuer identity, robust to SEBI's title variants.

        The same issuer appears as `emaar-mgf-land-limited` and
        `draft-prospectus-emaar-mgf-land-limited`; `issuer_slug` cannot dedupe those, so
        normalise the name: drop document-type prefixes and legal suffixes.
        """
        s = re.sub(r"[^a-z0-9 ]+", " ", self.issuer.lower())
        words = [
            w
            for w in s.split()
            if w
            not in {
                "draft", "revised", "prospectus", "rhp", "drhp", "pdf", "ltd",
                "limited", "company", "pvt", "private", "the", "and", "of",
            }
        ]
        return " ".join(words) or self.issuer_slug

    @property
    def pre2013(self) -> bool:
        return self.filing_date < "2013-01-01"

    @property
    def pre2019(self) -> bool:
        return self.filing_date < "2019-01-01"

    @property
    def split(self) -> str:
        dt = date.fromisoformat(self.filing_date)
        if dt <= date(2023, 12, 31):
            return "train"
        if dt <= date(2024, 6, 30):
            return "dev"
        return "test"


def _probe_ofs(parsed_dir: Path, doc_id: str, head_bytes: int = 400_000) -> tuple[bool, str]:
    """Is this a 100%-offer-for-sale offer? Read only the front matter.

    Reads the head of `document.md` rather than parsing `document.json`: the offer
    composition is on the cover and in `SUMMARY OF THE OFFER`, both within the first
    ~50 pages, and parsing 1,947 whole-document JSONs to look at page 1 is wasteful.

    Three signals, in order of precision:
    1. a defined term `(the "Fresh Issue")` anywhere in the front matter -> mixed offer;
    2. an explicit statement (`no fresh issue`, `consists of an offer for sale`);
    3. a cover sentence that pairs "comprises/consisting of" with "offer for sale"
       without "fresh issue" in the same window.

    Signal 1 vetoes. Validated on 9 hand-checked documents (see FINDINGS-gate doc):
    HDFC Life, IRCON, Metropolis, Jas Toll, Syngene -> OFS-only; Studds, CMR Green,
    Crystal Crop, Flair Writing -> mixed.
    """
    f = parsed_dir / doc_id / "document.md"
    if not f.exists():
        return False, ""
    with f.open(encoding="utf-8", errors="ignore") as fh:
        head = fh.read(head_bytes)
    low = head.lower()

    defined = bool(OFS_DEFINED_FRESH.search(low))
    explicit = any(re.search(p, low) for p in OFS_ONLY_EXPLICIT)
    windows = [low[m.start() : m.start() + 800] for m in OFS_COVER.finditer(low)]
    cover_ok = bool(windows) and any("fresh issue" not in w for w in windows)

    if defined:
        return False, ""
    if not (explicit or cover_ok):
        return False, ""
    m = OFS_COVER.search(low)
    start = max(0, (m.start() if m else 0) - 140)
    quote = _WS.sub(" ", head[start : start + 460]).strip()
    return True, quote


def _load(parsed_dir: Path) -> list[Candidate]:
    from indcorp.ingest.manifest import Manifest

    m = Manifest.load("data/manifest.jsonl")
    out: list[Candidate] = []
    for r in m.corpus():
        if r.filing_date is None:
            continue
        out.append(
            Candidate(
                doc_id=r.doc_id,
                issuer=r.issuer_name or "",
                issuer_slug=r.issuer_slug or "",
                filing_date=r.filing_date.isoformat(),
                pages=r.page_count or 0,
                sector=sector_of(r.issuer_name or "", r.doc_id),
            )
        )
    out.sort(key=lambda c: c.doc_id)
    return out


# -- selection ---------------------------------------------------------------

# The 4 unseen picks: one per sector, so convergence is tested across layouts.
UNSEEN_SECTORS: tuple[str, ...] = ("pharma", "infra", "financial", "manufacturing")

# The 16 hand-checked picks as (slot-label, predicate, count).
PLAN: tuple[tuple[str, str, int], ...] = (
    ("dev — 2024 H1", "dev", 2),
    ("financial services", "fin", 2),
    ("OFS-heavy (100% OFS)", "ofs", 3),
    ("pre-2013 (older Schedule VI)", "pre2013", 3),
    ("pre-2019 residual", "pre2019", 2),
    ("manufacturing", "manufacturing", 1),
    ("services", "services", 1),
    ("infra", "infra", 1),
    ("pharma", "pharma", 1),
)


def _pred(kind: str):
    return {
        "dev": lambda c: c.split == "dev",
        "fin": lambda c: c.sector == "financial",
        "ofs": lambda c: c.ofs_only,
        "pre2013": lambda c: c.pre2013,
        "pre2019": lambda c: c.pre2019,
        "manufacturing": lambda c: c.sector == "manufacturing",
        "services": lambda c: c.sector == "services",
        "infra": lambda c: c.sector == "infra",
        "pharma": lambda c: c.sector == "pharma",
    }[kind]


def _row(c: Candidate, slot: str) -> dict:
    row = {
        "doc_id": c.doc_id,
        "issuer": c.issuer,
        "issuer_slug": c.issuer_slug,
        "issuer_key": c.issuer_key,
        "filing_date": c.filing_date,
        "pages": c.pages,
        "sector": c.sector,
        "split": c.split,
        "ofs_only": c.ofs_only,
        "ofs_quote": c.ofs_quote[:340],
        "slot": slot,
    }
    if slot == "unseen":
        # Provenance for the hidden-set discipline: what the automated pass touched.
        row["automated_exposure"] = "front-matter OFS regex (400 KB); no quote surfaced"
        row["content_read_by_model_or_human"] = False
    return row


@app.command()
def select(
    parsed_dir: Path = typer.Option(Path("data/parsed"), "--parsed-dir"),
    out: Path = typer.Option(GATE_DIR / "selection.json", "--out"),
) -> None:
    """Build the 20-document D28 gate selection with per-slot evidence."""
    cands = _load(parsed_dir)
    console.print(f"corpus candidates with a filing date: {len(cands)}")

    console.print("probing offer composition on front matter (this reads ~1.9k md heads)...")
    for c in cands:
        c.ofs_only, c.ofs_quote = _probe_ofs(parsed_dir, c.doc_id)
    n_ofs = sum(1 for c in cands if c.ofs_only)
    console.print(f"100%-OFS candidates detected: {n_ofs}")

    used: set[str] = set()
    used_issuers: set[str] = set()
    sector_counts: dict[str, int] = {}

    def pick(pred, n: int, *, unseen: bool, diversify: bool = False) -> list[Candidate]:
        """Greedy pick, one document per issuer.

        ``diversify`` fills slots round-robin across the least-represented sector instead
        of taking the largest documents. Needed for the stratum-agnostic blocks (dev,
        pre-2013, pre-2019): largest-first there collapsed into 8/20 infra, because
        real-estate and infrastructure DRHPs are simply the longest documents.
        """
        pool = [
            c
            for c in cands
            if c.doc_id not in used
            and c.issuer_key not in used_issuers
            and pred(c)
            and ((c.doc_id not in READ_BEFORE) if unseen else True)
        ]
        sel: list[Candidate] = []
        for _ in range(n):
            avail = [c for c in pool if c.doc_id not in used and c.issuer_key not in used_issuers]
            if not avail:
                break
            if diversify:
                avail.sort(key=lambda c: (sector_counts.get(c.sector, 0), -c.pages, c.doc_id))
            else:
                avail.sort(key=lambda c: (-c.pages, c.doc_id))
            c = avail[0]
            sel.append(c)
            used.add(c.doc_id)
            used_issuers.add(c.issuer_key)
            sector_counts[c.sector] = sector_counts.get(c.sector, 0) + 1
        return sel

    blocks: list[dict] = []

    # 1) the 4 unseen, one per sector, drawn only from docs never opened
    unseen_docs: list[Candidate] = []
    for sec in UNSEEN_SECTORS:
        got = pick(lambda c, s=sec: c.sector == s, 1, unseen=True)
        unseen_docs.extend(got)

    blocks.append(
        {
            "name": "UNSEEN — must not be read before the hand-check",
            "docs": [_row(c, "unseen") for c in unseen_docs],
            "exposure_disclosure": (
                "D28 requires these 4 never be read before parsing. Disclosed exposure: "
                "the deterministic OFS detector read the first 400 KB of each one's parsed "
                "markdown and reduced it to one boolean + a quote. No quote is surfaced "
                "unless ofs_only is true (all 4 are false, so ofs_quote is empty), and no "
                "content has been read or reasoned about by a human or a model. If the "
                "human judges even a regex pass to break the unseen clause, re-draw these "
                "4 from docs the probe flagged for nothing."
            ),
        }
    )

    # 2) the 16 hand-checked picks. The stratum-agnostic blocks diversify by sector;
    #    the sector blocks just take the largest document in their sector.
    DIVERSIFY = {"dev", "pre2013", "pre2019"}
    for label, kind, n in PLAN:
        sel = pick(_pred(kind), n, unseen=False, diversify=kind in DIVERSIFY)
        if len(sel) < n:
            console.print(f"[yellow]warning: {label} only filled {len(sel)}/{n}[/yellow]")
        blocks.append({"name": label, "docs": [_row(c, kind) for c in sel]})

    all_docs = [d for b in blocks for d in b["docs"]]
    checks = _constraints(all_docs, READ_BEFORE)
    payload = {
        "generated_by": "scripts/15_select_gate.py",
        "d28_strata": {
            "financial_services": ">=2",
            "ofs_heavy_100pct": ">=2",
            "pre_2019": ">=2",
            "pre_2013": ">=1",
            "sectors": "manufacturing/services/infra/pharma",
            "unseen": "~4, never read before parsing",
        },
        "n_docs": len(all_docs),
        "blocks": blocks,
        "constraints": checks,
        "read_before_count": len(READ_BEFORE),
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2))

    console.print(f"\nselected {len(all_docs)} documents -> {out}")
    for b in blocks:
        console.print(f"\n[bold]{b['name']}[/bold]  ({len(b['docs'])})")
        for d in b["docs"]:
            ofs = " OFS" if d["ofs_only"] else ""
            console.print(
                f"  {d['filing_date']}  {d['sector']:<13} {d['pages']:>4}pp {d['split']:<5}"
                f"{ofs}  {d['doc_id']}"
            )
    console.print("\n[bold]D28 constraint checks[/bold]")
    for k, v in checks.items():
        if isinstance(v, dict):
            mark = "OK  " if v["ok"] else "FAIL"
            colour = "green" if v["ok"] else "red"
            console.print(f"  [{colour}]{mark}[/] {k}: {v['value']}  (need {v['need']})")

    if not all(v["ok"] for v in checks.values() if isinstance(v, dict)):
        console.print("\n[red]one or more D28 constraints FAILED — selection is not usable[/red]")
        raise typer.Exit(code=1)


def _constraints(docs: list[dict], read_before: set[str]) -> dict:
    unseen = [d for d in docs if d["slot"] == "unseen"]

    def ok(value, need, met):
        return {"value": value, "need": need, "ok": bool(met)}

    return {
        "total_docs": ok(len(docs), 20, len(docs) == 20),
        "unseen_docs": ok(len(unseen), 4, len(unseen) == 4),
        "unseen_never_read": ok(
            sum(1 for d in unseen if d["doc_id"] in read_before),
            0,
            all(d["doc_id"] not in read_before for d in unseen),
        ),
        "unseen_distinct_sectors": ok(
            len({d["sector"] for d in unseen}), 4, len({d["sector"] for d in unseen}) >= 4
        ),
        "financial_services": ok(
            sum(1 for d in docs if d["sector"] == "financial"), ">=2",
            sum(1 for d in docs if d["sector"] == "financial") >= 2,
        ),
        "ofs_heavy": ok(
            sum(1 for d in docs if d["ofs_only"]), ">=2",
            sum(1 for d in docs if d["ofs_only"]) >= 2,
        ),
        "pre_2019": ok(
            sum(1 for d in docs if d["filing_date"] < "2019-01-01"), ">=2",
            sum(1 for d in docs if d["filing_date"] < "2019-01-01") >= 2,
        ),
        "pre_2013": ok(
            sum(1 for d in docs if d["filing_date"] < "2013-01-01"), ">=1",
            sum(1 for d in docs if d["filing_date"] < "2013-01-01") >= 1,
        ),
        "distinct_sectors": ok(
            sorted({d["sector"] for d in docs} - {"unknown"}), ">=4",
            len({d["sector"] for d in docs} - {"unknown"}) >= 4,
        ),
        "split_coverage": ok(
            sorted({d["split"] for d in docs}), "train+dev+test",
            {"train", "dev", "test"} <= {d["split"] for d in docs},
        ),
        "duplicate_doc_ids": ok(len(docs) - len({d["doc_id"] for d in docs}), 0,
                               len(docs) == len({d["doc_id"] for d in docs})),
        "one_doc_per_issuer": ok(
            len(docs) - len({d["issuer_key"] for d in docs}), 0,
            len(docs) == len({d["issuer_key"] for d in docs}),
        ),
    }


@app.command()
def verify(
    parsed_dir: Path = typer.Option(Path("data/parsed"), "--parsed-dir"),
) -> None:
    """Verify the PINNED 20 against D28. This is the gate; `select` is exploratory."""
    cands = {c.doc_id: c for c in _load(parsed_dir)}
    missing = [d for ids in PINNED.values() for d in ids if d not in cands]
    if missing:
        console.print(f"[red]not in corpus:[/red] {missing}")
        raise typer.Exit(code=1)

    docs: list[dict] = []
    for slot, ids in PINNED.items():
        for d in ids:
            c = cands[d]
            # OFS is a claim about the document, so it must be re-probed, not trusted.
            c.ofs_only, c.ofs_quote = _probe_ofs(parsed_dir, d)
            docs.append(_row(c, "unseen" if slot == "unseen" else slot))

    checks = _constraints(docs, READ_BEFORE)
    console.print(f"pinned gate: {len(docs)} docs")
    for k, v in checks.items():
        colour = "green" if v["ok"] else "red"
        console.print(f"  [{colour}]{'OK  ' if v['ok'] else 'FAIL'}[/] {k}: {v['value']} (need {v['need']})")

    if not all(v["ok"] for v in checks.values()):
        raise typer.Exit(code=1)
    console.print("\n[green]pinned gate satisfies D28[/green]")


@app.command()
def show(out: Path = typer.Option(GATE_DIR / "selection.json", "--out")) -> None:
    """Print a saved selection."""
    if not out.exists():
        console.print(f"[red]no selection at {out}[/red] — run `select` first")
        raise typer.Exit(code=2)
    console.print_json(out.read_text())


if __name__ == "__main__":
    app()
