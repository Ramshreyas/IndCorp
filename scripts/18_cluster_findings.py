"""Extract and cluster the control-arm (C4) findings from calibration run 2c.

Produces a worklist for human/session verification against the source documents.
Nothing here verifies anything — it only dedupes 199 model claims into candidate gaps.
"""

from __future__ import annotations

import collections
import json
import re
from pathlib import Path

RUN = Path("runs/20261129T110418Z-gate-calibration/verdicts.jsonl")
OUT = Path("runs/2026-11-29-calibration-2c")

# Themes are analysis aids only. A finding landing in a theme is NOT thereby verified.
THEMES: dict[str, str] = {
    "uop_granularity": r"itemiz|breakdown|component|granular|sub-?head|lender|facility",
    "uop_preipo": r"pre-ipo|pre ipo",
    "uop_oflo": r"other sources|debt|loan|internal accrual|sanction",
    "risk_quantification": r"quantif|severity|rating|materiality",
    "risk_body": r"full text|body|paragraph|enumerated|verbatim",
    "risk_hierarchy": r"hierarch|nested|subgroup|two level|group heading",
    "fin_two_statements": r"revenue account|policyholder|technical account|non-technical",
    "fin_consolidation": r"consolidat|standalone|unconsolidated",
    "fin_borrowings": r"secured|unsecured|debenture",
    "fin_commitments": r"capital commitment",
    "fin_contingent": r"contingent",
    "fin_auditor": r"auditor|audit committee|qualification",
    "fin_segments": r"segment|geograph",
    "lit_subsidiary": r"subsidiar",
    "currency_unit": r"aed|mur|foreign currenc|denomination|printed unit|scale",
    "offer_details": r"pre-ipo|price band|lot size|face value",
}


def theme_of(text: str) -> list[str]:
    return [name for name, pat in THEMES.items() if re.search(pat, text, re.I)]


def main() -> None:
    rows = [json.loads(line) for line in RUN.open()]
    c4 = [r for r in rows if r["variant"] == "C4" and r.get("ok")]

    items = []
    for r in c4:
        try:
            obj = json.loads(r["raw"])
        except Exception:
            continue
        for kind in ("unrepresentable_disclosures", "unsupported_fields"):
            for f in obj.get(kind) or []:
                if not isinstance(f, dict):
                    f = {"disclosure": str(f)}
                text = " ".join(
                    str(f.get(k) or "")
                    for k in ("disclosure", "field", "why_schema_cannot_hold_it", "why")
                )
                items.append(
                    {
                        "doc_id": r["doc_id"],
                        "section": r["kind"],
                        "model": r["model"].split("/")[-1],
                        "list": kind,
                        "disclosure": (f.get("disclosure") or f.get("field") or "")[:400],
                        "rationale": (f.get("why_schema_cannot_hold_it") or "")[:500],
                        "quote": (f.get("quote") or "")[:400],
                        "themes": theme_of(text),
                    }
                )

    print(f"control verdicts: {len(c4)}   findings: {len(items)}")

    by_theme = collections.Counter()
    for it in items:
        for t in it["themes"] or ["(unclassified)"]:
            by_theme[t] += 1
    print("\nby theme (a finding can carry several):")
    for t, n in by_theme.most_common():
        docs = {it["doc_id"].split("_")[0] for it in items if t in it["themes"]}
        print(f"  {n:4d}  {t:22s} docs={len(docs)}")

    # Convergence: a finding is more credible when independent model families raise it
    # against the SAME document. Cheap signal, not verification.
    print("\nconvergent findings (>=3 distinct models, same doc+section+theme):")
    groups: dict[tuple, set] = collections.defaultdict(set)
    for it in items:
        for t in it["themes"]:
            groups[(it["doc_id"], it["section"], t)].add(it["model"])
    conv = sorted(((len(m), k) for k, m in groups.items() if len(m) >= 3), reverse=True)
    for n, (doc, sec, theme) in conv:
        print(f"  {n} models  {theme:22s} {sec:10s} {doc[:52]}")

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "control_findings.json").write_text(json.dumps(items, indent=1))
    print(f"\nwrote {OUT / 'control_findings.json'} ({len(items)} findings)")


if __name__ == "__main__":
    main()
