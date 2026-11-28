# P2 exit gate — the 20 stratified documents (D28)

**Date:** 2026-11-28 · **Code:** `scripts/15_select_gate.py` (`verify` is the gate;
`select` is exploratory) · **Machine-readable:** `data/gate/selection.json` (gitignored) —
the list below is the committed record.

D28 locks the *count and strata*, not the documents. This note records the chosen 20, the
evidence that put each in its stratum, and the two things this selection deliberately does
**not** prove.

## 1. The 20

`OFS` = a 100% offer-for-sale offer (no fresh-issue component), verified by the detector in
§3. `split` is D15's temporal bucket.

### Unseen block — must not be read before the hand-check

| filing | split | sector | pages | doc_id |
|---|---|---|---|---|
| 2017-08-14 | train | pharma | 739 | `aster-dm-healthcare-limited_2017-08-14_drhp_v1` |
| 2009-10-01 | train | infra | 934 | `sahara-prime-city-limited_2009-10-01_drhp_v1` |
| 2025-08-04 | test | financial | 795 | `tata-capital-limited_2025-08-04_revised_drhp_v1` |
| 2015-04-23 | train | manufacturing | 878 | `nuziveedu-seeds-limited_2015-04-23_drhp_v1` |

### The 16 hand-checked documents

| slot | filing | split | sector | pages | OFS | doc_id |
|---|---|---|---|---|---|---|
| dev 2024 H1 | 2024-05-06 | dev | services | 649 | | `brainbees-solutions-limited_2024-05-06_drhp_v1` |
| dev 2024 H1 | 2024-02-26 | dev | unknown | 525 | | `tolins-tyres-limited_2024-02-26_drhp_v1` |
| financial | 2017-08-21 | train | financial | 775 | ✓ | `hdfc-standard-life-insurance-company-limited_2017-08-21_drhp_v1` |
| financial | 2024-11-05 | test | financial | 713 | | `hdb-financial-services-limited_2024-11-05_drhp_v1` |
| OFS-heavy | 2018-03-28 | train | infra | 817 | ✓ | `ircon-international-limited_2018-03-28_drhp_v1` |
| OFS-heavy | 2018-09-28 | train | pharma | 682 | ✓ | `metropolis-healthcare-limited_2018-09-28_drhp_v1` |
| OFS-heavy | 2025-05-02 | test | financial | 659 | ✓ | `canara-hsbc-life-insurance-company-limited_2025-05-02_drhp_v1` |
| pre-2013 | 2009-12-30 | train | unknown | 624 | | `bptp-limited_2009-12-30_drhp_v1` |
| pre-2013 | 2009-09-30 | train | services | 540 | | `hathway-cable-and-datacom-limited_2009-09-30_drhp_v1` |
| pre-2013 | 2006-11-02 | train | manufacturing | 519 | | `house-of-pearl-fashions-limited_2006-11-02_drhp_v1` |
| pre-2019 | 2015-06-30 | train | services | 920 | | `coffee-day-enterprises-limited_2015-06-30_drhp_v1` |
| pre-2019 | 2010-10-04 | train | infra | 884 | | `emaar-mgf-land-limited_2010-10-04_drhp_v1` |
| manufacturing | 2025-11-07 | test | manufacturing | 766 | | `sael-industries-limited_2025-11-07_drhp_v1` |
| services | 2023-05-03 | train | services | 861 | | `tvs-supply-chain-solutions-limited_2023-05-03_drhp_v1` |
| infra | 2014-04-03 | train | infra | 825 | | `gmr-energy-limited_2014-04-03_drhp_v1` |
| pharma | 2025-07-07 | test | pharma | 648 | | `pine-labs-limited_2025-07-07_drhp_v1` |

## 2. D28 constraint check (`python scripts/15_select_gate.py verify`)

| constraint | required | actual |
|---|---|---|
| total documents | 20 | **20** |
| unseen | ~4 | **4** |
| unseen never read before | 0 previously read | **0** |
| unseen span 4 sectors | 4 | **4** |
| financial services | ≥2 | **4** |
| OFS-heavy (100% OFS) | ≥2 | **4** |
| pre-2019 | ≥2 | **12** |
| pre-2013 | ≥1 | **5** |
| sectors covered | manufacturing/services/infra/pharma | **5** (+financial) |
| train / dev / test | all three | **13 / 2 / 5** |
| one document per issuer | yes | **20 unique issuers** |
| page range | — | 519–934 pp (median 738) |
| date range | — | 2006-11-02 → 2025-11-07 |

## 3. The OFS detector, and a claim it corrected

