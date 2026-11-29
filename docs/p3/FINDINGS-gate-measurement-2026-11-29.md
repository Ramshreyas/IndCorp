# Measurement findings — the gate's clustering rule was measuring phrasing (2026-11-29)

Run analysed: gate 3 (`runs/20261129T190419Z-gate`, v0.8.0, 475 verdicts, VOID on spend cap).
Script: `scripts/19_recluster.py`. **No new API spend** — this re-analyses existing verdicts.

## 1. Why the model-count question was worth asking

Asked whether the gate should run on one frontier model instead of five. The data says the
interesting answer is not about the number of models.

## 2. Agreement, measured on two different questions

**Closed axis questions — unanimity.** `0/490` broken on all three axes, in gates 2 and 3. All five
models, all 20 documents, all 5 sections: the schema preserves printed units, separates cost from
proceeds, and does not force invented ratings. No disagreement at all.

**Open-ended findings — heavy disagreement.** Cluster sizes, gate 3:

| families agreeing | clusters |
|---|---|
| 1 | **1,622** |
| 2 | 163 |
| 3 | 56 |
| 4 | **14 ← candidates** |
| 5 | **4 ← candidates** |

**88% of findings are raised by exactly one model.** Convergence is the exception, not the rule.

## 3. Coverage per model — recall saturates at three

| model | gate-2 candidates (of 28) | gate-3 candidates (of 18) | share of raw findings |
|---|---|---|---|
| gemini-4-neon | 26 | **18** | 11.5% |
| kimi-k3.1-pro | 26 | 15 | 12.7% |
| claude-fable-5.2 | 25 | 17 | 13.9% |
| muse-wonder | 25 | 16 | 13.4% |
| **gpt-6.2-astra** | **17** | **10** | **48.5%** |

No candidate was ever found by one model alone (structurally excluded by ≥4/5). Any of the top four
alone would surface 83–100% of the candidate subjects.

## 4. The finding: gpt-6.2-astra was penalised by the measure, not by its content

gpt emits **48.8% of all findings** yet joined only **10/18** candidates. The first reading was
"noisy". A direct check says otherwise: on the 8 candidates it was absent from, I compared the
candidate's disclosure text against gpt's own verdict for the same (document, section).

| section | document | gpt findings in that cell | keyword overlap with the candidate |
|---|---|---|---|
| legal | Brainbees | 22 | 11/16 |
| financials | GMR Energy | 9 | 9/11 |
| legal | HDFC Life | 19 | 6/8 |
| financials | House of Pearl | 11 | 14/18 |

**In every sampled case gpt named the same substance.** It simply writes each finding more
granularly, so `difflib` ratio never reached 0.55 and the findings never joined a cluster.

**The shipped measure was therefore measuring wording.** A model that writes differently — more
verbosely, more tersely, in different vocabulary — was systematically undercounted. That is a
measurement artefact, not a property of the model.

## 5. The parameter moves the answer by 3×

Re-clustering the identical 475 verdicts:

| measure | candidates at ≥4/5 |
|---|---|
| text difflib ≥ 0.55 (shipped) | **18** |
| concept Jaccard ≥ 0.40 | 14 |
| concept Jaccard ≥ **0.35** (adopted) | **31** |
| concept Jaccard ≥ 0.30 | 44 |

**A gate whose verdict swings from 14 to 44 across a free parameter is not yet a gate.** Two
consequences:

1. **Adopted:** concept-token Jaccard ≥ 0.35 — compares *what is claimed*, not how it is worded.
   Pinned in pre-registration v6.
2. **Recorded:** no threshold in this range is "correct"; there is no ground truth for "same
   finding". The number of candidates is a sensitivity, not a fact, and any release must describe it
   as one.

## 6. What the extra 21 candidates contain

Not junk. A sample at the ≥4/5 tier under concept clustering:

| M | section | doc | disclosure |
|---|---|---|---|
| **5/5** | objects | HDFC Life | "Who bears the Offer expenses: the Selling Shareholders, pro rata to their Offered Shares" |
| 5/5 | capital | HDB Financial | allotment-by-allotment share capital history |
| 5/5 | financials | GMR Energy | borrowings split long-term / short-term |
| 5/5 | legal | Metropolis | creditor materiality as 5% of consolidated trade payables |
| 4/5 | objects | Hathway | facility-level borrowing detail with a named lender (ICICI) |
| 4/5 | legal | SAEL | **Emphasis of Matter** paragraphs, distinct from Other Matters |
| 4/5 | objects | BPTP | aggregate fund requirement across all objects |
| 4/5 | capital | House of Pearl | Green Shoe sized as an **absolute share count** |

Two of these matter specifically:

**6.1 The offer-expenses item — a rejection now contested.** It is the item rejected at gate 1 and
carried forward under §4.4, on the grounds that it is qualitative prose with no amounts. Under the
corrected measure it is **5/5 and appears across four documents** (HDFC Life, IRCON, HDB Financial,
Hathway). The original reasoning is still coherent — a `Caveat` *can* carry "selling shareholders bear
offer expenses pro rata" — but a feature that recurs in every OFS-heavy offer and determines how net
proceeds are split between company and sellers looks more like structure than prose.

**It is not being reversed in this session.** Reversing a rejection because a re-measure raised its
score is the exact failure mode pre-registration exists to prevent. Gate 4 will run **without** the
§4.4 exclusion list so the panel's raw view is on record, and the next session adjudicates it
explicitly after reading the four documents.

**6.2 A v0.9.0 hold-out was wrong.** v0.9.0 held out "loan-level secured-borrowing detail" because a
page-text search found prose only and no verified instance. The concept re-cluster surfaces it at
4/5 with a **named lender**, so the disclosure does exist in prose. The hold-out reason was
"unverified at 3 documents", which was honest — but the conclusion "the data is in tables" was not
established and is withdrawn.

## 7. Consequences for the protocol

1. **Gate 4 runs on a 3-model panel** (`fable-5.2`, `gemini-4-neon`, `muse-wonder`): recall saturates
   at three, cost falls from ~$100 to ~$60. **Provisional** — the drop was justified on text-clustered
   coverage, which is the measure just shown to be biased. Re-check after gate 4.
2. **Concept clustering replaces text similarity**, pinned at Jaccard ≥ 0.35.
3. **The 2–3 family tier is now a reading obligation, not a discard pile.** 219 clusters at 2–3
   families under the old measure were never read. Any PASS must state that this tier was reviewed.
4. **The five-axis calibration is unaffected** — those answers were unanimous, so the clustering
   change does not touch D31 binding 2.

## 8. What this does and does not change

* **Does not** change any schema decision. Nothing was encoded from this analysis.
* **Does** change what a gate verdict means: previously it depended on a phrasing-sensitive measure,
  so "18 candidates" and "0 candidates" were partly statements about vocabulary.
* **Does** reopen one rejection (offer expenses) for explicit adjudication rather than silent
  reversal.
* **Does** confirm the panel's specificity was never the problem: 35 candidates across gates 1–2,
  30 verified real by reading, 5 rejected as representable, **zero fabricated quotes**.
