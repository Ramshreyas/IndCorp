"""Re-cluster existing gate verdicts with CONCEPT matching instead of text similarity.

Motivation: the gate's convergence filter used difflib ratio >= 0.55 on the finding text. Measured,
that penalises models that word a finding differently — gpt-6.2-astra produced 48.8% of gate-3
findings but appeared in only 10/18 candidates, and its verdicts DO name the same substances.

This script does not change any threshold. It re-clusters the SAME verdicts under a concept measure
(Jaccard overlap of content tokens) and reports what changes, so the difference is visible before
any protocol decision.
"""

from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

STOP = set(
    """a an the of and or to in for by with on as at is are be been being that this these those it its
    which who whom whose from into than then there their they them we our us not no any all each
    other others such per if when where how what also may can could would should must has have had
    do does did more most less least one two three four five six seven eight nine ten value values
    field fields schema document section filing company""".split()
)


def tokens(text: str) -> set[str]:
    words = re.findall(r"[a-z][a-z0-9]+", (text or "").lower())
    return {w for w in words if w not in STOP and len(w) > 3}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load(verdicts_path: Path) -> list[dict]:
    rows = [json.loads(line) for line in verdicts_path.open() if line.strip()]
    return [r for r in rows if r.get("ok")]


def clusters_for(rows: list[dict], sim) -> dict[tuple[str, str], list[dict]]:
    by_cell: dict[tuple[str, str], list[tuple[str, str]]] = collections.defaultdict(list)
    for r in rows:
        try:
            obj = json.loads(r["raw"])
        except Exception:
            continue
        for f in (obj.get("unrepresentable_disclosures") or []) + (
            obj.get("unsupported_fields") or []
        ):
            if not isinstance(f, dict):
                continue
            text = f.get("disclosure") or f.get("field_path") or ""
            by_cell[(r["doc_id"], r["kind"])].append((r["model"].split("/")[-1], text))

    out: dict[tuple[str, str], list[dict]] = {}
    for cell, items in by_cell.items():
        cs: list[dict] = []
        for model, text in items:
            tk = tokens(text)
            for c in cs:
                if jaccard(tk, c["tok"]) >= sim:
                    c["models"].add(model)
                    c["texts"].append(text)
                    break
            else:
                cs.append({"models": {model}, "texts": [text], "tok": tk})
        out[cell] = cs
    return out


def summarise(label: str, cl: dict, min_fam: int = 4) -> tuple[collections.Counter, list[dict]]:
    sizes = collections.Counter()
    cands = []
    for (doc, kind), cs in cl.items():
        for c in cs:
            n = len(c["models"])
            sizes[n] += 1
            if n >= min_fam:
                cands.append(
                    {
                        "doc_id": doc,
                        "section": kind,
                        "n_families": n,
                        "models": sorted(c["models"]),
                        "disclosure": c["texts"][0][:300],
                    }
                )
    print(f"\n{label}: {len(cands)} candidates at >={min_fam}/5")
    for k in sorted(sizes):
        print(f"  {k} famil{'y' if k == 1 else 'ies'}: {sizes[k]:5d} clusters")
    return sizes, cands


def main() -> int:
    run = sys.argv[1] if len(sys.argv) > 1 else "runs/20261129T190419Z-gate"
    base = Path(run)

    # baseline: reproduce the shipped text-similarity result
    import difflib

    def text_sim(a: str, b: str) -> float:
        norm = lambda s: " ".join(re.sub(r"[^a-z0-9 ]", " ", (s or "").lower()).split())  # noqa: E731
        return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()

    rows = load(base / "verdicts.jsonl")

    # text baseline
    by_cell = collections.defaultdict(list)
    for r in rows:
        try:
            obj = json.loads(r["raw"])
        except Exception:
            continue
        for f in (obj.get("unrepresentable_disclosures") or []) + (
            obj.get("unsupported_fields") or []
        ):
            if isinstance(f, dict):
                by_cell[(r["doc_id"], r["kind"])].append(
                    (r["model"].split("/")[-1], f.get("disclosure") or f.get("field_path") or "")
                )
    text_cl = {}
    for cell, items in by_cell.items():
        cs = []
        for model, text in items:
            for c in cs:
                if text_sim(text, c["t"]) >= 0.55:
                    c["models"].add(model)
                    break
            else:
                cs.append({"models": {model}, "t": text})
        text_cl[cell] = [{"models": c["models"], "texts": [c["t"]], "tok": tokens(c["t"])} for c in cs]

    summarise("TEXT similarity (shipped, difflib>=0.55)", text_cl)
    for sim in (0.30, 0.35, 0.40):
        cl = clusters_for(rows, sim)
        sizes, cands = summarise(f"CONCEPT jaccard >= {sim}", cl)
        if sim == 0.35:
            out = base / "recluster_concept.json"
            out.write_text(json.dumps(cands, indent=1))
            print(f"  wrote {out} ({len(cands)} candidates)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
