# Findings — P2 text reuse: near-duplicate documents + boilerplate share (2026-11-28)

**Scope:** R5 (template leakage across the train/dev/test split) and R6 (boilerplate
dominating CPT) both need the same primitive — turn text into a comparable fingerprint
and decide when spans/documents are "the same template". This note records the method,
the full-corpus numbers, and what they mean for the D15 split and for CPT
down-weighting. Code: `src/indcorp/ingest/shingle.py` (18 tests),
`scripts/13_reuse.py` (exact + near-dup docs), `scripts/14_boilerplate_minhash.py`
(near-identical paragraphs), caches in `data/reuse/`.

**Headline:** at Jaccard ≥ 0.7 (D15's threshold), the corpus has **32 near-duplicate
document pairs — all same-issuer refilings, one of which crosses the train/dev
boundary**. Boilerplate measured two ways: exact-normalised (byte-identical) is **28.8%
of paragraphs/doc** (≥2-doc recurrence), and near-identical (10-word-shingle Jaccard ≥
0.7) is **32.0%** (24.4% word-weighted). The top boilerplate paragraph appears in
**1,130 of 1,947 docs (58%)**. The R5 "60–70% boilerplate" estimate is **not reached**
by lexical near-duplication even at a loose 0.3 threshold (52.2%); the gap is semantic
templating, which shingles cannot see.

## 1. Method (three deliberate choices)

1. **Word shingles, not character shingles.** D15's "10-shingle" is Broder's ``w``-shingle
   (a window of 10 consecutive words). Robust to whitespace/formatting noise; a parser
   that re-wraps a paragraph should not break the match.
2. **Bottom-``k`` MinHash (KMV), not permutation MinHash.** Both are MinHash estimators;
   KMV needs one hash per shingle instead of 128 per shingle. `k = 256`. Jaccard is the
   ``m/k`` estimator (Beyer et al. 2007). Deterministic: `h64` is blake2b, never the
   salted `hash()`.
3. **Exact normalised text for boilerplate.** A paragraph is boilerplate at threshold ``t``
   if its normalised text (lowercase, `[0-9a-z]` runs only, whitespace-collapsed) appears
   in ≥ ``t`` distinct documents. Exact match is a defensible *lower bound*; near-identical
   (MinHash) span matching is the next pass and is not silently substituted for it.

Throughput: sketches for all 1,947 docs in **556 s** (~0.28 s/doc, markdown-read bound,
resumable per-doc caches). Near-dup pairwise (1.89 M pairs) in **105 s**. Boilerplate
aggregation in **2.9 s**.

## 2. Near-duplicate documents (D15)

| metric | value |
|---|---|
| pairs with Jaccard ≥ 0.7 | **32** |
| pairs at Jaccard = 1.000 | **4** |
| cross-split pairs (train↔dev / dev↔test / train↔test) | **1** |
| cross-*issuer* pairs (two different issuers) | **0** |

**All 32 pairs are the same issuer refiled** (a DRHP re-filed days-to-months later, or
the same issuer under a spelling variant). No pair unites two different issuers — whole
documents of distinct issuers sit well below 0.7 even though they share boilerplate.

**The four Jaccard-1.000 pairs are worth naming, because they are *not* all the same
kind of thing:**

* `india-renewable-energy-development-agency-limited_2017-12-26` ↔
  `indian-renewable-energy-development-agency-limited_2017-12-26` — same date, issuer
  name differs by `india` vs `indian`. **Distinct SEBI files** (7.7 MB vs 10.0 MB, different
  SHA-256, different `attachdocs` ids), so this is SEBI's listing carrying a typo'd issuer
  name alongside the correct one — one filing recorded under two titles, or two versions
  uploaded the same day.
* `narmada-bio-chem-limited_2018-10-16` ↔ `narmada-biochem-limited_2018-09-28` — distinct
  files (539 pp each, different sha), 18 days apart: a re-filing under a respelled name.
* `gallantt-ispat-limited` (2009-12-21 ↔ 2009-12-29) and `genus-paper-products-limited`
  (2010-03-19 ↔ 2010-04-01) — distinct files, 8–13 days apart, unchanged text: genuine
  re-filings.

**Correction (2026-11-28, same session):** an earlier draft of this note called three of
these "manifest duplicates (duplicate listings)". That was wrong — every pair carries a
distinct SHA-256, a distinct size and a distinct source URL, so none is a duplicated
*crawl*. The corpus genuinely holds same-issuer re-filings; that is a real corpus fact
(the thing near-dup detection exists for), not a manifest bug. The `india`/`indian` pair
is a SEBI listing artefact worth flagging to the manifest (two titles, one issuer), but it
is still two distinct documents.

**The one cross-split pair is the leakage D15 exists to catch:**

* `kronox-lab-sciences-limited_2023-12-04_drhp_v1` (train, ≤2023-12-31) ↔
  `kronox-lab-sciences-limited_2024-01-31_drhp_v1` (dev, 2024 H1), Jaccard **0.730**
  (382 pp vs 385 pp; distinct files, a genuine revision).

A second pair sits just under the line at 0.699 (`stallion-india-fluorochemicals`
2023-12-19 ↔ 2024-03-22), so "≥0.7" is not a cliff — near the boundary the ranking
matters more than the exact threshold, and the policy should cover both.

**Consequence for P3/P4:** near-duplicate removal across the split cannot be
all-or-nothing at 0.7. The kronox pair must be resolved (drop one side, or move both to
train) before the dev set is used, and the decision should be recorded with the doc_ids,
not just a count. The 32-pair list is in `runs/2026-11-28-reuse/neardup.txt`.

## 3. Boilerplate share (R6)

Corpus: 1,947 docs, **3,609,466 distinct paragraphs** (mean ≈ 1,856/doc; paragraphs are
blank-line-separated markdown blocks ≥ 100 normalised chars).

**Paragraph-frequency histogram** (a paragraph's hash occurring in `n` distinct docs):

| n | paragraphs |
|---|---|
| 1 | 2,578,566 (71.4%) |
| 2 | 170,620 |
| 3 | 39,960 |
| 5 | 9,678 |
| 10 | 1,841 |
| 50 | 45 |
| 100 | 9 |
| 200 | 3 |

**Boilerplate share per document** (fraction of a doc's distinct paragraphs whose hash
recurs in ≥ `t` docs):

| threshold `t` | mean | median |
|---|---|---|
| ≥ 2 docs | **28.8%** | 26.2% |
| ≥ 10 docs | 9.0% | 8.9% |
| ≥ 50 docs | 3.0% | 3.0% |
| ≥ 100 docs | 1.7% | 1.7% |

**What the top boilerplate paragraphs actually are** (verified by reading, not assumed):

* "The Equity Shares have not been and will not be registered, listed or otherwise
  qualified in any other jurisdiction outside India…" — **1,130 docs (58%)**.
* "In case of a mutual fund, a separate Bid can be made in respect of each scheme…" — 920.
* "The Bid cum Application Form is liable to be rejected if the above instructions…" — 851.
* "…to register himself or herself as the holder of the Equity Shares…" (transfer on
  death) — 765.
* "The Underwriting Agreement is dated [●]…" — 484.

All are canonical SEBI-mandated offer-document language. The detector is finding
template text, not noise.

### Near-identical boilerplate (MinHash/Jaccard)

Exact match cannot see a templated paragraph with an issuer name, number or date
substituted. The near-identical pass fingerprints each distinct paragraph by its set of
10-word shingles and clusters paragraphs whose shingle-set Jaccard ≥ `J` (anchor LSH +
union-find, representative mode; validated against exact pairwise to within ~1 pp).
Spread = the number of distinct documents a near-dup cluster touches.

| J | ≥2 docs (para / word) | ≥10 docs (para / word) | ≥50 docs (para / word) |
|---|---|---|---|
| 1.0 (exact) | 28.8% / — | 9.0% / — | 3.0% / — |
| 0.7 | 32.0% / 24.4% | 12.3% / 8.1% | 5.1% / 3.0% |
| 0.5 | 41.7% / 35.3% | 20.1% / 16.0% | 10.8% / 8.5% |
| 0.3 | 52.2% / 47.9% | 31.7% / 29.1% | 23.4% / 22.2% |

Method note: `scripts/14_boilerplate_minhash.py` (`sig` → per-doc `.npz`; `report` → LSH
+ clustering). `N = 3,609,458` paragraphs, 317.7 M shingles. Representative mode does
28.8 M Jaccard confirmations in ~60 s; exact pairwise is ~640 M (the largest single
10-word shingle appears in 13,617 paragraphs) and is impractical at full corpus — the
representative undercount is ~1 pp (14.4% vs 15.5% on a 60-doc validation subset).

## 4. What the number means — and what it corrects

* **The R5 "60–70% boilerplate" estimate is not supported by lexical reuse.** Byte-
  identical is 28.8%; near-identical at Jaccard ≥ 0.7 is 32.0%; only at a *loose* 0.3
  threshold (30% of 10-word windows shared) does it reach 52.2% — still short of 60–70%,
  and 0.3 is arguably no longer "the same template" but "similar legal prose". The gap
  between lexical reuse and the 60–70% claim is **semantic** templating (same section
  structure, same *type* of content, different words), which shingles cannot measure.
* **Word-weighted share is *lower* than paragraph share** (24.4% vs 32.0% at J=0.7):
  boilerplate paragraphs are shorter than issuer-specific prose. R6's token-level
  down-weighting therefore targets ~24% of tokens at J≥0.7, ~48% at J≥0.3.
* **"Re-learning the same paragraph 2,000 times" (R6) is overstated.** Only 45 paragraphs
  recur verbatim in ≥50 docs and 3 in ≥200. Even near-identical (J≥0.7), only ~5% of
  paragraphs recur across ≥50 docs. The waste is real (a handful of SEBI-mandated blocks
  in ~half the corpus) but it is a *narrow* set of blocks, not "most of a DRHP".
* **The long tail (71% single-doc paragraphs) is the real content** — financials,
  issuer-specific risk factors, promoter bios. Down-weighting should target the ≥10-doc
  buckets specifically, not the whole ≥2-doc set.

## 5. The R6 down-weighting artifact (`weights`)

`scripts/14_boilerplate_minhash.py weights` emits the artifact P4 will consume. Policy
(`shingle.para_weight`, scalar + tested; the script holds a numpy vectorisation pinned to
it by `tests/test_boilerplate_weights.py`):

```
spread <= 1        -> weight 1.0     (unique: this is the content the model should learn)
spread >= 10       -> weight alpha   (template: floor, default alpha = 0.3)
otherwise          -> linear in (spread-1)/9
```

**The floor is deliberate, not laziness.** Dropping boilerplate to zero would leave the
model unable to *reproduce* mandatory disclosure language, which P3 extraction still has
to quote verbatim for `evidence.quote` (AGENTS.md rule 9). We want the model to see the
register, just far less often.

### Output

* `data/reuse/doc_weight.json` — doc_id → token-weighted mean weight, plus shares and
  exposure statistics (the audit trail).
* `data/reuse/weights/<doc_id>.npz` — per paragraph: `h` (normalised-text hash), `nwords`,
  `spread`, `weight` (float32). **Keyed by paragraph hash, not by ordinal**, so a future
tokeniser or citation builder can rejoin on normalised text without depending on our
parse order.

### Result at alpha=0.3, spread≥10, J≥0.7

| metric | value |
|---|---|
| paragraphs fully down-weighted | 12.3% (8.1% of words) |
| mean doc weight | **0.9135** (median 0.9164) |
| boilerplate tokens (≥10 docs) | 30.3 M of 360.1 M = **8.4%** |
| largest template | 902 occurrences, **1,015,608 tokens** (0.28% of the corpus) |

### The honest caveat: a weight floor does not cap exposure

A per-occurrence weight reduces *how much* each sighting contributes; it does not reduce
*how many times* a block is sighted. The single largest template is still fed to the model
902 times at weight 0.3 — i.e. an effective 271 repetitions of one 1,127-token block. The
numbers say `alpha` alone is a **mild** correction (total tokens 360.1 M → 329.0 M, a
8.6% reduction).

Two real levers exist and are **not yet applied**, because both are token-budget decisions
that belong to P4, not P2:

1. **Sublinear frequency weighting** — weight ∝ `1/(1 + log(occurrences))` instead of a
   flat floor. This does cap total exposure per template.
2. **Per-template exposure cap** — keep at most `k` copies of any cluster in the sampling
   distribution (deduplicate at the *document* level, not the token level).

Recommendation recorded for P4: start from the measured `alpha=0.3` artifact, then A/B
sublinear weighting against it. Do not silently raise `alpha` to make the number look
better — the 1 M-token template is a real corpus fact, not an artefact of the policy.

## 6. Next

1. **Resolve the kronox cross-split pair (D15)** — record the decision (drop a side, or
   move both to train) with doc_ids; extend the same rule to the 0.699 stallion pair by
   policy, not by rounding.
2. **A/B the weighting policy at P4** — flat floor (`alpha=0.3`, shipped) vs sublinear
   `1/(1+log n)` vs a per-template exposure cap. The exposure table above is the baseline
   to beat.
3. **Correct the roadmap's R5/R6 wording** from the assumed "60–70%" to the measured
   ~32% (lexical, J≥0.7) — done in `roadmap.md` §12 (flagged, wording still to be edited
   in R5/R6 rows by the human if they want the table row itself changed).
4. **Manifest duplicate audit** — ~~the three Jaccard-1.000 spelling-variant pairs look
   like duplicate listings~~ **done: they are distinct files (distinct SHA-256, size and
   URL), not duplicates.** Only the `india`/`indian`-renewable pair is a SEBI listing
   artefact (two titles, one issuer, same date); flag it in the manifest notes, do not
   delete either record.
