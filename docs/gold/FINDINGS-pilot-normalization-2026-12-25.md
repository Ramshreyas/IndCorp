# FINDINGS — normalising all 5 O25 pilot fills (session 17)

Date: 2026-12-25. Scope: the three fills that arrived after session 16 (bajaj, belstar, bazaar)
plus the two from session 16 (waaree, le-travenues), now all in
`~/Downloads/fills-shivakumar-ca/`. This records the import-time normalisations decided before the
labels are committed, and the one-off corrections applied by
`scripts/25_normalize_pilot_fills.py`.

## 1. All five fills pass the gate

**OBSERVED.** After session 16's tooling fixes, `scripts/24_submit_gold.py --dry-run` accepts all
five. Reconstructed counts (evidenced leaves / reconciled gaps):

| doc | leaves | gaps | placeholders |
|---|---|---|---|
| bajaj | 27 | 41 | 10 |
| bazaar | 39 | 28 | 11 |
| belstar | 35 | 31 | 10 |
| le-travenues | 35 | 34 | 9 |
| waaree | 36 | 31 | 9 |

No hrs/doc note is in the Drive folder — still to request (see §4).

## 2. Page numbers: printed folio vs PDF page index, per-doc offset

**OBSERVED.** Matching every evidenced quote against the parsed page text *and* tables gives one
dominant per-doc offset `page_no = printed_folio + K` (the cover page is page 1 in both):

| doc | K |
|---|---|
| bajaj | +5 |
| bazaar | **0** (printed == page_no) |
| belstar | +4 |
| le-travenues | +5 (as session 16) |
| waaree | +4 (as session 16) |

**DERIVED.** bazaar's front matter is zero pages (its footer numbering starts on the cover), the
other four have 4–5 unnumbered front pages. The dossier's `p.N` is `page_no`; the annotator typed
footers. `25_normalize_pilot_fills.py` adds K to every row/placeholder page > 1 (page 1 is the
cover in both conventions, left untouched).

**OBSERVED (residual nits, not offset errors).** After normalisation the quote-audit miss list is
all text-form artefacts, not wrong pages: footnote markers glued to numbers (`40,000.0(1`),
`2,687^`), the `Ɵ` ligature in "InformaƟon", a curly apostrophe, one quote pasted twice
(waaree `net_worth years[3]`, already noted session 16), and table column headers split across
cells (`"As at March 31," / "2022"`). No page-offset error remains.

## 3. Decisions applied at import (in `scripts/23_gold_entry.py`, general for all future fills)

1. **`value_crore` auto-derived.** **OBSERVED** the units in the 5 fills are only `million` (79),
   `whole` (10), `unknown` (1). **DECISION:** derive `value_crore = source_value × factor` for INR
   + a known unit (whole 10⁻⁷, lakh 10⁻², million 10⁻¹, crore 1, billion 10²), rounded to 4 dp of
   a crore (the schema's `decimal_places=4`); `source_value` is never overwritten. Foreign currency
   or `unknown` stays `None` — no rate is invented. This supersedes the dossier HOWTO line that
   told annotators to leave non-crore units blank (it was the cause of 33/36 blanks); that HOWTO
   line should be fixed before the +25 dossiers are regenerated.
2. **Placeholder wins over gap.** **OBSERVED** the session-16 tally bug made Nikitha tick the gap
   box for `[●]` fields, producing gap+placeholder double entries on le-travenues (3 pointers:
   `total_issue_shares`, `price_band_low_rupees`, `price_band_high_rupees`) and waaree (4: also
   `fresh_issue_shares`). **DECISION:** `reconstruct_gold_label` parses placeholders first and drops
   any gap whose pointer is also a placeholder. A `[●]` is disclosed-but-redacted, not absent.

## 4. One-off corrections (in `scripts/25_normalize_pilot_fills.py`, kept out of the raw fills)

- **le-travenues typo** (agreed session 16): `financials[0].years[3].revenue_crore` 1,355.6 →
  1,355.66; recorded in the label notes.
- **le-travenues stray placeholder**: `offer.offer_for_sale_shares` is filled (66,677,674) *and*
  had a placeholder line; the placeholder (+2 wrapped continuation lines) is removed, value kept.
- **Shareholding zero categories, uniformly.** **OBSERVED** every summary table lists all three
  SEBI categories and prints the zero ones as `-` (or `0` in belstar). **DECISION (human-confirmed
  2026-12-25):** `shareholding[]` is the *non-zero distribution* — omit zero categories as both
  rows and gaps (locked as GUIDELINE §6). Applied: waaree `[2]` row+gap dropped; belstar `[2]` row
  dropped; the 10 gap-marks dropped (bajaj `[1]+[2]`, bazaar `[2]`, le-travenues `[1]+[2]`).
  "Not disclosed" is false for a category the table lists.

## 5. Open items before the +25

1. **hrs/doc — dropped** (2026-12-25): flat per-report pricing monetises the time, and a
   self-reported figure would be incentive-contaminated; the scale-up decision uses accuracy +
   cost + delivery instead (roadmap O25 amended).
2. **Dossier HOWTO money rule** — fix "leave value_crore blank for non-crore units" to match the
   new auto-derivation (or make the dossier JS derive it), and add the shareholding zero-category
   rule, before regenerating the +25 dossiers.
3. **Shareholding note sent** 2026-12-25 — `docs/gold/NOTE-2026-12-25-shareholding-rule.txt`.
4. **Teacher-vs-human measurement** — run after the labels land (see status).
