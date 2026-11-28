#!/usr/bin/env python3
"""P2 — near-identical boilerplate: MinHash/shingle clustering of paragraphs (R6).

    python scripts/14_boilerplate_minhash.py sig      --limit 200   # per-doc caches (resumable)
    python scripts/14_boilerplate_minhash.py report    # cluster + boilerplate share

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
    doc_ids, chunks = _load_all(reuse_dir)
    N_docs = len(doc_ids)

    # Build global arrays (paragraph -> shingle set).
    counts = [int(chunks[d]["off"].shape[0]) - 1 for d in doc_ids]
    N = sum(counts)
    off = np.zeros(N + 1, dtype=np.uint64)
    flat_parts = []
    nwords = np.zeros(N, dtype=np.uint32)
    para_doc = np.zeros(N, dtype=np.uint32)
    base = 0
    running = 0  # cumulative shingle count across preceding docs
    for di, d in enumerate(doc_ids):
        c = chunks[d]
        M = counts[di]
        local_off = c["off"]
        off[base : base + M + 1] = local_off + running
        flat_parts.append(c["flat"])
        nwords[base : base + M] = c["nwords"]
        para_doc[base : base + M] = di
        base += M
        running += c["flat"].size
    flat = np.concatenate(flat_parts)
    console.print(f"docs={N_docs} paragraphs={N} shingles={flat.size}")

    # Anchor LSH: (anchor, para) pairs.
    m = anchors
    anchor_vals = np.empty(N * m, dtype=np.uint64)
    para_ids = np.empty(N * m, dtype=np.uint32)
    idx = 0
    for i in range(N):
        s, e = off[i], off[i + 1]
        take = min(m, e - s)
        anchor_vals[idx : idx + take] = flat[s : s + take]
        para_ids[idx : idx + take] = i
        idx += take
    anchor_vals, para_ids = anchor_vals[:idx], para_ids[:idx]
    order = np.argsort(anchor_vals, kind="stable")
    anchor_vals = anchor_vals[order]
    para_ids = para_ids[order]
    console.print(f"anchor instances={idx}")

    # Union-find over paragraphs.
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
        sa = flat[off[a] : off[a + 1]]
        sb = flat[off[b] : off[b + 1]]
        inter = np.intersect1d(sa, sb, assume_unique=True).size
        denom = sa.size + sb.size - inter
        return inter / denom if denom else 0.0

    # Runs of equal anchors -> candidate pairs (different docs) -> confirm + union.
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
        run = para_ids[lo:hi]  # sorted by para_id (stable sort, insertion order)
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
        f"confirmed near-dup unions={confirmed} (mode={'pairwise' if pairwise else 'representative'}) "
        f"in {time.time() - t0:.1f}s"
    )

    # Component doc-spread.
    roots = np.array([find(i) for i in range(N)], dtype=np.int64)
    _, inv = np.unique(roots, return_inverse=True)  # para -> component index
    C = inv.max() + 1 if N else 0
    pair_key = inv.astype(np.int64) * (N_docs + 1) + para_doc
    uniq = np.unique(pair_key)
    comp_of_uniq = uniq // (N_docs + 1)
    comp_doc_count = np.bincount(comp_of_uniq, minlength=C)
    para_spread = comp_doc_count[inv]  # per paragraph, distinct docs in its component

    # Boilerplate share per doc (paragraph- and token-weighted).
    per_doc_total_paras = np.bincount(para_doc, minlength=N_docs)
    per_doc_total_words = np.bincount(para_doc, weights=nwords, minlength=N_docs)

    results = {}
    for t in spreads:
        is_bp = para_spread >= t
        bp_paras = np.bincount(para_doc, weights=is_bp.astype(np.int64), minlength=N_docs)
        bp_words = np.bincount(para_doc, weights=(is_bp * nwords).astype(np.int64), minlength=N_docs)
        results[t] = {
            "para_share": bp_paras / np.maximum(per_doc_total_paras, 1),
            "word_share": bp_words / np.maximum(per_doc_total_words, 1),
        }

    console.print(f"\nnear-identical boilerplate share (Jaccard >= {threshold}):")
    for t in spreads:
        para_share = np.average(results[t]["para_share"])
        word_share = np.average(results[t]["word_share"])
        console.print(
            f"  spread >= {t:>3} docs: paragraph share {para_share*100:5.1f}%   "
            f"word-weighted share {word_share*100:5.1f}%"
        )

    out = {
        "docs": N_docs,
        "paragraphs": N,
        "shingles": int(flat.size),
        "threshold": threshold,
        "anchors": anchors,
        "confirmed_unions": confirmed,
        "components": int(C),
        "share": {
            str(t): {
                "para_share_mean": float(np.average(results[t]["para_share"])),
                "word_share_mean": float(np.average(results[t]["word_share"])),
            }
            for t in spreads
        },
    }
    outp = reuse_dir / "boilerplate_minhash_report.json"
    outp.write_text(json.dumps(out, indent=2))
    console.print(f"\nwrote {outp}")


if __name__ == "__main__":
    app()