D28 requires ≥2 OFS-heavy documents. "OFS-heavy" was previously asserted from memory;
`docs/status.md` and the P0 notes describe **Studds Accessories as "100% OFS"**. Its own
cover page says otherwise:

> "…COMPRISING A FRESH ISSUE OF UP TO [●] EQUITY SHARES BY OUR COMPANY AGGREGATING UP TO
> ₹ 980.00 MILLION (THE "FRESH ISSUE") AND AN OFFER FOR SALE OF UP TO 3,939,000 EQUITY
> SHARES…" — `studds-accessories-limited_2018-08-29/document.md`

**Studds is a mixed offer, not 100% OFS.** The standing claim is wrong and is corrected in
`docs/status.md`. That is exactly why the stratum is now *detected*, not recalled.

The detector uses three signals on the first 400 KB of parsed markdown:

1. **Veto:** a defined term `(the "Fresh Issue")` → the offer has a fresh-issue component.
2. **Positive:** an explicit statement (`there is no fresh issue`, `consists of an offer for
   sale`, `offer for sale of existing shares`).
3. **Positive:** a cover sentence pairing `comprises|consisting of` with `offer for sale`
   whose window contains no `fresh issue`.

Validated on 9 hand-checked documents:

| document | expected | verdict |
|---|---|---|
| HDFC Standard Life 2017 | OFS-only | OFS-only ✓ |
| IRCON International 2018 | OFS-only | OFS-only ✓ |
| Metropolis Healthcare 2018 | OFS-only | OFS-only ✓ |
| Jas Toll 2006 | OFS-only | OFS-only ✓ |
| Syngene International 2015 | OFS-only | OFS-only ✓ |
| Studds Accessories 2018 | mixed | mixed ✓ |
| CMR Green Technologies 2021 | mixed | mixed ✓ |
| Crystal Crop Protection 2025 | mixed | mixed ✓ |
| Flair Writing Industries 2018 | mixed | mixed ✓ |

**Two earlier versions of this detector were wrong**, and both errors were caught by reading
the evidence rather than trusting the flag:

* v1 matched `consisting of an offer for sale` as a substring, so it flagged Crystal Crop
  and Flair Writing — both of which say `CONSISTING OF A FRESH ISSUE OF … AND AN OFFER FOR
  SALE`. The match never looked far enough right to see the fresh issue.
* v2 checked only the *first* cover-sentence match, so it still flagged CMR Green, whose
  document contains a table row (`Offer for Sale | The offer for sale component of the
  Offer, comprising an offer for sale of up to 33,414,138…`) *before* the real cover
  sentence. CMR Green has a ₹3,000.00 million fresh issue. The fix was the defined-term
  veto (signal 1), which is immune to that ordering.

## 4. Disclosures — what this selection does not prove

1. **The unseen clause was touched by a machine, not a reader.** The OFS detector read the
   first 400 KB of *every* candidate, including the 4 unseen ones. It reduced each to one
   boolean plus a quote, and no quote is surfaced for the 4 (all are `ofs_only = false`, so
   `ofs_quote` is empty). No human or model has read or reasoned about their content. If a
   deterministic regex pass is judged to break the clause, the 4 must be re-drawn — that is
   a human call, recorded here rather than decided quietly.
2. **Sector labels are JUDGEMENT, not observed.** They come from issuer-name regexes plus a
   curated override table (`CURATED_SECTOR`). 2 of 20 remain `unknown` (`tolins-tyres`,
   `bptp`). D28 asks for *spread across* four sectors, not exhaustive classification, and
   five sectors are covered — but no claim is made that these labels are authoritative.
3. **The selection is greedy and was unstable.** Successive sector-rule fixes produced
   different valid selections, because largest-first picking chases the biggest documents
   (real-estate/infra DRHPs are systematically longer — an early run gave 8/20 infra). The
   list above is therefore **pinned** in `PINNED` in the script, and `verify` checks the
   pinned list. A gate that moves between runs cannot gate anything.
4. **`sahara-prime-city` is an atypical document** (a litigated, withdrawn-era filing). It is
   in the unseen block on purpose — an unseen outlier is a harder convergence test — but if
   it forces a schema change, that change must be judged on whether it generalises, not on
   whether it satisfies Sahara.

## 5. Next

The gate is selected and frozen. The remaining P2 work is the hand-check itself: for each of
the 16, confirm the parse is clean and record whether the document forces a schema change
against v0.3.0; then run the 4 unseen ones last, with the schema frozen, and count how many
force a change. D28 is met only when that count is zero.
