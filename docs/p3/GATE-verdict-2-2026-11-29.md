# D28 RE-GATE — verdict and candidate register (2026-11-29)

Run: `runs/20261129T171534Z-gate` (log: `runs/2026-11-29-regate/run.log`).
Pre-registration: `GATE-preregistration-v4-regate-2026-11-29.md` (frozen before the run).
**490 verdicts, 0 errors, $78.45, 44.7 min.** 20 documents × 5 sections × 5 models.

## VERDICT: **FAIL** — the gate cannot pass, and the reason is now specific.

28 candidates at ≥4/5 convergence. Verification by reading is **not yet done** for these, so this
document registers them; it does not claim 28 forced changes. But the gate cannot be scored a pass:
the schema has no representation for whole categories of disclosure (convertible preference shares,
lock-in terms, offer allocation categories), and several candidates are demonstrably disclosures the
schema cannot hold.

## 1. Axis result — 0/490 broken, for the second gate running

| axis | broken |
|---|---|
| `forces_risk_severity_rating` | 0/490 |
| `preserves_printed_unit` | 0/490 |
| `distinguishes_project_cost_from_proceeds` | 0/490 |

Across 20 documents × 5 sections × 5 models the panel never found v0.6.0 unable to preserve a
printed unit, unable to separate project cost from proceeds, or forcing an invented rating.

**The core of the schema is sound on every structural axis we can ask about directly. What it lacks
is breadth of coverage, not soundness of design.** That distinction is the main result of the two
gates and should survive into the model card and the paper.

## 2. Where the candidates are — the newly-probed sections

| section | candidates | probed before? |
|---|---|---|
| **capital** | **16** | **no** |
| legal | 7 | no |
| objects | 3 | yes (5 forced at gate 1) |
| financials | 2 | yes |
| risk | 0 | yes |

16 of 28 are in `capital_structure` — a section audited for the first time. **Gate 1's five forced
changes were all in `objects`; gate 2's are overwhelmingly in capital structure.** Adding coverage
did not find more of the same; it found a different, larger hole. This is the strongest argument for
the section widening, and it also means the gate is not converging by narrowing — it is converging by
enumerating.

## 3. Candidate register — grouped, unverified

`M` = model families converging. Nothing below is a forced change until verified per §4.2.

### A. Capital structure — preference shares and CCPS (4)
| # | M | doc | disclosure |
|---|---|---|---|
| 10 | 4 | Brainbees | Outstanding convertible preference shares, mandatory conversion into equity before the RHP |
| 11 | 4 | Emaar MGF | Redeemable cumulative preference shares issued on conversion of debentures |
| 12 | 4 | GMR Energy | Outstanding CCPS convert into up to **981,610,756** Equity Shares before the RHP |
| 19 | 4 | TVS Supply Chain | Series D and E CCPS with instrument counts and maximum shares on conversion |

### B. Lock-in and promoters' contribution (4)
| # | M | doc | disclosure |
|---|---|---|---|
| 3 | **5** | Sahara Prime City | 20% of post-Issue capital locked 3 years; balance locked differently |
| 8 | 4 | BPTP | Same structure, different periods |
| 14 | 4 | HDB Financial | 20% of fully diluted post-Offer capital locked 18 months; excess 6 months |
| 15 | 4 | IRCON | **18,810,315** shares (20% of post-Offer capital) locked 3 years |

### C. Offer allocation (2)
| # | M | doc | disclosure |
|---|---|---|---|
| 1 | **5** | IRCON | Employee Reservation Portion up to 500,000 shares, 5% of post-Offer capital, capped |
| 2 | **5** | IRCON | Category allocation of the Net Offer: 50% QIB (5% of that to MFs), ≥15% NII, ≥35% retail |

### D. Share capital mechanics (3)
| # | M | doc | disclosure |
|---|---|---|---|
| 9 | 4 | BPTP | Authorised capital changed by dated resolutions, reclassified equity↔preference |
| 13 | 4 | GMR Energy | Share premium account balance before the Issue, `[●]` after |
| 18 | 4 | Tata Capital | Total number of shareholders as at a beneficiary-position date |

### E. Options / ESOP (1)
| # | M | doc | disclosure |
|---|---|---|---|
| 16 | 4 | Tata Capital | Option counts: granted, lapsed, vested-not-exercised, exercised |

### F. Pledges as counts, not percentages (1)
| # | M | doc | disclosure |
|---|---|---|---|
| 20 | 4 | TVS Supply Chain | Pledge counts per promoter, named pledgee, underlying instrument |

`Promoter.shares_pledged_pct` exists; absolute counts and the pledgee do not.

