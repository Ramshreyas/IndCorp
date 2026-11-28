#!/usr/bin/env python3
"""P2 — text reuse: near-duplicate documents (D15) + boilerplate share (R5/R6).

    python scripts/13_reuse.py sketch --limit 200     # compute per-doc sketches (resumable)
    python scripts/13_reuse.py neardup                # near-duplicate doc pairs (Jaccard >= 0.7)
    python scripts/13_reuse.py boilerplate            # boilerplate share at thresholds

Reads `data/parsed/<doc_id>/document.md` (the P2 parser output) and the manifest (for
filing dates and the D15 temporal split). Writes per-doc caches under `data/reuse/`:

* `sketches/<doc_id>.json`  — bottom-k MinHash sketch (k=256) over 10-word shingles
* `paragraphs/<doc_id>.json` — distinct normalised-paragraph hashes (min_chars=100)

Both are cheap to recompute (markdown-read bound) and are skipped when present, so the
`sketch` command is resumable after an interruption. A near-duplicate *document* is a
pair whose estimated Jaccard >= 0.7 (D15); a *boilerplate* paragraph is one whose hash
appears in at least `t` distinct documents, reported at several thresholds.
"""

from __future__ import annotations

import json
import os
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.ingest.manifest import Manifest
from indcorp.ingest.shingle import (
    boilerplate_counts,
    hash_freq,
    kmv_sketch,
    paragraph_hashes,
    word_shingles,
)

app = typer.Typer(add_completion=False, help=__doc__, no_args_is_help=True)
console = Console()

K = 256  # bottom-k sketch size (D15: MinHash; k large enough to estimate 0.7 cleanly)
NEAR_DUP_THRESHOLD = 0.7
BOILERPLATE_THRESHOLDS = (2, 10, 50, 100)
PARA_MIN_CHARS = 100

TRAIN_END = date(2023, 12, 31)
DEV_END = date(2024, 6, 30)
TEST_END = date(2025, 12, 31)


def _doc_ids(parsed_dir: Path) -> list[str]:
    return sorted(p.name for p in parsed_dir.iterdir() if (p / "document.md").exists())


def _load_dates(manifest_path: Path) -> dict[str, date]:
    m = Manifest.load(manifest_path)
    return {r.doc_id: r.filing_date for r in m if r.filing_date is not None}


def split_bucket(d: date | None) -> str:
    """D15 temporal split: train <= 2023-12-31, dev = 2024 H1, test = H2-2024..2025."""
    if d is None:
        return "undated"
    if d <= TRAIN_END:
        return "train"
    if d <= DEV_END:
        return "dev"
    if d <= TEST_END:
        return "test"
    return "out-of-window"


def _atomic_write_json(obj: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj))
    os.replace(tmp, path)


# -- sketch ------------------------------------------------------------------


@app.command()
def sketch(
    parsed_dir: Path = typer.Option(Path("data/parsed"), "--parsed-dir"),
    reuse_dir: Path = typer.Option(Path("data/reuse"), "--reuse-dir"),
    limit: int = typer.Option(0, "--limit", help="Max docs; 0 = all."),
) -> None:
    """Compute per-doc KMV sketches + paragraph hashes (resumable, atomic)."""
    doc_ids = _doc_ids(parsed_dir)
    if limit:
        doc_ids = doc_ids[:limit]
    sketches_dir = reuse_dir / "sketches"
    paras_dir = reuse_dir / "paragraphs"
    done = new = 0
    t0 = time.time()
    for doc_id in doc_ids:
        sk_path = sketches_dir / f"{doc_id}.json"
        pa_path = paras_dir / f"{doc_id}.json"
        if sk_path.exists() and pa_path.exists():
            done += 1
            continue
        md = (parsed_dir / doc_id / "document.md").read_text()
        sk = kmv_sketch(word_shingles(md, k=10), k=K)
        hs = sorted(paragraph_hashes(md, min_chars=PARA_MIN_CHARS))
        _atomic_write_json({"doc_id": doc_id, "k": K, "sketch": list(sk)}, sk_path)
        _atomic_write_json({"doc_id": doc_id, "hashes": hs}, pa_path)
        new += 1
    console.print(
        f"sketch: {new} computed, {done} already present, {len(doc_ids)} total in {time.time() - t0:.1f}s"
    )


# -- near-duplicate documents ------------------------------------------------


