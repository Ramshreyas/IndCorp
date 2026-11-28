#!/usr/bin/env python3
"""P2 — near-identical boilerplate: MinHash/shingle clustering of paragraphs (R6).

    python scripts/14_boilerplate_minhash.py sig      --limit 200   # per-doc caches (resumable)
    python scripts/14_boilerplate_minhash.py report    # cluster + boilerplate share
    python scripts/14_boilerplate_minhash.py weights   # R6 down-weighting artifact

The exact-match pass (`scripts/13_reuse.py boilerplate`) only sees byte-identical
paragraphs (28.8% at >=2-doc recurrence). Templated text — the same paragraph with an
issuer name, number or date substituted — compares *near*-identical, and that is what
this pass measures. Each paragraph is fingerprinted by its set of 10-word shingles; two
paragraphs are "the same template" when their shingle-set Jaccard is >= ``threshold``
(0.7, matching D15).

Method:
* **Per-doc caches** (`data/reuse/parasigs/<doc_id>.npz`): for each distinct paragraph,
  its exact-text hash, word count, and sorted shingle hashes (CSR-style offsets).
* **Anchor LSH**: the ``m`` smallest shingles of a paragraph are its anchors. Near-dups
  share ~70% of shingles, so they share an anchor with probability ~1 - 0.3**m. Buckets
  are runs of equal anchors; candidate pairs within a bucket are confirmed by *exact*
  Jaccard and unioned (union-find). A component is "boilerplate" at spread ``t`` if it
  touches >= ``t`` distinct documents.
"""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.shingle import paragraph_shingles

app = typer.Typer(add_completion=False, help=__doc__, no_args_is_help=True)
console = Console()

ANCHORS = 8  # m smallest shingles per paragraph; recall ~1 - 0.3**8 = 99.98% at J=0.7
THRESHOLD = 0.7
SPREAD_THRESHOLDS = (2, 10, 50)
PARA_MIN_CHARS = 100


def _doc_ids(parsed_dir: Path) -> list[str]:
    return sorted(p.name for p in parsed_dir.iterdir() if (p / "document.md").exists())


# -- sig ---------------------------------------------------------------------


@app.command()
def sig(
    parsed_dir: Path = typer.Option(Path("data/parsed"), "--parsed-dir"),
    reuse_dir: Path = typer.Option(Path("data/reuse"), "--reuse-dir"),
    limit: int = typer.Option(0, "--limit", help="Max docs; 0 = all."),
) -> None:
    """Compute per-doc paragraph shingle caches (.npz), resumable."""
    out_dir = reuse_dir / "parasigs"
    out_dir.mkdir(parents=True, exist_ok=True)
    doc_ids = _doc_ids(parsed_dir)
    if limit:
        doc_ids = doc_ids[:limit]
    done = new = skipped = 0
    total_paras = 0
    t0 = time.time()
    for doc_id in doc_ids:
        path = out_dir / f"{doc_id}.npz"
        if path.exists():
            done += 1
            continue
        md = (parsed_dir / doc_id / "document.md").read_text()
        hs, nws, shingles = [], [], []
        for h, nwords, sh in paragraph_shingles(md, min_chars=PARA_MIN_CHARS):
            hs.append(h)
            nws.append(nwords)
            shingles.append(sh)
        M = len(hs)
        if M == 0:
            skipped += 1
            continue
        off = np.zeros(M + 1, dtype=np.uint64)
        off[1:] = np.cumsum([len(s) for s in shingles])
        flat = np.concatenate([np.asarray(s, dtype=np.uint64) for s in shingles])
        np.savez(
            path,
            h=np.asarray(hs, dtype=np.uint64),
            nwords=np.asarray(nws, dtype=np.uint32),
            off=off,
            flat=flat,
        )
        total_paras += M
        new += 1
    console.print(
        f"sig: {new} computed, {done} already present, {skipped} no-paragraph docs, "
        f"{total_paras} paragraphs (new) in {time.time() - t0:.1f}s"
    )


# -- report ------------------------------------------------------------------