### G. Contingent offers other than pre-IPO/Green Shoe (1)
| # | M | doc | disclosure |
|---|---|---|---|
| 17 | 4 | Tata Capital | Planned pre-RHP rights issue up to **₹17,480.0 million** that explicitly does **not** reduce the Fresh Issue |

Note the direction: not a Green Shoe (adds), not a pre-IPO placement (reduces) — a third contingency.

### H. Litigation amounts and materiality (3)
| # | M | doc | disclosure |
|---|---|---|---|
| 7 | **5** | Sahara Prime City | One tax case with several distinct printed amounts: original demand ₹54,23,41,644, reduced demand, and interest |
| 24 | 4 | IRCON | Board Materiality Policy threshold for material litigation: 1% of revenue = ₹330.10 million |
| 6 | **5** | House of Pearl | Declaration that none of the company/subsidiaries/promoters/directors are on the RBI wilful-defaulter list |

`LitigationCase.amount_crore` is one `Money`; a case printing demand, reduced demand and interest has
three.

### I. Financials detail (3)
| # | M | doc | disclosure |
|---|---|---|---|
| 4 | **5** | GMR Energy | Capital work-in-progress and intangible assets under development, as balances at each period end |
| 21 | 4 | Emaar MGF | Auditors confirm **no dividends** were declared in any restated period |
| 5 | **5** | Hathway | Depreciation/amortisation for each of three years, stated as the driver of net losses |

(#5 was returned under the `legal` section but is a P&L line — an artefact of where the sentence
sits in the chapter, not a legal disclosure.)

### J. Creditors and materiality (1)
| # | M | doc | disclosure |
|---|---|---|---|
| 25 | 4 | Pine Labs | Total trade payables, material-creditor threshold **₹253.91 million**, count of material creditors, dues |

### K. Objects (2)
| # | M | doc | disclosure |
|---|---|---|---|
| 26 | 4 | Hathway | Pending deployment parkable in specified liquid instruments or used to repay redrawable facilities |
| 28 | 4 | Nuziveedu | Offer-for-sale **share count is a ceiling** ("up to"), not a point value |

### L. Insurer metrics (1)
| # | M | doc | disclosure |
|---|---|---|---|
| 22 | 4 | HDFC Life | VNB, VNB margin, APE, PVNBP, with PVNBP printed in **INR billion** |

Insurer line items were **deliberately not modelled** in v0.3–v0.6 ("only the two-primary-statement
structure"). This candidate asks to reopen that, and its INR-billion unit is a real
`preserves_printed_unit` concern the axis question did not catch — worth noting as an axis blind spot.

## 4. §4.4 — one candidate must be checked against a known rejection

**#27 (HDFC Life, `objects`): "Offer expenses are borne by the Selling Shareholders pro rata to their
Offered Shares, and any payments made by the Company…"** — this is the same theme as the **rejected**
Hathway candidate (gate 1). Per §4.4 it is **not** re-accepted. It differs only if the HDFC Life text
states a *company-borne share* or an amount; if it is again purely a qualitative apportionment rule,
it stays rejected and a `Caveat` carries it.

## 5. Coverage and void checks

* **0 errors in 490 calls.** No cell below 5 completed verdicts.
* Probes: **98**. Every document yielded ≥4 of 5 sections; two yielded 4 (`tolins-tyres` no risk;
  `tvs-supply-chain` no objects).
* The chapter-key fallback fix worked: `nuziveedu-seeds` now yields risk/financials/legal/capital
  instead of just `objects`. **Gate 1's "segmentation limitation" was a scoping bug and is
  corrected.**

## 6. What this verdict licenses — and what it does not

* **Licensed:** the schema's *design* holds on every directed axis (0/490 × 2 gates); its *coverage*
  of capital structure, litigation and offer allocation does not. 28 candidates, 16 in a section
  never previously audited.
* **NOT licensed:** "28 forced changes". Those require verification by reading, which has not been
  done for this set.
* **NOT licensed:** "the gate is converging". Candidates went 7 → 28. The *reason* is coverage, not
  regression — but the honest statement is that the schema is further from done than gate 1
  suggested, because gate 1 only looked where the schema was strongest.

## 7. Recommendation

Scope **v0.7.0** to the capital-structure cluster (themes A–F: 15 of 28 candidates) as one coherent
pass, since they share a single subject — the pre-issue capital account and its conversion, lock-in
and allocation mechanics — rather than patching them one at a time. Verify the remaining themes
(H–L) by reading before deciding; several look caveat-representable (e.g. #6 wilful-defaulter
declaration, #21 no dividends, #24 materiality policy are qualitative).

**Re-gating a third time before completing that pass would cost ~$78 to rediscover the same 28.**
