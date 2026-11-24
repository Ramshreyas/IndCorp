#!/usr/bin/env bash
# Full SEBI crawl, one calendar year at a time.
#
# Why per-year and not one pass from newest to oldest: a single window that paginates
# from 2025 back to 2005 is one long-lived request chain, and any interruption at hour
# three throws away the position. One year per invocation bounds the blast radius to the
# year in progress, and re-running a year is idempotent (fetch cache + sha256 dedupe).
#
# Usage:
#   bash scripts/sebi_full_crawl.sh                  # 2005..2025, background-safe
#   FROM_YEAR=2019 TO_YEAR=2021 bash scripts/sebi_full_crawl.sh
#   nohup bash scripts/sebi_full_crawl.sh > /dev/null 2>&1 &
#
# Progress: tail -f the log path printed on the first line.
#
# RESUMING AFTER A SHUTDOWN: the machine going down kills this process, but nothing is
# lost — the manifest is saved after every document, and every downloaded body is cached
# in data/cache so a re-run does not re-download. Completed years are recorded in
# data/.crawl-state/<year>.done, so simply re-running this script picks up where it
# stopped and skips the years that already finished.
set -uo pipefail
cd "$(dirname "$0")/.."

OUT="${OUT:-data/manifest.jsonl}"
LOG="${LOG:-runs/$(date +%Y-%m-%d)-sebi-full-crawl/crawl.log}"
FROM_YEAR="${FROM_YEAR:-2005}"
TO_YEAR="${TO_YEAR:-2025}"
DELAY="${DELAY:-1.0}"

mkdir -p "$(dirname "$LOG")"
STATE="${STATE:-data/.crawl-state}"
mkdir -p "$STATE"
count() { [ -f "$OUT" ] && wc -l <"$OUT" || echo 0; }

echo "=== SEBI full crawl ${FROM_YEAR}..${TO_YEAR} -> ${OUT}" | tee -a "$LOG"
echo "=== started $(date -Is) from manifest=$(count)" | tee -a "$LOG"
echo "=== state dir ${STATE} (a year with a .done marker is skipped)" | tee -a "$LOG"

for y in $(seq "$FROM_YEAR" "$TO_YEAR"); do
    if [ -f "${STATE}/${y}.done" ]; then
        echo "--- ${y} skipped (already complete) ---" | tee -a "$LOG"
        continue
    fi
    echo "--- ${y} start $(date -Is) manifest=$(count) ---" | tee -a "$LOG"
    .venv/bin/python scripts/01_snapshot.py fetch --adapter sebi \
        --limit 1000 --delay "$DELAY" \
        --from-date "${y}-01-01" --to-date "${y}-12-31" \
        --out "$OUT" >>"$LOG" 2>&1
    rc=$?
    if [ "$rc" -eq 0 ]; then
        # Only a clean exit marks the year complete. A year that died to a network
        # blip did not discover all its documents, so it must be attempted again.
        date -Is >"${STATE}/${y}.done"
    fi
    echo "--- ${y} end rc=${rc} $(date -Is) manifest=$(count) ---" | tee -a "$LOG"
done

echo "=== finished $(date -Is) manifest=$(count) -> ${OUT}" | tee -a "$LOG"