def _load_all(reuse_dir: Path) -> tuple[list[str], dict]:
    doc_ids: list[str] = []
    chunks: dict[str, dict] = {}
    for f in sorted((reuse_dir / "parasigs").glob("*.npz")):
        obj = np.load(f)
        doc_id = f.stem
        doc_ids.append(doc_id)
        chunks[doc_id] = {k: obj[k] for k in ("h", "nwords", "off", "flat")}
    return doc_ids, chunks


# -- clustering (shared by report + weights) --------------------------------


@dataclass
class Cluster:
    """Result of clustering all paragraphs by near-identical shingle sets."""

    doc_ids: list[str]
    para_doc: np.ndarray  # paragraph -> doc index
    para_h: np.ndarray  # paragraph -> normalised-text hash (stable key)
    nwords: np.ndarray  # paragraph -> word count
    para_spread: np.ndarray  # paragraph -> distinct docs its component touches
    para_comp: np.ndarray  # paragraph -> component id (a template cluster)
    confirmed: int
    components: int
    n_shingles: int

    @property
    def n_paragraphs(self) -> int:
        return int(self.para_doc.size)

    def para_share(self, min_docs: int) -> np.ndarray:
        """Per doc: fraction of its paragraphs recurring across >= min_docs docs."""
        is_bp = (self.para_spread >= min_docs).astype(np.int64)
        per_doc = np.bincount(self.para_doc, minlength=len(self.doc_ids))
        bp = np.bincount(self.para_doc, weights=is_bp, minlength=len(self.doc_ids))
        return bp / np.maximum(per_doc, 1)

    def word_share(self, min_docs: int) -> np.ndarray:
        """Per doc: fraction of its words inside paragraphs recurring across >= min_docs."""
        is_bp = (self.para_spread >= min_docs).astype(np.int64)
        total = np.bincount(self.para_doc, weights=self.nwords, minlength=len(self.doc_ids))
        bp = np.bincount(
            self.para_doc, weights=is_bp * self.nwords, minlength=len(self.doc_ids)
        )
        return bp / np.maximum(total, 1)

    def doc_weight(self, alpha: float, min_docs: int) -> np.ndarray:
        """Per doc: token-weighted mean paragraph weight in [alpha, 1].

        A paragraph recurring across ``min_docs`` or more distinct documents gets
        ``alpha``; a unique paragraph gets 1.0; between the two the weight falls
        linearly in log-free fashion on ``(spread - 1) / (min_docs - 1)``.
        """
        w = para_weights(self.para_spread, alpha=alpha, min_docs=min_docs)
        total = np.bincount(self.para_doc, weights=self.nwords, minlength=len(self.doc_ids))
        num = np.bincount(
            self.para_doc, weights=w * self.nwords, minlength=len(self.doc_ids)
        )
        return num / np.maximum(total, 1)


def para_weights(para_spread: np.ndarray, *, alpha: float, min_docs: int) -> np.ndarray:
    """Vectorised ``shingle.para_weight`` over a spread array.

    Mirrors the scalar policy in ``indcorp.ingest.shingle.para_weight`` (which is the
    tested contract); kept separate only to stay vectorised over 3.6M paragraphs.
    """
    if not 0.0 <= alpha <= 1.0:
        raise ValueError("alpha must be in [0, 1]")
    if min_docs < 2:
        raise ValueError("min_docs must be >= 2")
    frac = np.clip((para_spread - 1) / (min_docs - 1), 0.0, 1.0)
    return 1.0 - (1.0 - alpha) * frac


