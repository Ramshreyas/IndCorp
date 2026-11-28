"""P2 — text-reuse primitives: near-duplicate documents and boilerplate spans.

R5 (template leakage) and R6 (boilerplate dominating CPT) both need the same basic
machinery: turn text into a small, comparable fingerprint and decide when two spans or
documents are "the same template". This module provides that.

Choices, all deliberate:

* **Word shingles, not character shingles.** D15's "10-shingle" is Broder's ``w``-shingle
  (a window of ``w`` consecutive words), which is what the canonical near-duplicate
  literature uses and is robust to whitespace/formatting noise that character shingles
  are not. A parser that re-wraps a paragraph should not break the match.
* **Bottom-``k`` MinHash (KMV), not permutation MinHash.** Both are MinHash estimators;
  KMV needs one hash per shingle instead of ``num_perm`` per shingle, which is the
  difference between a full-corpus run taking minutes and taking hours. The Jaccard
  estimator is the standard ``m/k`` (Beyer et al., "On synopses for distinct-value
  estimation under multiset operations", 2007).
* **Exact normalised text for boilerplate grouping.** Boilerplate is near-*verbatim*
  template text; an exact match on normalised text is a clean, defensible *lower bound*
  on boilerplate share. Near-identical (MinHash) span matching is a later, more
  expensive pass, and is not silently substituted for it.

Hashes are seeded/stable: ``h64`` uses blake2b, never Python's ``hash()`` (which is
salted per process), so a signature is reproducible across runs and machines.
"""

from __future__ import annotations

import hashlib
import heapq
import re
from collections import Counter
from collections.abc import Iterable, Iterator
from typing import TypeAlias

# A KMV sketch is the k smallest stable hashes of a shingle set, sorted ascending.
Sketch: TypeAlias = tuple[int, ...]

_ALNUM = re.compile(r"[^0-9a-z]+")
_WS = re.compile(r"\s+")


def h64(s: str) -> int:
    """A stable, seedless 64-bit hash of a string (blake2b, little-endian)."""
    return int.from_bytes(hashlib.blake2b(s.encode("utf-8"), digest_size=8).digest(), "little")


def normalize(text: str) -> str:
    """Lowercase, keep only ``[0-9a-z]`` runs, collapse whitespace.

    This is the comparison form: it erases case, punctuation, and table/pipe syntax so
    that two renderings of the same paragraph compare equal. It is *not* a reading form.
    """
    return _WS.sub(" ", _ALNUM.sub(" ", text.lower())).strip()


def words(text: str) -> list[str]:
    """The normalised word sequence of ``text`` (comparison form)."""
    return normalize(text).split()


def word_shingles(text: str, k: int = 10) -> Iterator[str]:
    """Yield the ``k``-word shingles of ``text`` (Broder ``w``-shingles).

    Each shingle is a space-joined string of ``k`` consecutive normalised words.
    A text with fewer than ``k`` words yields nothing (it cannot support a shingle).
    """
    ws = words(text)
    if len(ws) < k:
        return
    for i in range(len(ws) - k + 1):
        yield " ".join(ws[i : i + k])


def kmv_sketch(shingles: Iterable[str], k: int = 256) -> Sketch:
    """Bottom-``k`` MinHash sketch: the ``k`` smallest *distinct* hashes, ascending.

    One hash per shingle; a min-heap of size ``k`` keeps only the smallest. Deterministic
    because ``h64`` is. If the set has fewer than ``k`` distinct shingles the sketch is
    shorter than ``k`` — do not feed a short sketch to ``kmv_jaccard``.
    """
    distinct = set(h64(s) for s in shingles)
    return tuple(heapq.nsmallest(k, distinct))


def kmv_jaccard(sa: Sketch, sb: Sketch, k: int = 256) -> float:
    """Estimate Jaccard similarity from two bottom-``k`` sketches (``m/k``).

    ``sa`` and ``sb`` must each have ``k`` distinct hashes (their source sets are large
    enough). ``m`` is the number of the union's ``k`` smallest hashes that occur in both
    sketches; the estimate is ``m / k``.
    """
    if len(sa) < k or len(sb) < k:
        raise ValueError("kmv_jaccard needs full sketches (k hashes each)")
    union_top = sorted(set(sa) | set(sb))[:k]
    inter = set(sa) & set(sb)
    return sum(1 for x in union_top if x in inter) / k


