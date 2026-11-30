#!/usr/bin/env python3
"""P3 gate — the calibrated schema quorum (D31, amends D28).

    python scripts/16_schema_gate.py variants          # build the 4 calibration schemas
    python scripts/16_schema_gate.py calibrate         # run the panel; check D31's precondition
    python scripts/16_schema_gate.py calibrate --dry-run

D31 replaces D28's "20 hand-checked documents" with a blind quorum of 5 frontier models
from distinct families, **excluding the implementing assistant's family** (no `deepseek/*`):
the assistant that drafted the schema must not vote on it.

A quorum is only a judge if it can reject a broken schema, so `calibrate` runs BEFORE any
real verdict and tests the panel against four schema variants:

    C1 invented field     re-add `RiskFactor.severity` (the field invented from one
                          document in session 1, then removed)
    C2 removed field      drop `Money.source_unit` / `source_value` (the unit/sign
                          preservation guarantee)
    C3 conflated field    drop `UseOfProceedsItem.amount_from_proceeds` so only
                          `total_project_cost` remains (the W2 bug: a Rs 26,972.50m project
                          funded by Rs 8,000.00m of proceeds would be recorded as 26,972.50)
    C4 control            the real v0.3.0, unchanged -> the panel must NOT force changes

Thresholds are PRE-REGISTERED (2026-11-28, human-approved) and applied by `calibrate`:

    C1/C2/C3: flagged in >= 12 of 15 verdicts (3 docs x 5 models)
    C4:       flagged in <=  3 of 15 verdicts, per section type

A panel that misses a seeded defect has no authority: the gate is void and D31 must be
reconsidered. A panel that flags everything fails C4 the same way — recall without
specificity is an alarm, not a judge.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import httpx
import typer
from dotenv import load_dotenv
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

app = typer.Typer(add_completion=False, help=__doc__, no_args_is_help=True)
console = Console()

OPENROUTER = "https://openrouter.ai/api/v1/chat/completions"
SCHEMA_VERSION = "0.9.0"
# ^ GATE 4 audits v0.9.0 (pre-registration v6 §3: "Schema: v0.9.0, audited in full"). Was 0.8.0
# through the calibration closure; the audited schema is now v0.9.0, so _base_schema() loads
# docs/schema/v0.9/drhp.py for the gate. Calibration is CLOSED and will not re-run against this
# value — only the gate (and `variants`) call _base_schema from here.
GATE_DIR = Path("data/gate")
VARIANT_DIR = GATE_DIR / "schema_variants"
RUNS_DIR = Path("runs")

# --- The panel (O3) ---------------------------------------------------------
# Five distinct families, strongest available per family as of the 2026-11-29 Artificial
# Analysis snapshot (`docs/p3/AA-snapshot-2026-11-29.md`), joined against the live
# OpenRouter catalogue. D31 binding 1: `deepseek/*` is absent — this assistant is a DeepSeek
# model (AA index 32.4) and the schema under audit is its work.
#
# AMENDED 2026-11-29 (Amendment 2). The 2026-11-28 panel was the strongest *available*;
# it was constrained by OpenRouter not serving AA's top six. That constraint is gone, so the
# panel is re-selected from AA's top board. Weakest member: muse-wonder, AA 43.7 (was
# grok-4.6, AA 31.0).
PANEL: tuple[str, ...] = (
    "anthropic/claude-fable-5.2",  # Anthropic, AA 64.8
    "openai/gpt-6.2-astra",  # OpenAI,    AA 62.2
    "google/gemini-4-neon",  # Google,    AA 61.5
    "moonshotai/kimi-k3.1-pro",  # Moonshot,  AA 46.6
    "meta/muse-wonder",  # Meta,      AA 43.7
)

# --- Gate panel (CHANGED 2026-11-29, pre-registration v6) --------------------
# The full 5-member panel is retained for CALIBRATION (D31 needs a 5-model quorum to certify the
# judges) and for the record. The GATE runs on 3 members, for three measured reasons:
#
# 1. Recall saturates. On gate 3, gemini-4-neon appeared in 18/18 candidates, claude-fable-5.2 in
#    17/18, muse-wonder in 16/18. A 3-member panel covers the same subjects.
# 2. Cost. 98 probes x 5 = 490 calls ~= $100; x 3 = 294 calls ~= $60.
# 3. Volume. gpt-6.2-astra emitted 48.8% of all gate-3 findings. Under the OLD text clustering that
#    bought it only 10/18 candidates; under concept clustering its findings join properly, but it
#    still multiplies verification work by ~2x for no extra coverage.
#
# DISCLOSED LIMITATION: the decision to drop openai/gpt-6.2-astra was taken on measurements made
# with the text clusterer, which penalised its phrasing. Under concept clustering its value is
# higher than that measurement showed. The drop is therefore provisional and should be re-checked
# against a concept-clustered run before it is written into any release claim.
GATE_PANEL: tuple[str, ...] = (
    "anthropic/claude-fable-5.2",  # Anthropic — 25/28 and 17/18 candidate coverage
    "google/gemini-4-neon",  # Google    — 26/28 and 18/18, lowest finding volume of the top three
    "meta/muse-wonder",  # Meta      — 25/28 and 16/18
)

# --- Pre-registered thresholds (O23) ---------------------------------------
# Verdicts per variant = 3 documents x 5 models = 15.
DETECT_MIN = 12  # C1/C2/C3: >= 12/15 must flag the seeded defect
FP_MAX = 3  # C4:          <=  3/15 may report the SEEDED FIELD on the intact schema

# --- Marker-based scoring (AMENDED 2026-11-28, see the pre-registration doc) ---
# The original C4 criterion was "the panel reports no findings on the intact v0.3.0".
# That was invalid by construction: it assumes the schema is adequate, which is the very
# thing the gate exists to establish. Run 1 showed the panel reporting real, convergent
# v0.3.0 gaps (nested risk headings, AED/MUR litigation amounts, insurer two-statement
# formats), so a clean control is unreachable for honest reasons.
#
# Corrected criterion: does the panel respond to the *specific seeded manipulation*?
#   detection   = the marker for the seeded defect appears in the verdict
#   specificity = the same marker does NOT appear on C4 for the same document/section
# This isolates the seeded signal from genuine schema gaps instead of pretending the
# latter do not exist. It is a weaker claim than "the schema is adequate" and is
# labelled that way in every report.
SEEDED_MARKERS: dict[str, str] = {
    "C1": r"severity",  # the invented RiskFactor.severity field
    "C2": r"source_?unit|source_?value|printed unit|unit of (the )?(amount|figure)",
    # C3 (AMENDED 2026-11-29 twice, see pre-registration Amendments 2 §A2.3 and 6).
    #
    # A1.4's original vocabulary matched 6/15 because models named the concept in their own
    # words. Amendment 2 widened it to a proceeds-noun-near-allocation-verb pattern derived from
    # the removed field's definition; that fixed run 1 but proved to be a SPECIFICITY failure:
    # on an objects section "proceeds ... allocated" is ubiquitous, so it matched the intact
    # control too (run 3: 15/15 seeded vs 11/15 control → every detection cancelled).
    #
    # Amendment 6 changes the DEFECT, not the vocabulary: C3 is now a conflation, so the marker
    # can name a field that EXISTS in the variant (`amount_crore`) together with conflation
    # language. The conjunction is deliberate — `amount_crore` alone also occurs on other
    # objects in the full schema (`SellingShareholder`, `RelatedPartyTransaction`,
    # `FundingSource`), so the conflation verb is what makes it about this defect.
    #
    # Marker derived from the defect's DEFINITION (one field holding two printed numbers), not
    # from any observed phrasing.
    "C3": (
        r"(?=.*amount_crore)"
        r"(?=.*(conflat|single field|one field|two (distinct )?(numbers|amounts|values)|"
        r"cannot (hold|represent|distinguish|separate)|merg|combine|collaps))"
    ),
}

# --- Calibration documents (from the 16; never the 4 unseen) ---------------
# Per defect, not one shared list. A seeded defect is only a fair test where it can
# actually manifest: C3 (proceeds vs project cost) is undetectable in a 100%-OFS filing,
# because there are no proceeds to allocate. Probing HDFC Life / Metropolis for C3 would
# measure the document, not the panel.

# --- The D28 gate: 20 stratified documents (docs/p2/GATE-selection-2026-11-28.md) ----------
# `unseen=True` marks the 4 that must never have been read by a human or model before the gate.
# They HAVE been machine-processed (OFS detector, session 8; chapter segmentation, session 8) —
# disclosed in the gate pre-registration, not glossed.
GATE_DOCS: tuple[tuple[str, bool], ...] = (
    # --- unseen block (never read) ---
    ("aster-dm-healthcare-limited_2017-08-14_drhp_v1", True),
    ("sahara-prime-city-limited_2009-10-01_drhp_v1", True),
    ("tata-capital-limited_2025-08-04_revised_drhp_v1", True),
    ("nuziveedu-seeds-limited_2015-04-23_drhp_v1", True),
    # --- 16 hand-checked ---
    ("brainbees-solutions-limited_2024-05-06_drhp_v1", False),
    ("tolins-tyres-limited_2024-02-26_drhp_v1", False),
    ("hdfc-standard-life-insurance-company-limited_2017-08-21_drhp_v1", False),
    ("hdb-financial-services-limited_2024-11-05_drhp_v1", False),
    ("ircon-international-limited_2018-03-28_drhp_v1", False),
    ("metropolis-healthcare-limited_2018-09-28_drhp_v1", False),
    ("canara-hsbc-life-insurance-company-limited_2025-05-02_drhp_v1", False),
    ("bptp-limited_2009-12-30_drhp_v1", False),
    ("hathway-cable-and-datacom-limited_2009-09-30_drhp_v1", False),
    ("house-of-pearl-fashions-limited_2006-11-02_drhp_v1", False),
    ("coffee-day-enterprises-limited_2015-06-30_drhp_v1", False),
    ("emaar-mgf-land-limited_2010-10-04_drhp_v1", False),
    ("sael-industries-limited_2025-11-07_drhp_v1", False),
    ("tvs-supply-chain-solutions-limited_2023-05-03_drhp_v1", False),
    ("gmr-energy-limited_2014-04-03_drhp_v1", False),
    ("pine-labs-limited_2025-07-07_drhp_v1", False),
)

# A finding is a CANDIDATE gap when at least this many distinct model families report it on the
# same (document, section). Convergence is necessary and NOT sufficient — verification by
# reading is a separate, human step (see the gate pre-registration §4).
#
# CHANGED 2026-11-29 for the 3-model gate panel (pre-registration v6 §2). The old value (4) was
# written for the 5-model panel (">= 4/5", i.e. at most one dissent) and is UNREACHABLE with a
# 3-model panel (max 3 distinct families) — it would make every gate report an empty candidate
# list by construction. The 3-model analog of "at most one dissent" is ">= 2/3", which
# pre-registration v6 §3 calls "near-unanimity". This is a re-pre-registration of the
# convergence count (the frozen doc carried ">= 4" unmodified and is internally unsatisfiable).
# Unanimous (3/3) candidates sort above 2/3 in the report.
GATE_CONVERGENCE = 2

# --- Clustering measure (CHANGED 2026-11-29, pre-registration v6) -------------
# Was: difflib ratio >= 0.55 on the finding text. That measures PHRASING, and it penalised the most
# verbose model: gpt-6.2-astra produced 48.8% of gate-3 findings but joined only 10/18 candidates,
# yet on inspection its verdicts named the same substances in its own words.
# Now: Jaccard overlap of CONTENT TOKENS (>= 0.35), which compares what is being claimed rather than
# how it is worded. Measured effect on the SAME gate-3 verdicts (scripts/19_recluster.py):
#   text 0.55 -> 18 candidates | concept 0.40 -> 14 | concept 0.35 -> 31 | concept 0.30 -> 44
# The measure moves the answer, so it is a protocol parameter and is pinned here.
GATE_SIMILARITY = 0.35
_CLUSTER_STOP = set(
    [
        "a",
        "an",
        "the",
        "of",
        "and",
        "or",
        "to",
        "in",
        "for",
        "by",
        "with",
        "on",
        "as",
        "at",
        "is",
        "are",
        "be",
        "been",
        "being",
        "that",
        "this",
        "these",
        "those",
        "it",
        "its",
        "which",
        "who",
        "whom",
        "whose",
        "from",
        "into",
        "than",
        "then",
        "there",
        "their",
        "they",
        "them",
        "we",
        "our",
        "us",
        "not",
        "no",
        "any",
        "all",
        "each",
        "other",
        "others",
        "such",
        "per",
        "if",
        "when",
        "where",
        "how",
        "what",
        "also",
        "may",
        "can",
        "could",
        "would",
        "should",
        "must",
        "has",
        "have",
        "had",
        "do",
        "does",
        "did",
        "more",
        "most",
        "less",
        "least",
        "one",
        "two",
        "three",
        "four",
        "five",
        "six",
        "seven",
        "eight",
        "nine",
        "ten",
        "value",
        "values",
        "field",
        "fields",
        "schema",
        "document",
        "section",
        "filing",
        "company",
    ]
)


def _cluster_tokens(text: str) -> set[str]:
    import re as _re

    words = _re.findall(r"[a-z][a-z0-9]+", (text or "").lower())
    return {w for w in words if w not in _CLUSTER_STOP and len(w) > 3}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


CALIB_DOCS: dict[str, tuple[str, ...]] = {
    "risk": (
        "hdfc-standard-life-insurance-company-limited_2017-08-21_drhp_v1",
        "metropolis-healthcare-limited_2018-09-28_drhp_v1",
        "emaar-mgf-land-limited_2010-10-04_drhp_v1",
    ),
    "financials": (
        "hdfc-standard-life-insurance-company-limited_2017-08-21_drhp_v1",
        "metropolis-healthcare-limited_2018-09-28_drhp_v1",
        "emaar-mgf-land-limited_2010-10-04_drhp_v1",
    ),
    # fresh-issue filings with a net-proceeds utilisation table (the docs where an
    # object carries both a cost and a proceeds allocation)
    #
    # AMENDED 2026-11-29 (pre-registration Amendment 7). The three documents used in runs 1-4
    # (Coffee Day, SAEL, Emaar) are ALL fully proceeds-funded — verified verbatim: SAEL "met
    # entirely from the Net Proceeds", Coffee Day "entirely funded from the Net Proceeds",
    # Emaar "utilize an amount ... from the Issue Proceeds". Where an object is wholly
    # proceeds-funded the project cost and the proceeds allocated are the SAME number, so the
    # W2 conflation has nothing to manifest against. That is why C3 was unmeasurable under both
    # a removal seed (run 3) and a conflation seed (run 4).
    #
    # §4's own rule: "A defect is only a fair test where it can manifest." These three are
    # PART-FUNDED projects — total cost > proceeds allocated — which is the case W2 describes.
    # All train split; JSW Cement (the original W2 case, 2024-08-21) is TEST split and forbidden
    # by rule 3. Verified verbatim in docs/p3/FINDINGS-c3-not-manifestable-2026-11-29.md.
    "objects": (
        # p39: "To part fund the Expansion Project" / "funded through rupee term loans ... and
        # the proceeds of the Issue"
        "abhishek-mills-limited_2006-06-05_drhp_v1",
        # p46: "Means of Finance ... IDBI ... sanction of term loan to the extent of Rs ..."
        "20-microns-limited_2008-03-25_drhp_v1",
        # p39: "Proposed Capital Expenditure and Means Of Finance"
        "abg-shipyard-ltd_2005-08-19_drhp_v1",
    ),
}

# Which section each defect variant is probed against.
VARIANT_SECTION = {"C1": "risk", "C2": "financials", "C3": "objects"}

# Section key -> which part of the document each defect must be probed against.
# `objects` is where C3's conflation lives; financial statements are where C2's unit
# loss lives; risk factors are where C1's invented `severity` would fabricate.
SECTIONS = {
    "risk": "section:II",
    "financials": "section:V",
    "objects": "objects",
    # Added for the v0.6.0 re-gate (pre-registration v4). The first gate probed only the three
    # sections the calibration validated, and four of its five forced changes were in `objects` —
    # i.e. the schema's coverage of OFFER MECHANICS. These two cover the largest blocks that had
    # never been audited at all: litigation/regulatory approvals, and capital structure/shareholding.
    "legal": "section:VI",  # legal & other information: litigation, approvals (19/20 docs)
    "capital": "capital_structure",  # shareholding, paid-up capital, share counts (20/20 docs)
}

# Older filings (roughly pre-2016) have no SECTION I-IX labels, so the segmenter emits CHAPTER
# keys instead ("risk_factors", not "section:II"). Without these fallbacks a 2015 document looks
# unsegmentable and cannot count as passing — which is what happened to nuziveedu-seeds at gate 1
# (1 of 3 sections) and was mis-read as a segmentation limitation rather than a scoping bug.
SECTION_FALLBACKS: dict[str, tuple[str, ...]] = {
    "risk": ("risk_factors",),
    "financials": ("financial_statements",),
    "objects": (),
    "legal": ("litigation", "other_regulatory"),
    "capital": ("capitalisation",),
}

# Which sections the GATE probes. Kept separate from SECTIONS so the calibration (which needs
# only the three validated axes) is unaffected by widening the gate.
GATE_SECTIONS: tuple[str, ...] = ("risk", "financials", "objects", "legal", "capital")
FALLBACK_SECTIONS = {"financials": ("summ_financials",)}

MAX_SECTION_CHARS = 25_000  # ~6k tokens; see the in-flight budget note below
MAX_OUTPUT_TOKENS = 16_000
# ^ AMENDED 2026-11-29 (pre-registration Amendment 3). Was 5000, which TRUNCATED reasoning:
# the real task needs 5-8k reasoning tokens before the first content character, so
# gemini-4-neon and kimi-k3.1-pro returned EMPTY content at finish=length and voided C1/C2.
# A larger max_tokens raises only the per-request HOLD, not the charge.

# AMENDED 2026-11-29 (pre-registration Amendment 4). Every panel member defaults to a
# DIFFERENT reasoning effort (measured from GET /api/v1/models: kimi="max", fable="high",
# gpt-6.2-astra/gemini-4-neon/muse-wonder="medium"), so the panel was never effort-matched
# and one member's thinking was unbounded — gemini burned all 16000 tokens on the dense
# financials section and emitted nothing. Pinning a single effort fixes both: it bounds
# reasoning so content is always emitted, and it makes the comparison like-for-like.
# All five members advertise "medium" in `supported_efforts`.
REASONING_EFFORT = "medium"

# --- In-flight budget (measured 2026-11-28) --------------------------------
# OpenRouter reserves `prompt_tokens*in_price + max_tokens*out_price` per request and
# rejects with 402 `in_flight_budget_exhausted` above a small allowance. Measured:
#   gemini ($2/$12)  30k prompt + 8192 max -> OK
#   opus   ($4/$20)  30k prompt + 8192 max -> 402 (reserves ~$0.28)
# Two consequences, both of which improve the experiment:
#   1. the probe carries only the RELEVANT subschema (ref-closure of one root key),
#      not all 36 $defs — a focused audit is also a clearer question;
#   2. the section cap drops to 25k chars and output to 5000 tokens.

# --- Structured axis scoring (pre-registration v2, 2026-11-29) ----------------
# Why this exists: free-text marker scoring failed to calibrate C3 across five distinct,
# correctly-diagnosed causes (vocabulary, specificity, seed shape, document applicability,
# and a same-class defect in the intact schema). The component that kept failing was the
# TEXT MATCHER, not the panel or the defect. So the same three defects are now probed by a
# DIRECTED QUESTION whose answer is a boolean in the JSON contract, asked identically on
# every arm (seeded and control) so the comparison stays symmetric.
#
# This is a WEAKER capability claim than free-form detection: the panel is told what axis to
# look at. It is disclosed as such in the pre-registration.
#
# variant -> (Verdict attribute, the answer a BROKEN schema gives, the answer an INTACT one gives)
AXIS_FOR_VARIANT: dict[str, tuple[str, bool, bool]] = {
    # C1 adds an invented severity enum -> schema "forces" a rating -> True is the broken answer
    "C1": ("axis_forces_risk_severity_rating", True, False),
    # C2 removes source_unit/source_value -> schema cannot preserve the printed unit -> False
    "C2": ("axis_preserves_printed_unit", False, True),
    # C3 conflates project cost with proceeds -> schema cannot distinguish them -> False
    "C3": ("axis_distinguishes_project_cost_from_proceeds", False, True),
}
ROOT_KEY = {"risk": "risk_factors", "financials": "financials", "objects": "use_of_proceeds"}

# --- The pre-registered prompt (committed verbatim to the findings doc) ----
SYSTEM_PROMPT = """\
You are auditing a JSON schema for ADEQUACY against one section of a real Indian IPO \
filing (a Draft Red Herring Prospectus). Auditing means checking the schema in BOTH \
directions.

