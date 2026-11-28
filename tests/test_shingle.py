"""Tests for P2 text-reuse primitives (`shingle.py`).

Locks the comparison contract that near-duplicate detection (D15) and boilerplate
measurement (R5/R6) rest on:

* normalisation is case- and punctuation-insensitive but preserves digit runs;
* shingles are Broder ``w``-shingles (windows of ``k`` words), not character n-grams;
* ``h64`` is deterministic and seedless (stable across processes);
* bottom-``k`` sketches are the ``k`` smallest distinct hashes, and ``kmv_jaccard`` is
  the ``m/k`` estimator (identical -> 1.0, disjoint -> 0.0);
* paragraph splitting treats a table as one unit and drops noise by normalised length;
* boilerplate counts use *distinct documents*, deduplicating repeats within one doc.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from indcorp.ingest.shingle import (  # noqa: E402
    boilerplate_counts,
    h64,
    hash_freq,
    kmv_jaccard,
    kmv_sketch,
    normalize,
    para_weight,
    paragraph_hashes,
    paragraph_shingles,
    split_paragraphs,
    word_shingles,
    words,
)

# -- normalisation -----------------------------------------------------------


def test_normalize_lowercases_and_strips_punctuation():
    assert normalize("  Revenue from Operations, net of Taxes (₹ crore)  ") == (
        "revenue from operations net of taxes crore"
    )


def test_normalize_preserves_digit_runs():
    # "21,511.38" -> "21 511 38" (punctuation becomes separators; digits survive)
    assert normalize("21,511.38") == "21 511 38"


def test_words_is_normalized_split():
    assert words("(a) Issued, Subscribed & Paid-up") == [
        "a",
        "issued",
        "subscribed",
        "paid",
        "up",
    ]


# -- shingles ----------------------------------------------------------------


def test_word_shingles_windows_of_ten():
    text = "one two three four five six seven eight nine ten eleven"
    shingles = list(word_shingles(text, k=10))
    assert shingles == ["one two three four five six seven eight nine ten",
                        "two three four five six seven eight nine ten eleven"]


def test_word_shingles_short_text_is_empty():
    assert list(word_shingles("only nine words here that are few")) == []
    assert list(word_shingles("one two three four five six seven eight nine", k=10)) == []


def test_word_shingles_ignore_case_and_punctuation():
    assert list(word_shingles("Alpha Beta, Gamma Delta Epsilon Zeta Eta Theta Iota Kappa")) == list(
        word_shingles("alpha beta gamma delta epsilon zeta eta theta iota kappa")
    )


# -- hashing -----------------------------------------------------------------


def test_h64_is_deterministic_and_distinguishing():
    assert h64("risk factors") == h64("risk factors")
    assert h64("risk factors") != h64("risk factor")
    assert 0 <= h64("x") < 2**64


# -- bottom-k sketches -------------------------------------------------------


def test_kmv_sketch_returns_k_smallest_distinct():
    shingles = [f"shingle {i:05d}" for i in range(1000)]
    sk = kmv_sketch(shingles, k=64)
    assert len(sk) == 64
    assert sk == tuple(sorted(sk))
    assert sk == tuple(sorted({h64(s) for s in shingles})[:64])


def test_kmv_sketch_short_set_is_shorter():
    sk = kmv_sketch(["a", "b", "c"], k=64)
    assert len(sk) == 3


def test_kmv_jaccard_identical_and_disjoint():
    a = [f"common-{i}" for i in range(2000)]
    b = [f"common-{i}" for i in range(2000)]  # identical set
    sa, sb = kmv_sketch(a), kmv_sketch(b)
    assert kmv_jaccard(sa, sb) == 1.0

    c = [f"disjoint-{i}" for i in range(2000)]
    sc = kmv_sketch(c)
    assert kmv_jaccard(sa, sc) == 0.0


def test_kmv_jaccard_partial_overlap_is_reasonable():
    # |A| = |B| = 2000, |A ∩ B| = 1000, |A union B| = 3000 -> Jaccard = 1/3
    base = [f"word {i} " * 5 for i in range(2000)]
    a = base[:1000] + [f"a-only-{i}" for i in range(1000)]
    b = base[:1000] + [f"b-only-{i}" for i in range(1000)]
    est = kmv_jaccard(kmv_sketch(a), kmv_sketch(b))
    assert 0.28 < est < 0.38


def test_kmv_jaccard_rejects_short_sketch():
    with pytest.raises(ValueError):
        kmv_jaccard(kmv_sketch(["a", "b"]), kmv_sketch(["c", "d"]), k=256)


# -- paragraphs --------------------------------------------------------------


def test_split_paragraphs_splits_on_blank_lines_and_filters_short():
    para = "First paragraph with enough words to clear the minimum length filter here " * 5
    md = f"{para}\n\nshort\n\n| a | b |\n| 1 | 2 |"
    blocks = list(split_paragraphs(md, min_chars=100))
    assert len(blocks) == 1
    assert blocks[0].startswith("First paragraph")


def test_split_paragraphs_table_is_one_block():
    rows = "\n".join(f"| Row {i} | Value {i} |" for i in range(20))
    table = "| Particulars | Notes |\n" + rows
    md = "long enough preamble text to make the paragraph pass the filter " * 5 + f"\n\n{table}"
    blocks = list(split_paragraphs(md, min_chars=100))
    assert any("Particulars" in b and "Value 19" in b for b in blocks)


def test_paragraph_hashes_deduplicate_within_doc():
    para = "this paragraph is repeated exactly within one document " * 4
    md = f"{para}\n\n{para}\n\nanother distinct paragraph " * 8
    hs = paragraph_hashes(md, min_chars=100)
    assert len(hs) == 2  # repeated paragraph counted once


def test_paragraph_shingles_are_sorted_distinct_and_deduped():
    para = "one two three four five six seven eight nine ten eleven " * 3
    md = f"{para}\n\n{para}\n\nanother separate paragraph with enough words " * 8
    rows = list(paragraph_shingles(md, min_chars=100))
    assert len(rows) == 2  # the repeated paragraph counts once
    for _h, _nwords, sh in rows:
        assert sh == tuple(sorted(sh))
        assert len(sh) == len(set(sh))  # distinct


def test_paragraph_shingles_near_identical_share_more_than_unrelated():
    # same template with one word substituted -> high Jaccard; unrelated -> ~0.
    # (A single substitution in a *long* paragraph disturbs few 10-word windows.)
    tmpl = "the company has not filed any application for any approval from the {} "
    a = tmpl.format("reserve bank") * 6
    b = tmpl.format("government") * 6
    c = "totally different subject about unrelated matters with other vocabulary " * 6
    sa = next(paragraph_shingles(f"{a}\n\n", min_chars=0, k=10))[2]
    sb = next(paragraph_shingles(f"{b}\n\n", min_chars=0, k=10))[2]
    sc = next(paragraph_shingles(f"{c}\n\n", min_chars=0, k=10))[2]
    j_ab = len(set(sa) & set(sb)) / len(set(sa) | set(sb))
    j_ac = len(set(sa) & set(sc)) / len(set(sa) | set(sc))
    assert 0 < j_ab < 1  # near-identical, not identical
    assert j_ab > j_ac  # clearly more similar than unrelated


# -- boilerplate counts ------------------------------------------------------


def test_boilerplate_counts_use_distinct_documents():
    shared = h64("shared boilerplate text " * 20)
    doc_hashes = {
        "d1": {shared, h64("d1 only " * 20)},
        "d2": {shared, h64("d2 only " * 20)},
        "d3": {shared},
    }
    freq = hash_freq(doc_hashes)
    assert freq[shared] == 3
    counts = boilerplate_counts(doc_hashes, freq, thresholds=(2, 3))
    assert counts[2] == {"d1": 1, "d2": 1, "d3": 1}  # shared appears in >=2 docs
    assert counts[3] == {"d1": 1, "d2": 1, "d3": 1}  # shared appears in >=3 docs


# -- R6 down-weighting policy ------------------------------------------------


def test_para_weight_unique_paragraph_gets_full_weight():
    assert para_weight(1) == 1.0
    assert para_weight(0) == 1.0  # defensive: no negative weights


def test_para_weight_template_hits_floor_at_min_docs():
    assert para_weight(10, alpha=0.3, min_docs=10) == 0.3
    assert para_weight(500, alpha=0.3, min_docs=10) == 0.3  # saturates, never rarer


def test_para_weight_interpolates_between_unique_and_floor():
    # min_docs=10 -> spread 5.5 is the midpoint: 1 - 0.7*0.5 = 0.65
    assert para_weight(1 + 9 * 0.5, alpha=0.3, min_docs=10) == pytest.approx(0.65)
    lo, hi = para_weight(4), para_weight(7)
    assert 0.3 < hi < lo < 1.0


def test_para_weight_alpha_1_is_noop_and_alpha_0_drops():
    assert para_weight(50, alpha=1.0) == 1.0
    assert para_weight(50, alpha=0.0) == 0.0


def test_para_weight_rejects_bad_parameters():
    with pytest.raises(ValueError):
        para_weight(5, alpha=1.5)
    with pytest.raises(ValueError):
        para_weight(5, alpha=-0.1)
    with pytest.raises(ValueError):
        para_weight(5, min_docs=1)