def _cluster(
    reuse_dir: Path, *, threshold: float, anchors: int, pairwise: bool = False
) -> Cluster:
    """Load per-doc shingle caches, cluster near-identical paragraphs, return spread."""
    doc_ids, chunks = _load_all(reuse_dir)
    N_docs = len(doc_ids)

    counts = [int(chunks[d]["off"].shape[0]) - 1 for d in doc_ids]
    N = sum(counts)
    off = np.zeros(N + 1, dtype=np.uint64)
    flat_parts = []
    nwords = np.zeros(N, dtype=np.uint32)
    para_doc = np.zeros(N, dtype=np.uint32)
    para_h = np.zeros(N, dtype=np.uint64)
    base = 0
    running = 0  # cumulative shingle count across preceding docs
    for di, d in enumerate(doc_ids):
        c = chunks[d]
        M = counts[di]
        off[base : base + M + 1] = c["off"] + running
        flat_parts.append(c["flat"])
        nwords[base : base + M] = c["nwords"]
        para_h[base : base + M] = c["h"]
        para_doc[base : base + M] = di
        base += M
        running += c["flat"].size
    flat = np.concatenate(flat_parts) if flat_parts else np.empty(0, dtype=np.uint64)
    # offsets must be monotonic; a broken cumulative sum silently mis-reads shingles.
    assert N == 0 or bool(np.all(off[1:] >= off[:-1])), "paragraph offsets not monotonic"
    assert int(off[-1]) == int(flat.size), "offset tail != shingle count"
    console.print(f"docs={N_docs} paragraphs={N} shingles={flat.size}")

    # Anchor LSH: the ``m`` smallest shingle hashes of each paragraph.
    m = anchors
    anchor_vals = np.empty(N * m, dtype=np.uint64)
    para_ids = np.empty(N * m, dtype=np.uint32)
    idx = 0
    for i in range(N):
        s, e = int(off[i]), int(off[i + 1])
        take = min(m, e - s)
        anchor_vals[idx : idx + take] = flat[s : s + take]
        para_ids[idx : idx + take] = i
        idx += take
    anchor_vals, para_ids = anchor_vals[:idx], para_ids[:idx]
    order = np.argsort(anchor_vals, kind="stable")
    anchor_vals = anchor_vals[order]
    para_ids = para_ids[order]
    console.print(f"anchor instances={idx}")

    parent = np.arange(N, dtype=np.int64)

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    def jaccard(a: int, b: int) -> float:
        sa = flat[int(off[a]) : int(off[a + 1])]
        sb = flat[int(off[b]) : int(off[b + 1])]
        inter = np.intersect1d(sa, sb, assume_unique=True).size
        denom = sa.size + sb.size - inter
        return inter / denom if denom else 0.0

    if idx:
        change = np.flatnonzero(anchor_vals[1:] != anchor_vals[:-1]) + 1
        run_starts = np.concatenate(([0], change))
        run_ends = np.concatenate((change, [idx]))
    else:
        run_starts, run_ends = np.array([], dtype=np.int64), np.array([], dtype=np.int64)

    confirmed = 0
    t0 = time.time()
    for lo, hi in zip(run_starts, run_ends, strict=True):
        lo, hi = int(lo), int(hi)
        size = hi - lo
        if size < 2:
            continue
        run = para_ids[lo:hi]
        if pairwise:
            for a in range(size - 1):
                pi = int(run[a])
                di = int(para_doc[pi])
                for b in range(a + 1, size):
                    pj = int(run[b])
                    if para_doc[pj] == di:
                        continue
                    if jaccard(pi, pj) >= threshold:
                        union(pi, pj)
                        confirmed += 1
        else:
            rep = int(run[0])
            rep_doc = int(para_doc[rep])
            for j in range(1, size):
                pj = int(run[j])
                if para_doc[pj] == rep_doc:
                    continue
                if jaccard(rep, pj) >= threshold:
                    union(rep, pj)
                    confirmed += 1
    console.print(
        f"confirmed near-dup unions={confirmed} "
        f"(mode={'pairwise' if pairwise else 'representative'}) in {time.time() - t0:.1f}s"
    )

    roots = np.array([find(i) for i in range(N)], dtype=np.int64)
    _, inv = np.unique(roots, return_inverse=True)
    C = int(inv.max()) + 1 if N else 0
    pair_key = inv.astype(np.int64) * (N_docs + 1) + para_doc
    uniq = np.unique(pair_key)
    comp_doc_count = np.bincount(uniq // (N_docs + 1), minlength=C)
    para_spread = comp_doc_count[inv]

    return Cluster(
        doc_ids=doc_ids,
        para_doc=para_doc,
        para_h=para_h,
        nwords=nwords,
        para_spread=para_spread,
        para_comp=inv.astype(np.int64),
        confirmed=confirmed,
        components=C,
        n_shingles=int(flat.size),
    )


def exposure_stats(cl: Cluster, *, min_docs: int, top: int = 10) -> dict:
    """Total token exposure of the largest template clusters.

    This is the number that answers "does R6 actually work?". A per-occurrence weight
    floor reduces *how much* a template contributes per sighting but does not cap how
    many times it is sighted: a block in 1,130 documents at weight 0.3 is still seen
    ~339 times. ``exposure_tokens`` sums ``nwords`` across every occurrence in the
    cluster, which is what CPT actually spends on that template.
    """
    tok = np.bincount(cl.para_comp, weights=cl.nwords, minlength=cl.components)
    cnt = np.bincount(cl.para_comp, minlength=cl.components)
    big = np.flatnonzero((cnt > 1) & (tok > 0))
    if big.size == 0:
        return {"clusters": [], "total_boilerplate_tokens": 0}
    order = big[np.argsort(-tok[big])][:top]
    spread_by_comp = np.zeros(cl.components, dtype=np.int64)
    np.maximum.at(spread_by_comp, cl.para_comp, cl.para_spread)
    clusters = [
        {
            "component": int(c),
            "occurrences": int(cnt[c]),
            "distinct_docs": int(spread_by_comp[c]),
            "exposure_tokens": int(tok[c]),
            "exposure_at_weight_0.3": int(tok[c] * 0.3),
        }
        for c in order
        if spread_by_comp[c] >= min_docs
    ]
    bp_comps = np.flatnonzero(spread_by_comp >= min_docs)
    return {
        "clusters": clusters,
        "total_boilerplate_tokens": int(tok[bp_comps].sum()),
        "total_tokens": int(cl.nwords.sum()),
        "max_template_occurrences": int(cnt[order[0]]),
        "max_template_exposure_tokens": int(tok[order[0]]),
    }


@app.command()
def report(
    reuse_dir: Path = typer.Option(Path("data/reuse"), "--reuse-dir"),
    threshold: float = typer.Option(THRESHOLD, "--threshold"),
    anchors: int = typer.Option(ANCHORS, "--anchors"),
    spread: str = typer.Option(",".join(map(str, SPREAD_THRESHOLDS)), "--spread"),
    pairwise: bool = typer.Option(False, "--pairwise", help="Exact O(k^2) within buckets (slow, for validation)."),
) -> None:
    """Cluster near-identical paragraphs (anchor LSH + union-find) and report share.

    Default is *representative* union: within each anchor bucket, every paragraph is
    confirmed against the bucket's first paragraph only (O(k) per bucket). A paragraph
    appears in up to ``--anchors`` buckets, so it is tested against up to ``--anchors``
    representatives — an approximation that under-connects in theory but keeps a full-
    corpus run to minutes. ``--pairwise`` confirms every pair in each bucket (exact, but
    ~640M confirmations at full corpus — use only on a subsample).
    """
    spreads = tuple(int(x) for x in spread.split(",") if x.strip())
    cl = _cluster(reuse_dir, threshold=threshold, anchors=anchors, pairwise=pairwise)
    N_docs = len(cl.doc_ids)

    console.print(f"\nnear-identical boilerplate share (Jaccard >= {threshold}):")
    for t in spreads:
        console.print(
            f"  spread >= {t:>3} docs: paragraph share {np.average(cl.para_share(t))*100:5.1f}%   "
            f"word-weighted share {np.average(cl.word_share(t))*100:5.1f}%"
        )

    out = {
        "docs": N_docs,
        "paragraphs": cl.n_paragraphs,
        "shingles": cl.n_shingles,
        "threshold": threshold,
        "anchors": anchors,
        "confirmed_unions": cl.confirmed,
        "components": cl.components,
        "share": {
            str(t): {
                "para_share_mean": float(np.average(cl.para_share(t))),
                "word_share_mean": float(np.average(cl.word_share(t))),
            }
            for t in spreads
        },
    }
    outp = reuse_dir / "boilerplate_minhash_report.json"
    outp.write_text(json.dumps(out, indent=2))
    console.print(f"\nwrote {outp}")


# -- weights (R6 down-weighting artifact for CPT) ----------------------------


@app.command()
def weights(
    reuse_dir: Path = typer.Option(Path("data/reuse"), "--reuse-dir"),
    out_dir: Path = typer.Option(Path("data/reuse/weights"), "--out-dir"),
    threshold: float = typer.Option(THRESHOLD, "--threshold"),
    min_docs: int = typer.Option(10, "--min-docs", help="Spread at or above which a paragraph is fully down-weighted."),
    alpha: float = typer.Option(0.3, "--alpha", help="Floor weight for boilerplate paragraphs (0 = drop, 1 = no-op)."),
    anchors: int = typer.Option(ANCHORS, "--anchors"),
) -> None:
    """Emit per-document and per-paragraph CPT down-weighting weights (R6).

    A paragraph's weight is 1.0 if it is unique in the corpus, ``alpha`` if it recurs
    across ``--min-docs`` or more documents, and linear in between (``para_weights``).

    Writes:
    * ``data/reuse/doc_weight.json`` — doc_id -> token-weighted mean weight, plus the
      paragraph/word share that was down-weighted (the audit trail).
    * ``<out_dir>/<doc_id>.npz`` — per-paragraph ``h`` (uint64 normalised-text hash),
      ``nwords``, ``spread`` and ``weight`` (float32). Keyed by paragraph hash so a
      later tokeniser/citation builder can rejoin on normalised text without depending
      on our parse order.
    """
    cl = _cluster(reuse_dir, threshold=threshold, anchors=anchors)
    w = para_weights(cl.para_spread, alpha=alpha, min_docs=min_docs)
    doc_w = cl.doc_weight(alpha=alpha, min_docs=min_docs)
    para_share = cl.para_share(min_docs)
    word_share = cl.word_share(min_docs)

    out_dir.mkdir(parents=True, exist_ok=True)
    order = np.argsort(cl.para_doc, kind="stable")
    starts = np.searchsorted(cl.para_doc[order], np.arange(len(cl.doc_ids) + 1))
    for di, doc_id in enumerate(cl.doc_ids):
        sl = order[starts[di] : starts[di + 1]]
        np.savez(
            out_dir / f"{doc_id}.npz",
            h=cl.para_h[sl],
            nwords=cl.nwords[sl],
            spread=cl.para_spread[sl].astype(np.uint32),
            weight=w[sl].astype(np.float32),
        )

    summary = {
        "threshold": threshold,
        "min_docs": min_docs,
        "alpha": alpha,
        "docs": len(cl.doc_ids),
        "paragraphs": cl.n_paragraphs,
        "mean_doc_weight": float(np.average(doc_w)),
        "median_doc_weight": float(np.median(doc_w)),
        "mean_downweighted_para_share": float(np.average(para_share)),
        "mean_downweighted_word_share": float(np.average(word_share)),
        "effective_token_fraction": float(np.average(doc_w)),
        "exposure": exposure_stats(cl, min_docs=min_docs),
        "doc_weight": {d: float(doc_w[i]) for i, d in enumerate(cl.doc_ids)},
    }
    (reuse_dir / "doc_weight.json").write_text(json.dumps(summary, indent=2))

    exp = summary["exposure"]
    console.print(
        f"\nR6 down-weighting: J>={threshold}, spread>={min_docs} docs -> weight {alpha}\n"
        f"  paragraphs fully down-weighted: {summary['mean_downweighted_para_share']*100:.1f}% "
        f"({summary['mean_downweighted_word_share']*100:.1f}% of words)\n"
        f"  mean doc weight: {summary['mean_doc_weight']:.4f} "
        f"(median {summary['median_doc_weight']:.4f})\n"
    )
    if exp["clusters"]:
        console.print(
            f"  largest template: {exp['max_template_occurrences']} occurrences, "
            f"{exp['max_template_exposure_tokens']:,} tokens "
            f"({exp['max_template_exposure_tokens']*alpha:,.0f} after x{alpha})\n"
            f"  boilerplate tokens: {exp['total_boilerplate_tokens']:,} of "
            f"{exp['total_tokens']:,} ({exp['total_boilerplate_tokens']/max(exp['total_tokens'],1)*100:.1f}%)\n"
            "  top templates by exposure:"
        )
        for c in exp["clusters"][:5]:
            console.print(
                f"    {c['distinct_docs']:>5} docs  {c['occurrences']:>6} occ  "
                f"{c['exposure_tokens']:>9,} tok  -> {c['exposure_at_weight_0.3']:>9,} tok"
            )
    console.print(f"\nwrote {reuse_dir / 'doc_weight.json'} and {out_dir}/<doc_id>.npz")


if __name__ == "__main__":
    app()