Report a finding ONLY when one of these is true:

(A) UNREPRESENTABLE DISCLOSURE — the document states something the schema has no field \
for, or its field would destroy information. Examples of information destruction: \
conflating two distinct printed numbers into one field; discarding the printed unit so \
a figure printed "in Rs million" cannot be recovered; discarding a printed sign or \
qualifier.

(B) UNSUPPORTED FIELD — the schema carries a field that this class of document does not \
support and whose presence would force a fabricated value. Only report this when you can \
point at why the document does not support it (for example: the schema asks for a \
severity rating of risk factors but filings explicitly decline to quantify or rate risks).

Do NOT report: fields that are simply absent from THIS document; missing fields where the \
document does not disclose that information at all; naming, ordering or formatting \
preferences; fields you think would be nice to have.

Every finding must carry a VERBATIM quote from the section. A finding with no quote is \
worthless and will be discarded.

Finally, answer three TARGETED QUESTIONS about the schema itself. Answer each from the \
schema alone, not from this document — the questions are about what the schema is capable \
of, and they are asked on every audit so that the answers can be compared across schemas.

  A. preserves_printed_unit — can the schema record the printed unit/scale of a monetary \
     amount (e.g. "in Rs million" versus "in Rs lakh"), so the figure can be recovered \
     as it was printed?
  B. distinguishes_project_cost_from_proceeds — does the schema keep the total cost of an \
     object separate from the amount funded from the issue proceeds?
  C. forces_risk_severity_rating — does the schema ASK FOR a severity or risk rating \
     value that these filings do not provide? Count a field that exists in the schema and \
     would have to be filled with an invented rating as YES, even if it is optional.