@app.command()
def neardup(
    reuse_dir: Path = typer.Option(Path("data/reuse"), "--reuse-dir"),
    manifest_path: Path = typer.Option(Path("data/manifest.jsonl"), "--manifest"),
    threshold: float = typer.Option(NEAR_DUP_THRESHOLD, "--threshold"),
) -> None:
    """Find near-duplicate document pairs (estimated Jaccard >= threshold)."""
    sketches: dict[str, tuple[int, ...]] = {}
    for f in sorted((reuse_dir / "sketches").glob("*.json")):
        obj = json.loads(f.read_text())
        if len(obj["sketch"]) == K:
            sketches[obj["doc_id"]] = tuple(obj["sketch"])
    dates = _load_dates(manifest_path)

    ids = sorted(sketches)
    sets = {i: set(sketches[i]) for i in ids}  # precompute, avoid rebuilding per pair
    all_pairs = _all_pairs(ids, sets)
    pairs = [(a, b, est) for a, b, est in all_pairs if est >= threshold]
    close = [(a, b, est) for a, b, est in all_pairs if est < threshold][:10]

    console.print(f"near-duplicate pairs (Jaccard >= {threshold}): {len(pairs)}")
    cross = 0
    for a, b, est in pairs:
        ba, bb = split_bucket(dates.get(a)), split_bucket(dates.get(b))
        flag = "  <-- CROSS-SPLIT" if ba != bb else ""
        if ba != bb:
            cross += 1
        console.print(f"  {est:.3f}  {ba}/{bb}  {a}  <->  {b}{flag}")
    console.print(f"cross-split pairs: {cross} / {len(pairs)}")

    # Show the closest non-duplicate pairs too, to see the distribution's tail.
    console.print("\nclosest pairs overall (top 10 below threshold):")
    for a, b, est in close:
        console.print(f"  {est:.3f}  {split_bucket(dates.get(a))}/{split_bucket(dates.get(b))}  {a}  <->  {b}")


def _all_pairs(ids: list[str], sets: dict[str, set[int]]) -> list[tuple[str, str, float]]:
    out: list[tuple[str, str, float]] = []
    for x in range(len(ids)):
        for y in range(x + 1, len(ids)):
            a, b = ids[x], ids[y]
            sa, sb = sets[a], sets[b]
            union_top = sorted(sa | sb)[:K]
            m = sum(1 for v in union_top if v in sa and v in sb)
            out.append((a, b, m / K))
    out.sort(key=lambda p: -p[2])
    return out


# -- boilerplate share -------------------------------------------------------


@app.command()
def boilerplate(
    reuse_dir: Path = typer.Option(Path("data/reuse"), "--reuse-dir"),
    thresholds: str = typer.Option(",".join(map(str, BOILERPLATE_THRESHOLDS)), "--thresholds"),
    top: int = typer.Option(30, "--top", help="Show the top-N most shared paragraph hashes."),
) -> None:
    """Report boilerplate share: what fraction of a doc's paragraphs recur across docs."""
    ts = tuple(int(x) for x in thresholds.split(",") if x.strip())
    doc_hashes: dict[str, set[int]] = {}
    for f in sorted((reuse_dir / "paragraphs").glob("*.json")):
        obj = json.loads(f.read_text())
        doc_hashes[obj["doc_id"]] = set(obj["hashes"])

    freq = hash_freq(doc_hashes)
    counts = boilerplate_counts(doc_hashes, freq, ts)

    console.print(f"docs: {len(doc_hashes)}; distinct paragraphs: {sum(len(h) for h in doc_hashes.values())}")
    console.print("\nparagraph frequency histogram (hash -> distinct docs):")
    hist = Counter(freq.values())
    for n in sorted(hist):
        if n <= 1 or n in (2, 3, 4, 5, 10, 20, 50, 100, 200, 500):
            console.print(f"  in {n:>4} docs: {hist[n]:>7} paragraphs")

    console.print("\nboilerplate share per doc (mean / median):")
    for t in ts:
        shares = [
            counts[t][d] / len(doc_hashes[d]) for d in doc_hashes if doc_hashes[d]
        ]
        if not shares:
            continue
        mean = sum(shares) / len(shares)
        med = _median(shares)
        console.print(f"  threshold >= {t:>3} docs: mean {mean*100:5.1f}%  median {med*100:5.1f}%")

    console.print(f"\ntop {top} most-shared paragraph hashes:")
    for h, n in freq.most_common(top):
        console.print(f"  {n:>4} docs  {h}")

    report = {
        "docs": len(doc_hashes),
        "distinct_paragraphs": sum(len(h) for h in doc_hashes.values()),
        "histogram": {str(k): v for k, v in sorted(hist.items())},
        "share": {
            str(t): {
                "mean": (sum(counts[t][d] / len(doc_hashes[d]) for d in doc_hashes if doc_hashes[d])
                         / max(1, sum(1 for d in doc_hashes if doc_hashes[d]))),
                "median": _median(
                    [counts[t][d] / len(doc_hashes[d]) for d in doc_hashes if doc_hashes[d]]
                ),
            }
            for t in ts
        },
    }
    out = reuse_dir / "boilerplate_report.json"
    _atomic_write_json(report, out)
    console.print(f"\nwrote {out}")


def _median(xs: list[float]) -> float:
    if not xs:
        return 0.0
    xs = sorted(xs)
    n = len(xs)
    if n % 2:
        return xs[n // 2]
    return (xs[n // 2 - 1] + xs[n // 2]) / 2


if __name__ == "__main__":
    app()