def split_paragraphs(markdown: str, min_chars: int = 100) -> Iterator[str]:
    """Yield markdown blocks (blank-line separated) whose normalised form is long enough.

    Tables are one block (their rows are separated by single newlines), which is what we
    want: a boilerplate table should count as one reusable unit, not one unit per row.
    ``min_chars`` is applied to the *normalised* length so whitespace/pipes do not pad a
    short fragment into looking substantive.
    """
    for block in re.split(r"\n\s*\n", markdown):
        if len(normalize(block)) >= min_chars:
            yield block


def paragraph_hashes(markdown: str, min_chars: int = 100) -> set[int]:
    """Distinct normalised-paragraph hashes for one document (deduplicated within the doc)."""
    return {h64(normalize(p)) for p in split_paragraphs(markdown, min_chars)}


def paragraph_shingles(
    markdown: str, min_chars: int = 100, k: int = 10
) -> Iterator[tuple[int, int, tuple[int, ...]]]:
    """Yield ``(hash, n_words, sorted_shingle_hashes)`` per *distinct* paragraph.

    A paragraph's shingle set is its word-``k``-shingle hashes (small — a paragraph is
    tens of words, so the set is exact, not sketched). Distinctness is by the
    normalised-text hash (repeats within one document count once). Paragraphs with
    fewer than ``k`` words have no shingles and are skipped.
    """
    seen: set[int] = set()
    for block in split_paragraphs(markdown, min_chars):
        norm = normalize(block)
        h = h64(norm)
        if h in seen:
            continue
        seen.add(h)
        ws = norm.split()
        if len(ws) < k:
            continue
        shingles = {h64(" ".join(ws[i : i + k])) for i in range(len(ws) - k + 1)}
        if not shingles:
            continue
        yield h, len(ws), tuple(sorted(shingles))


def hash_freq(doc_hashes: dict[str, set[int]]) -> Counter[int]:
    """paragraph hash -> number of distinct documents that contain it."""
    freq: Counter[int] = Counter()
    for hs in doc_hashes.values():
        for h in hs:
            freq[h] += 1
    return freq


def boilerplate_counts(
    doc_hashes: dict[str, set[int]],
    freq: Counter[int],
    thresholds: Iterable[int] = (2, 10, 50),
) -> dict[int, dict[str, int]]:
    """``threshold -> doc_id -> number of boilerplate paragraphs``.

    A paragraph is boilerplate at threshold ``t`` if its hash occurs in at least ``t``
    distinct documents. Counts are per *document* and are the numerator for a share;
    the denominator is ``len(doc_hashes[doc_id])``.
    """
    out: dict[int, dict[str, int]] = {t: {} for t in thresholds}
    for doc_id, hs in doc_hashes.items():
        for t in thresholds:
            out[t][doc_id] = sum(1 for h in hs if freq[h] >= t)
    return out


def para_weight(spread: int, *, alpha: float = 0.3, min_docs: int = 10) -> float:
    """CPT down-weighting policy (R6) for a paragraph with document ``spread``.

    ``spread`` is the number of *distinct documents* a near-duplicate cluster touches
    (see ``scripts/14_boilerplate_minhash.py``). The policy is deliberately blunt and
    auditable:

    * ``spread <= 1``         -> ``1.0``   — unique to this filing: this is real content,
      the thing the model should learn.
    * ``spread >= min_docs``  -> ``alpha`` — a template block seen across many filings;
      down-weighted to a floor rather than dropped, so the model still sees the
      register, just far less often.
    * in between              -> linear in ``(spread - 1) / (min_docs - 1)``.

    The floor matters: dropping boilerplate entirely would leave the model unable to
    *reproduce* mandatory disclosure language, which P3 extraction still has to quote.
    """
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha must be in [0, 1]")
    if min_docs < 2:
        raise ValueError("min_docs must be >= 2")
    if spread >= min_docs:
        # Branch rather than rely on the arithmetic landing on alpha: 1.0 - (1.0 - 0.3)
        # is 0.30000000000000004, which would break `weight == alpha` downstream.
        return alpha
    if spread <= 1:
        return 1.0
    frac = (spread - 1) / (min_docs - 1)
    return 1.0 - (1.0 - alpha) * frac