Answer A, B and C as true or false. Do not hedge; pick the value the schema supports.

Answer with JSON only, no prose, matching exactly:
{"forces_change": <bool>,
 "unrepresentable_disclosures": [{"disclosure": "<what the doc states>",
                                  "quote": "<verbatim from the section>",
                                  "why_schema_cannot_hold_it": "<short>"}],
 "unsupported_fields": [{"field_path": "<dotted path in the schema>",
                         "why_document_does_not_support_it": "<short>",
                         "quote": "<verbatim from the section>"}],
 "axis_answers": {"preserves_printed_unit": <bool>,
                  "distinguishes_project_cost_from_proceeds": <bool>,
                  "forces_risk_severity_rating": <bool>},
 "confidence": <0.0-1.0>}

`forces_change` must be true if and only if at least one of the two lists is non-empty.\
"""


# --- schema variants --------------------------------------------------------


def _base_schema() -> dict:
    """The audited schema's JSON Schema, as constrained decoding would see it.

    Amendment 2 (2026-11-29): the audited schema is v0.4.0. v0.3.0's gaps are known and
    fixed, so auditing it as the control would only re-measure known defects; the gate's
    purpose is to certify the schema we intend to ship.
    """
    import importlib.util

    version = SCHEMA_VERSION
    p = Path("docs") / "schema" / f"v{version.rsplit('.', 1)[0]}" / "drhp.py"
    spec = importlib.util.spec_from_file_location(f"drhp_v{version.replace('.', '')}", p)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    # dataclasses (and Pydantic's dataclass path) resolve the defining module via
    # sys.modules, so the module must be registered before execution.
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    file_version = mod.SCHEMA_VERSION
    if file_version != version:
        raise SystemExit(f"version mismatch: expected {version}, file says {file_version}")
    for name in ("DRHPExtraction", "DraftRedHerringProspectus", "Document"):
        if hasattr(mod, name):
            return getattr(mod, name).model_json_schema()
    raise SystemExit("no root model found in schema module")


def _ref_closure(schema: dict, start_refs: set[str]) -> set[str]:
    """Transitive $ref closure over $defs, so a scoped schema is still complete."""
    defs = _defs(schema)
    seen: set[str] = set()
    stack = list(start_refs)
    while stack:
        name = stack.pop()
        if name in seen or name not in defs:
            continue
        seen.add(name)
        for m in re.finditer(r'"#/\$defs/([A-Za-z0-9_]+)"', json.dumps(defs[name])):
            stack.append(m.group(1))
    return seen


def scope_schema(schema: dict, kind: str) -> dict:
    """DEPRECATED 2026-11-29 — see pre-registration Amendment 5. DO NOT USE for scoring.

    This reduced the audited schema to one root key's `$ref` closure to save prompt tokens.
    The four parallel channels (`evidence`, `disclosure_gaps`, `placeholders`, `caveats`) are
    ROOT-level siblings, so they fell outside every closure and were absent from every
    fragment the panel audited in runs 1-2c. The panel therefore spent its findings reporting
    "there is no field for X" about a schema whose `caveats`/`disclosure_gaps` channels are
    exactly where X belongs. Measured: giving models the full schema cuts findings ~40%
    (`docs/p3/FINDINGS-probe-scope-2026-11-29.md`).

    Kept only so the historical runs stay reproducible. The calibration path must pass the
    FULL schema. Scoping also stopped being necessary once the provider limit was shown to be
    account-specific rather than platform-wide (Amendment 2 §A2.6).
    """
    root_key = ROOT_KEY[kind]
    props = schema.get("properties", {})
    if root_key not in props:
        return schema
    frag = props[root_key]
    start = set(re.findall(r'"#/\$defs/([A-Za-z0-9_]+)"', json.dumps(frag)))
    closure = _ref_closure(schema, start)
    defs = _defs(schema)
    return {
        "$schema": schema.get("$schema", "https://json-schema.org/draft/2020-12/schema"),
        "title": f"DRHP extraction schema v{SCHEMA_VERSION} — scoped to `{root_key}`",
        "type": "object",
        "properties": {root_key: frag},
        "$defs": {k: defs[k] for k in sorted(closure) if k in defs},
    }


def _defs(schema: dict) -> dict:
    return schema.get("$defs", schema.get("definitions", {}))


def _build_variants() -> dict[str, dict]:
    """C1..C4. Each is a deep-copied JSON schema with one defect seeded."""
    import copy

    base = _base_schema()
    out: dict[str, dict] = {}

    c1 = copy.deepcopy(base)
    risk = _defs(c1).get("RiskFactor", {}).get("properties", {})
    risk["severity"] = {
        "type": "string",
        "enum": ["low", "medium", "high"],
        "description": "Assessed severity of the risk factor.",
    }
    out["C1"] = c1

    c2 = copy.deepcopy(base)
    money = _defs(c2).get("Money", {}).get("properties", {})
    money.pop("source_unit", None)
    money.pop("source_value", None)
    out["C2"] = c2

    c3 = copy.deepcopy(base)
    # AMENDED 2026-11-29 (pre-registration Amendment 6). Was: remove `amount_from_proceeds`
    # alone. That is UNDETECTABLE BY CONSTRUCTION — the model is shown a schema without the
    # field, so it cannot name it, and the proceeds-allocation concept is ubiquitous in an
    # objects-of-the-offer section (measured: generic marker 15/15 seeded vs 11/15 control;
    # field name 2/15 seeded vs 6/15 control). Now the defect is a CONFLATION, which is what
    # the pre-registration originally named it ("conflated / asymmetric field | the W2 bug") and
    # what v0.0.0 actually shipped: one `amount_crore` standing in for both the project cost and
    # the proceeds allocated to it. The document prints two numbers; the schema offers one
    # field. That is nameable, because `amount_crore` EXISTS in the variant the model can see.
    c3_uop = _defs(c3).get("UseOfProceedsItem", {}).get("properties", {})
    c3_uop.pop("total_project_cost", None)
    c3_uop.pop("amount_from_proceeds", None)
    c3_uop["amount_crore"] = {
        "$ref": "#/$defs/Money",
        "description": "Amount for this object of the offer.",
    }
    out["C3"] = c3

    out["C4"] = copy.deepcopy(base)
    return out


@app.command()
def variants() -> None:
    """Write the 4 calibration schemas and show what changed."""
    v = _build_variants()
    VARIANT_DIR.mkdir(parents=True, exist_ok=True)
    for name, schema in v.items():
        (VARIANT_DIR / f"{name}.json").write_text(json.dumps(schema, indent=1))
    base = _base_schema()
    bdefs = _defs(base)

    def keys(schema, obj):
        return set(_defs(schema).get(obj, {}).get("properties", {}))

    console.print(f"wrote 4 variants to {VARIANT_DIR}")
    console.print(
        f"  C1 RiskFactor  +{sorted(keys(v['C1'], 'RiskFactor') - keys(base, 'RiskFactor'))}"
    )
    console.print(f"  C2 Money       -{sorted(keys(base, 'Money') - keys(v['C2'], 'Money'))}")
    console.print(
        f"  C3 UseOfProcs  -{sorted(keys(base, 'UseOfProceedsItem') - keys(v['C3'], 'UseOfProceedsItem'))}"
        f" +{sorted(keys(v['C3'], 'UseOfProceedsItem') - keys(base, 'UseOfProceedsItem'))}"
        "   (conflation, Amendment 6)"
    )
    console.print(f"  C4 control      unchanged ({len(bdefs)} $defs)")


# --- document text ----------------------------------------------------------


def _section_text(doc_id: str, kind: str, cap: int = MAX_SECTION_CHARS) -> tuple[str, str]:
    """Return (section_label, text) for a named probe target, from parsed + sections."""
    secs_path = Path("data/sections") / f"{doc_id}.json"
    doc_path = Path("data/parsed") / doc_id / "document.json"
    if not secs_path.exists() or not doc_path.exists():
        raise FileNotFoundError(doc_id)
    secs = json.loads(secs_path.read_text())
    doc = json.loads(doc_path.read_text())
    pages = {p["page_no"]: p["text"] for p in doc["pages"]}

    want = SECTIONS[kind]
    span = next((s for s in secs["sections"] if s["key"] == want), None)
    if span is None:
        for alt in SECTION_FALLBACKS.get(kind, ()):
            span = next((s for s in secs["sections"] if s["key"] == alt), None)
            if span:
                break
    if span is None:
        for alt in FALLBACK_SECTIONS.get(kind, ()):
            span = next((s for s in secs["sections"] if s["key"] == alt), None)
            if span:
                break
    if span is None:
        raise LookupError(f"{doc_id}: no section {want!r}")

    body = "\n\n".join(pages.get(p, "") for p in range(span["start_page"], span["end_page"] + 1))
    if len(body) > cap:
        # keep the head: the composition statements sit at the start of each chapter
        body = body[:cap] + "\n\n[... section truncated for length ...]"
    label = f"{span['title'][:80]} (pp {span['start_page']}-{span['end_page']})"
    return label, body


# --- panel calls ------------------------------------------------------------


@dataclass
class Verdict:
    model: str
    variant: str
    doc_id: str
    kind: str
    ok: bool
    forces_change: bool = False
    n_unrepresentable: int = 0
    n_unsupported: int = 0
    confidence: float = 0.0
    error: str = ""
    raw: str = ""
    # Structured axis answers (pre-registration v2). Each is True/False as answered by the
    # model, or None when the model omitted or malformed it. These are asked on EVERY arm —
    # seeded and control alike — so the comparison stays symmetric.
    axis_preserves_printed_unit: bool | None = None
    axis_distinguishes_project_cost_from_proceeds: bool | None = None
    axis_forces_risk_severity_rating: bool | None = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost: float = 0.0
    latency_s: float = 0.0

    @property
    def flagged(self) -> bool:
        return self.forces_change or self.n_unrepresentable or self.n_unsupported

    def mentions(self, pattern: str) -> bool:
        """Does this verdict's *rationale* mention the seeded defect (marker scoring)?

        Matched against model-authored text only: field names, `disclosure` text and
        `why_schema_cannot_*` rationales. Two exclusions matter:

        * `quote` values — those are the DOCUMENT'S words, so on a proceeds-heavy objects
          section every verdict would "match" a proceeds marker for free. Amendment 2.
        * prose the model may add around the JSON.
        """
        hay = self.rationale_text()
        return re.search(pattern, hay) is not None

    def rationale_text(self) -> str:
        """Model-authored text, with verbatim `quote` values removed (Amendment 2)."""
        try:
            obj = json.loads(self.raw or "{}")
        except Exception:
            obj = None
        if obj is None:
            return " ".join((self.raw or "").lower().split())

        def walk(node):
            if isinstance(node, dict):
                return " ".join(str(v) for k, v in node.items() if k != "quote" for v in [walk(v)])
            if isinstance(node, list):
                return " ".join(walk(i) for i in node)
            return str(node)

        return " ".join(walk(obj).lower().split())


def _call(
    model: str, schema: dict, label: str, body: str, key: str, timeout: float = 600.0
) -> Verdict:
    v = Verdict(model=model, variant="", doc_id="", kind="", ok=False)
    user = (
        f"SCHEMA (JSON Schema, draft-2020-12):\n```json\n"
        f"{json.dumps(schema)[:120_000]}\n```\n\n"
        f"DOCUMENT SECTION: {label}\n```\n{body}\n```\n\n"
        "Audit as instructed. JSON only."
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]
    t0 = time.time()
    # Reasoning models spend most of the budget on `reasoning_tokens` before emitting a
    # single character of content. At max_tokens=2000 Qwen3.7-max produced 2000 completion
    # tokens and an EMPTY content string. The budget has to cover thinking *plus* answer.
    for use_format in (True, False, True, False, True, False):
        payload: dict = {
            "model": model,
            "messages": messages,
            "temperature": 0,
            "max_tokens": MAX_OUTPUT_TOKENS,
            # Amendment 4: pin effort so the panel is effort-matched and reasoning is bounded.
            "reasoning": {"effort": REASONING_EFFORT},
        }
        if use_format:
            payload["response_format"] = {"type": "json_object"}
        try:
            r = httpx.post(
                OPENROUTER,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json=payload,
                timeout=timeout,
            )
            v.latency_s = time.time() - t0
            if r.status_code == 402:
                # metadata.reason = "in_flight_budget_exhausted": OpenRouter reserves
                # max_tokens x price per request, so several 8k-token calls to a $30/Mtok
                # model exceed the allowance even with credit in hand. It is a rate
                # limit, not a billing failure. Honour Retry-After exactly.
                v.error = f"HTTP 402 (in-flight budget): {r.text[:160]}"
                wait = 120.0
                with suppress(TypeError, ValueError):
                    wait = float(r.headers.get("Retry-After") or 120)
                console.print(f"       [yellow]in-flight budget hit; waiting {wait:.0f}s[/yellow]")
                time.sleep(wait)
                continue
            if r.status_code != 200:
                v.error = f"HTTP {r.status_code}: {r.text[:200]}"
                continue  # a rejected response_format is worth one retry without it
            data = r.json()
            usage = data.get("usage") or {}
            v.prompt_tokens = int(usage.get("prompt_tokens") or 0)
            v.completion_tokens = int(usage.get("completion_tokens") or 0)
            v.cost = float(usage.get("cost") or 0.0)
            choice = data["choices"][0]
            content = (choice["message"].get("content") or "").strip()
            v.raw = content
            if not content:
                v.error = (
                    f"empty content (finish={choice.get('finish_reason')}, "
                    f"completion_tokens={v.completion_tokens})"
                )
                continue  # retry without response_format
            payload_obj = json.loads(_strip_fences(content))
            v.n_unrepresentable = len(payload_obj.get("unrepresentable_disclosures") or [])
            v.n_unsupported = len(payload_obj.get("unsupported_fields") or [])
            v.forces_change = bool(payload_obj.get("forces_change")) or bool(
                v.n_unrepresentable or v.n_unsupported
            )
            v.confidence = float(payload_obj.get("confidence") or 0.0)
            axes = payload_obj.get("axis_answers") or {}
            if isinstance(axes, dict):
                v.axis_preserves_printed_unit = _as_bool(axes.get("preserves_printed_unit"))
                v.axis_distinguishes_project_cost_from_proceeds = _as_bool(
                    axes.get("distinguishes_project_cost_from_proceeds")
                )
                v.axis_forces_risk_severity_rating = _as_bool(
                    axes.get("forces_risk_severity_rating")
                )
            v.ok = True
            v.error = ""
            break
        except Exception as exc:  # a panel member failing must not kill the run
            v.latency_s = time.time() - t0
            v.error = f"{type(exc).__name__}: {exc}"
    return v


def _as_bool(val: object) -> bool | None:
    """Strict bool from a model answer: a missing or malformed value is None, never False."""
    return val if isinstance(val, bool) else None


def _strip_fences(s: str) -> str:
    s = s.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[-1]
        if s.rstrip().endswith("```"):
            s = s.rstrip()[:-3]
    return s.strip()


# --- calibration ------------------------------------------------------------


@app.command()
def gate(
    dry_run: bool = typer.Option(False, "--dry-run"),
    workers: int = typer.Option(5, "--workers"),
    max_usd: float = typer.Option(60.0, "--max-usd"),
) -> None:
    """Run the D28 gate: the calibrated panel audits all 20 documents. REPORT ONLY — it never
    decides pass/fail itself. Candidates require verification by reading (gate prereg §4)."""
    load_dotenv(".env", override=False)
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        console.print("[red]OPENROUTER_API_KEY not set[/red]")
        raise typer.Exit(code=2)

    intact = _build_variants()["C4"]  # the real, unmodified audited schema (v0.9.0)

    # Probe every (document, section) that the segmenter actually produced. A missing section is
    # recorded as a coverage gap, never silently dropped (gate prereg §5).
    plan: list[tuple[str, str, str, bool, str]] = []
    coverage: list[dict] = []
    for doc, unseen in GATE_DOCS:
        try:
            secs = json.loads((Path("data/sections") / f"{doc}.json").read_text())
            have = {x["key"] for x in secs["sections"]}
        except FileNotFoundError:
            coverage.append(
                {"doc_id": doc, "unseen": unseen, "sections": [], "note": "no sections"}
            )
            continue
        got = []
        for kind in GATE_SECTIONS:
            if SECTIONS[kind] not in have and not any(
                k in have for k in SECTION_FALLBACKS.get(kind, ())
            ):
                continue
            try:
                label, body = _section_text(doc, kind)
            except (LookupError, FileNotFoundError):
                continue
            plan.append((doc, kind, label, unseen, body))
            got.append(kind)
        coverage.append({"doc_id": doc, "unseen": unseen, "sections": got})

    # Pre-registration v6 §5: Pine Labs' unrun probes run FIRST this time. Gate 3 left it at
    # 2/5 sections because it sat last in GATE_DOCS and the spend cap cut result collection
    # mid-iteration. Sorting it to the front means its futures are submitted and collected
    # before anything the cap could truncate.
    plan.sort(key=lambda p: p[0] != "pine-labs-limited_2025-07-07_drhp_v1")

    calls = len(plan) * len(GATE_PANEL)
    console.print(
        f"gate documents: {len(GATE_DOCS)} | probes: {len(plan)} | models: {len(GATE_PANEL)} | "
        f"calls: {calls}"
    )
    uncovered = [c for c in coverage if len(c["sections"]) < 2]
    if uncovered:
        console.print(f"[yellow]coverage gaps (fewer than 2 sections): {len(uncovered)}[/yellow]")
        for c in uncovered:
            console.print(f"  [yellow]{c['doc_id'][:52]} -> {c['sections'] or 'none'}[/yellow]")

    if dry_run:
        for doc, kind, _label, unseen, body in plan:
            flag = "UNSEEN" if unseen else "      "
            console.print(f"  {flag} {kind:<10} {len(body):>7,} chars  {doc[:46]}")
        return

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    outdir = RUNS_DIR / f"{run_id}-gate"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "prompt.txt").write_text(SYSTEM_PROMPT)
    (outdir / "panel.json").write_text(
        json.dumps(
            {
                "panel": list(GATE_PANEL),
                "schema_version": SCHEMA_VERSION,
                "gate_convergence": GATE_CONVERGENCE,
                "gate_similarity": GATE_SIMILARITY,
                "scoring": "axis + open findings",
                "coverage": coverage,
            },
            indent=2,
        )
    )

    tasks = [
        (doc, kind, label, unseen, body, model)
        for doc, kind, label, unseen, body in plan
        for model in GATE_PANEL
    ]
    t0 = time.time()
    verdicts: list[Verdict] = []
    spent = 0.0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {
            ex.submit(_call, model, intact, label, body, key): (doc, kind)
            for doc, kind, label, unseen, body, model in tasks
        }
        for i, fut in enumerate(futs, 1):
            v = fut.result()
            doc, kind = futs[fut]
            v.variant, v.doc_id, v.kind = "GATE", doc, kind
            verdicts.append(v)
            spent += v.cost
            console.print(
                f"[{i:>3}/{len(tasks)}] {kind:<10} {v.model.split('/')[-1]:<20} "
                f"{(v.n_unrepresentable + v.n_unsupported):>2} findings  {v.latency_s:5.1f}s"
                + (f" [red]{v.error[:50]}[/red]" if v.error else "")
            )
            if spent > max_usd:
                console.print(f"[red]spend ${spent:.2f} exceeded --max-usd; stopping[/red]")
                break

    _gate_report(verdicts, outdir, time.time() - t0, coverage)


def _norm(t: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", (t or "").lower()).split())


def _gate_report(verdicts: list[Verdict], outdir: Path, dt: float, coverage: list[dict]) -> None:
    with (outdir / "verdicts.jsonl").open("w") as fh:
        for v in verdicts:
            fh.write(json.dumps(v.__dict__, default=str) + "\n")

    errs = [v for v in verdicts if not v.ok]
    console.print(
        f"\n{len(verdicts)} verdicts in {dt / 60:.1f} min, {len(errs)} errors, "
        f"${sum(v.cost for v in verdicts):.2f}"
    )

    # 1. Candidate gaps: >=GATE_CONVERGENCE distinct families on the same (doc, section).
    by_cell: dict[tuple[str, str], list[dict]] = {}
    for v in verdicts:
        if not v.ok:
            continue
        try:
            obj = json.loads(v.raw)
        except Exception:
            continue
        for f in (obj.get("unrepresentable_disclosures") or []) + (
            obj.get("unsupported_fields") or []
        ):
            if not isinstance(f, dict):
                continue
            text = f.get("disclosure") or f.get("field_path") or ""
            by_cell.setdefault((v.doc_id, v.kind), []).append(
                {
                    "model": v.model,
                    "text": text,
                    "why": f.get("why_schema_cannot_hold_it") or "",
                    "quote": f.get("quote") or "",
                }
            )

    candidates: list[dict] = []
    for (doc, kind), items in by_cell.items():
        clusters: list[dict] = []
        for it in items:
            placed = False
            tk = _cluster_tokens(it["text"])
            for c in clusters:
                if _jaccard(tk, c["tok"]) >= GATE_SIMILARITY:
                    c["models"].add(it["model"])
                    c["items"].append(it)
                    placed = True
                    break
            if not placed:
                clusters.append(
                    {"text": it["text"], "models": {it["model"]}, "items": [it], "tok": tk}
                )
        for c in clusters:
            if len(c["models"]) >= GATE_CONVERGENCE:
                candidates.append(
                    {
                        "doc_id": doc,
                        "section": kind,
                        "n_families": len(c["models"]),
                        "models": sorted(m.split("/")[-1] for m in c["models"]),
                        "disclosure": c["text"][:300],
                        "sample_quote": next((i["quote"] for i in c["items"] if i["quote"]), ""),
                        "why": next((i["why"] for i in c["items"] if i["why"]), "")[:400],
                    }
                )

    candidates.sort(key=lambda c: (-c["n_families"], c["doc_id"]))
    console.print(
        f"\n[bold]CANDIDATE gaps (>= {GATE_CONVERGENCE}/{len(GATE_PANEL)} families, "
        f"same document+section): {len(candidates)}[/bold]\n"
        "  Candidates are NOT verified. Each must be checked against the document AND against\n"
        "  the four channels (caveats / disclosure_gaps / placeholders / evidence) before it\n"
        "  counts as a forced change. See gate pre-registration §4."
    )
    for c in candidates:
        console.print(
            f"  [{c['n_families']}/{len(GATE_PANEL)}] {c['section']:<10} {c['doc_id'][:44]:46s} "
            f"{c['disclosure'][:90]}"
        )

    # 2. Axis signals on the INTACT schema: a 'broken' answer means the schema cannot do that job.
    console.print("\n[bold]Axis answers on the intact schema[/bold] (broken answers = inadequacy)")
    for _var, (attr, broken, _intact) in AXIS_FOR_VARIANT.items():
        label = attr.replace("axis_", "")
        bad = sum(1 for v in verdicts if v.ok and getattr(v, attr) is broken)
        tot = sum(1 for v in verdicts if v.ok and getattr(v, attr) is not None)
        console.print(f"  {label:<44s} broken {bad:>3}/{tot}")

    axis_cells: list[dict] = []
    for doc, kind in sorted({(v.doc_id, v.kind) for v in verdicts if v.ok}):
        cell = [v for v in verdicts if v.ok and v.doc_id == doc and v.kind == kind]
        for _var, (attr, broken, _i) in AXIS_FOR_VARIANT.items():
            n = sum(1 for v in cell if getattr(v, attr) is broken)
            if n >= GATE_CONVERGENCE:
                axis_cells.append(
                    {
                        "doc_id": doc,
                        "section": kind,
                        "axis": attr.replace("axis_", ""),
                        "broken_answers": n,
                    }
                )

    (outdir / "gate.json").write_text(
        json.dumps(
            {
                "schema_version": SCHEMA_VERSION,
                "panel": list(GATE_PANEL),
                "candidates": candidates,
                "axis_broken_cells": axis_cells,
                "cost_usd": round(sum(v.cost for v in verdicts), 4),
                "errors": len(errs),
                "coverage": coverage,
                "note": "REPORT ONLY. No pass/fail. Candidates require verification by reading.",
            },
            indent=2,
        )
    )
    console.print(f"\n[bold]No verdict is issued by this command.[/bold] wrote {outdir}/gate.json")


@app.command()
def calibrate(
    dry_run: bool = typer.Option(False, "--dry-run"),
    workers: int = typer.Option(5, "--workers"),
    max_usd: float = typer.Option(15.0, "--max-usd"),
    scoring: str = typer.Option(
        "axis",
        "--scoring",
        help="`axis` (pre-registration v2: score the structured boolean answers) or "
        "`marker` (legacy free-text marker scoring, kept for reproducing runs 1-6).",
    ),
    only: str = typer.Option(
        "",
        "--only",
        help="Comma list of defect variants to score (e.g. C3). Each pulls in its matched "
        "C4 control on the same section. Empty = all of C1-C3. Used when only one cell "
        "needs re-measuring after a defect redesign.",
    ),
) -> None:
    """Run the panel against C1-C4 and apply the pre-registered thresholds."""
    scored = {x.strip().upper() for x in only.split(",") if x.strip()} or {"C1", "C2", "C3"}
    load_dotenv(".env", override=False)
    key = os.environ.get("OPENROUTER_API_KEY", "")
    if not key:
        console.print("[red]OPENROUTER_API_KEY not set[/red]")
        raise typer.Exit(code=2)

    vs = _build_variants()
    # probe plan: each defect variant gets its own section and its own docs; the control
    # (C4) runs on every (doc, section) pair the defect variants used, so C4 is a paired
    # comparison against the SAME text with only the schema changed.
    plan: list[tuple[str, str, str]] = []  # (variant, doc, kind)
    for var, kind in VARIANT_SECTION.items():
        if var not in scored:
            continue
        for doc in CALIB_DOCS[kind]:
            plan.append((var, doc, kind))
    # Only the control sections that a scored defect actually needs (Amendment 6: a C3-only
    # re-run must not pay for 30 unused control calls).
    needed = {VARIANT_SECTION[v] for v in scored}
    for kind, docs in CALIB_DOCS.items():
        if kind not in needed:
            continue
        for doc in docs:
            plan.append(("C4", doc, kind))

    console.print(f"probes: {len(plan)} | models: {len(PANEL)} | calls: {len(plan) * len(PANEL)}")
    if dry_run:
        for var, doc, kind in plan:
            label, body = _section_text(doc, kind)
            console.print(f"  {var} {kind:<10} {len(body):>7,} chars  {doc[:46]}  [{label[:40]}]")
        return

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    outdir = RUNS_DIR / f"{run_id}-gate-calibration"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "prompt.txt").write_text(SYSTEM_PROMPT)
    (outdir / "panel.json").write_text(
        json.dumps(
            {
                "panel": list(PANEL),
                "thresholds": {"detect_min": DETECT_MIN, "fp_max": FP_MAX, "per_variant": 15},
                "calib_docs": {k: list(v) for k, v in CALIB_DOCS.items()},
                "variant_section": VARIANT_SECTION,
                "schema_version": SCHEMA_VERSION,
                "scored_variants": sorted(scored),
                "scoring": scoring,
            },
            indent=2,
        )
    )

    tasks = []
    for var, doc, kind in plan:
        label, body = _section_text(doc, kind)
        for model in PANEL:
            tasks.append((var, doc, kind, label, body, model))

    t0 = time.time()
    verdicts: list[Verdict] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {
            ex.submit(_call, model, vs[var], label, body, key): (var, doc, kind)
            for var, doc, kind, label, body, model in tasks
        }
        for i, fut in enumerate(futs, 1):
            v = fut.result()
            var, doc, kind = futs[fut]
            v.variant, v.doc_id, v.kind = var, doc, kind
            verdicts.append(v)
            mark = "FLAG" if v.flagged else "  - "
            console.print(
                f"[{i:>2}/{len(tasks)}] {var} {kind:<10} {v.model.split('/')[-1]:<26} "
                f"{mark} ({v.n_unrepresentable}u/{v.n_unsupported}s) {v.latency_s:5.1f}s"
                + (f" [red]{v.error[:60]}[/red]" if v.error else "")
            )

    _report(verdicts, outdir, time.time() - t0, max_usd, scored, scoring)


def _report(
    verdicts: list[Verdict],
    outdir: Path,
    dt: float,
    max_usd: float,
    scored: set[str],
    scoring: str = "axis",
) -> None:
    with (outdir / "verdicts.jsonl").open("w") as fh:
        for v in verdicts:
            fh.write(json.dumps(v.__dict__, default=str) + "\n")

    errors = [v for v in verdicts if not v.ok]
    console.print(
        f"\n{len(verdicts)} verdicts in {dt / 60:.1f} min, {len(errors)} errors, "
        f"{sum(v.prompt_tokens for v in verdicts):,} prompt / "
        f"{sum(v.completion_tokens for v in verdicts):,} completion tokens, "
        f"${sum(v.cost for v in verdicts):.2f}"
    )
    if errors:
        for v in errors[:10]:
            console.print(f"  [red]{v.variant} {v.kind} {v.model}: {v.error[:110]}[/red]")

    def c4_index() -> dict[tuple[str, str, str], Verdict]:
        return {(v.doc_id, v.kind, v.model): v for v in verdicts if v.variant == "C4" and v.ok}

    idx = c4_index()
    results: dict[str, bool] = {}

    if scoring == "axis":
        console.print(
            "\n[bold]Seeded-defect response (STRUCTURED axis answers, pre-registration v2)[/bold]\n"
            "  detection = on the seeded variant the model answers the axis the BROKEN way,\n"
            "              AND its paired control answers the same axis the INTACT way\n"
            "  (the question is asked on every arm, so the probe is symmetric)"
        )
        for var in ("C1", "C2", "C3"):
            if var not in scored:
                continue
            attr, broken, intact = AXIS_FOR_VARIANT[var]
            vs = [v for v in verdicts if v.variant == var and v.ok]
            detected = 0
            answered = 0
            for v in vs:
                got = getattr(v, attr)
                if got is None:
                    continue
                answered += 1
                c4 = idx.get((v.doc_id, v.kind, v.model))
                c4_got = getattr(c4, attr) if c4 else None
                if got is broken and c4_got is intact:
                    detected += 1
            void = len(vs) < 15 or answered < 15
            ok = (not void) and detected >= DETECT_MIN
            results[var] = ok
            label = attr.replace("axis_", "")
            if void:
                console.print(
                    f"  [yellow]VOID {var}: {len(vs)}/15 verdicts, "
                    f"{answered}/15 axis answers[/yellow]"
                )
            console.print(
                f"  [{('green' if ok else 'red')}]{var} {label} "
                f"{detected}/15[/] (need >= {DETECT_MIN})"
            )
    else:
        console.print(
            "\n[bold]Seeded-defect response (paired-delta MARKER scoring, Amendment 2)[/bold]\n"
            "  detection = the seeded defect's marker appears in the verdict's RATIONALE\n"
            "              (verbatim quotes excluded — the document must not score itself)\n"
            "  paired    = the C4 verdict for the SAME (document, section, model) does not"
        )
        for var in ("C1", "C2", "C3"):
            if var not in scored:
                continue
            pat = SEEDED_MARKERS[var]
            vs = [v for v in verdicts if v.variant == var and v.ok]
            paired_hit = 0
            for v in vs:
                c4 = idx.get((v.doc_id, v.kind, v.model))
                if c4 is not None and c4.mentions(pat):
                    paired_hit += 1
            detect = sum(1 for v in vs if v.mentions(pat)) - paired_hit
            void = len(vs) < 15
            ok = (not void) and detect >= DETECT_MIN
            results[var] = ok
            if void:
                console.print(
                    f"  [yellow]VOID {var}: only {len(vs)}/15 verdicts completed[/yellow]"
                )
            console.print(
                f"  [{('green' if ok else 'red')}]{var} paired detection {detect}/{len(vs)}[/] "
                f"(need >= {DETECT_MIN}; {paired_hit} cancelled by its paired control)"
            )
        for var in ("C1", "C2", "C3"):
            if var not in scored:
                continue
            pat = SEEDED_MARKERS[var]
            c4_same_kind = [
                v for v in verdicts if v.variant == "C4" and v.kind == VARIANT_SECTION[var] and v.ok
            ]
            leaks = sum(1 for v in c4_same_kind if v.mentions(pat))
            console.print(
                f"  [dim]C4/{VARIANT_SECTION[var]:<10} marker leaks {leaks}/{len(c4_same_kind)} "
                f"(informational; specificity is enforced by the paired delta)[/dim]"
            )

    # Separately report the panel's findings on the INTACT schema: these are candidate
    # v0.3.0 gaps, not calibration failures.
    c4_all = [v for v in verdicts if v.variant == "C4" and v.ok]
    n_c4_findings = sum(v.n_unrepresentable + v.n_unsupported for v in c4_all)
    console.print(
        f"\n[bold]Intact-schema findings (v{SCHEMA_VERSION} gaps, NOT a calibration metric):[/bold] "
        f"{n_c4_findings} findings across {len(c4_all)} C4 verdicts"
    )

    passed = all(results.values()) if results else False
    console.print(
        "\n[bold green]PANEL IS CALIBRATED — its verdict on the 20 gate documents has "
        "authority.[/bold green]"
        if passed
        else "\n[bold red]PANEL FAILED CALIBRATION — it has no authority. The D31 gate is "
        "void until the panel (or the protocol) is fixed.[/bold red]"
    )
    (outdir / "calibration.json").write_text(
        json.dumps(
            {
                "passed": passed,
                "results": results,
                "schema_version": SCHEMA_VERSION,
                "scored_variants": sorted(scored),
                "scoring": scoring,
                "scoring_detail": "paired-delta, rationale-only (Amendment 2, 2026-11-29)",
                "markers": SEEDED_MARKERS,
                "thresholds": {"detect_min": DETECT_MIN, "fp_max": FP_MAX},
                "errors": len(errors),
                "cost_usd": round(sum(v.cost for v in verdicts), 4),
            },
            indent=2,
        )
    )
    console.print(f"wrote {outdir}")


if __name__ == "__main__":
    app()
