# Gate-4 unanimous tier — verification by reading (2026-11-30)

Gate 4 returned 31 unanimous (3/3) candidates. Three were the offer-expenses theme, adjudicated
separately (`FINDINGS-offer-expenses-adjudication-2026-11-30.md` → v0.10.0). This doc verifies the
other **28** against the document, the schema, and the four channels, and records the outcome.

Labels: `OBSERVED` (verbatim, page) · `DERIVED` · `JUDGEMENT`.

## 1. Method

For each candidate: locate the disclosure in the parsed page text (page number + verbatim quote),
check the schema for a field that holds it, and check the four channels (evidence / disclosure_gaps /
placeholders / caveats). Encode only when at least **three** documents attest the structure and the
four channels cannot hold it (the 3-document rule). Everything else is recorded, not encoded.

## 2. ENCODED — issued/paid-up share capital history (H28)

Four documents print a dated history of the **issued** equity share capital — allotments, buy-backs,
bonus issues, sub-divisions — and `CapitalStructure.authorised_capital_history` (v0.7, H14) is for
the **authorised** capital, so none of it had a home.

| doc | page | quote (OBSERVED) |
|---|---|---|
| HDB Financial 2024 | p35 | "The history of the Equity Share capital of our Company is set forth below" — a table with date, shares, face value, issue price, nature of allotment, consideration, allottees, cumulative shares and paid-up capital |
| HDFC Life 2017 | p111 | "(2) Preferential allotment of 110,200,000 Equity Shares to HDFC. (3) Preferential allotment of 9,751,930 Equity Shares to HDFC and 31,248,000 Equity Shares to Standard Life Assurance. (4) …" (16 dated preferential allotments to named allottees) |
| IRCON 2018 | p105 | "…sub-divided into…", "4,928,426 Equity Shares were bought back from December 26, 2017 from the retained earnings of our Company" (plus 1:1 and 1:4 bonus issues) |
| Metropolis 2018 | p94 | "Allotment of 385,990 Equity Shares … pursuant to a bonus issue in the ratio of 1:25" and "sub-divided … from 10,035,736 Equity Shares of ₹ 10 each to 50,178,680 Equity Shares of ₹ 2 each" |

Encoded as `ShareCapitalEventType` + `ShareCapitalEvent` + `CapitalStructure.issued_capital_history`
(v0.11.0, H28): `event_type`, `event_date`, `shares`, `face_value_rupees`, `issue_price_rupees`,
`allottees`, `nature`, `ratio`, `shares_after`, `paid_up_after_crore`, `note`.

## 3. ENCODED — debt-repayment loan detail (H29)

Three documents print the debt-repayment object as an **aggregate outstanding principal** separate
from the **portion paid from Net Proceeds**, plus a per-loan schedule. `UseOfProceedsItem` had only
`amount_from_proceeds`; `FundingSource` is for non-proceeds funding and `CostHead` for project-cost
heads, so a loan being repaid had no home.

| doc | page | quote (OBSERVED) |
|---|---|---|
| Aster 2017 | p114 | "Our Company has availed a secured term loan facility of ₹3,750.00 million from The Federal Bank Limited pursuant to the sanction letter dated March 22, 2017 and term loan agreement dated March 29, 2017. The relevant terms of the facility are set out below" |
| BPTP 2009 | p99 | "We intend to utilise an amount of Rs. 3250.00 million out of the Net Proceeds to repay a portion of the aggregate outstanding amount of Rs. 7716.11 million under loans availed by us from LIC and PNB" |
| GMR 2014 | p109 | "As on March 18, 2014 a portion of loan outstanding from the loan agreements as stated below was ₹ 21,303.85 million. Our Company intends to utilize the Net Proceeds … aggregating up to ₹ 4,500.00 million towards repayment of a portion of debt" |

Encoded as `DebtRepaymentLoan` + `UseOfProceedsItem.outstanding_principal_crore` /
`.outstanding_as_of` / `.debt_repayment_loans` (v0.11.0, H29).

## 4. RECORDED, not encoded — below the 3-document bar

| # | candidate | docs | bar verdict |
|---|---|---|---|
| escrow of promoter shares (Aster) | 1 | below (needs a 2nd/3rd) |
| exceptional loss item (BPTP) | 1 | below |
| litigation part-payment without "under protest" (Emaar) | 1 | below |
| Indian Embedded Value / ANW / VIF (HDFC Life) | 1 | below — insurer-specific |
| Green Shoe absolute share count (House of Pearl) | 1 | below |
| adverse ICFR opinion distinct from FS opinion (Pine Labs) | 1 | below |
| consolidated tax claims with case count (SAEL) | 1 | below |
| revenue-recognition policy / 30% threshold (Sahara) | 1 | below — could be a `Financials` accounting-policy field with a 2nd doc |
| NBFC capital adequacy / CRAR (Tata Capital) | 1 | below — sector-specific |
| planned rights issue (Tata Capital) | 1 | below — gate-2 theme G, still unadjudicated |
| borrowings split by tenor (GMR) | 1 | below |
| cross-object funding facility (House of Pearl) | 1 | below — a sanctioned facility shared across two objects |
| FX conversion rate + INR equivalent + rate date (Aster, Pine Labs) | 2 | below — a `Money` dual-currency extension needs a 3rd doc |
| ESOP authorised ceiling + per-scheme split (Canara, HDB) | 2 | below |
| preference class holder / face value / premium (Coffee Day, Hathway) | 2 | below |
| authorised preference share count / multi-class (BPTP, GMR) | 2 | below |

Each is a real lead but does not clear "no field from fewer than three documents". They stay leads
for the next gate, not silent rejections.

## 5. Carried rejection, not re-opened

**Interim use of Net Proceeds pending deployment** (Hathway p71: "we may utilize the Net Proceeds …
towards paying down our working capital / short term credit limits which will be redrawn…") is the
"pending-deployment instruments" rejection carried under §4.4. It re-appeared at 3/3 but is **not**
re-opened here — it needs its own adjudication like offer-expenses got, and the offer-expenses
decision explicitly left the other four §4.4 rejections untouched.

## 6. Net effect

v0.11.0 adds two structures (H28, H29) covering **7 of the 28** candidates (4 issued-capital + 3
debt-repayment). The remaining 21 are recorded leads. Schema now v0.11.0; 170 tests.
