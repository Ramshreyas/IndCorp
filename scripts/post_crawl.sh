#!/usr/bin/env bash
# Wait for the full crawl to finish, then run the follow-up queue unattended.
#
# The queue, in order and for a reason:
#   1. Repair blank issuer identities — MUST run first and MUST run while nothing else is
#      writing the manifest. A running crawler holds its own in-memory copy and rewrites
#      the file after every document, so a repair done in parallel is silently reverted.
#   2. Retry swarm for records marked fetch_failed (~72 of them) — accidental failures
#      only; deliberate exclusions (no_text_layer) are skipped by the retry command.
#   3. Re-crawl 2020 and 2021. These are incomplete for a different reason than the
#      failures: their crawl runs died on DNS early, so most documents were never
#      discovered. Retrying cannot recover a document that was never seen.
#   4. Final report.
#
# Every step is idempotent. Safe to kill and restart at any point.
#
#   nohup bash scripts/post_crawl.sh > /dev/null 2>&1 &
#   tail -f runs/*/post-crawl.log
set -uo pipefail
cd "$(dirname "$0")/.."

OUT="${OUT:-data/manifest.jsonl}"
LOG="${LOG:-runs/$(date +%Y-%m-%d)-post-crawl/post-crawl.log}"
WAIT_POLL="${WAIT_POLL:-60}"
RESUME_YEARS="${RESUME_YEARS:-2010 2017 2020 2021}"

mkdir -p "$(dirname "$LOG")"
say() { echo "$*" | tee -a "$LOG"; }
count() { [ -f "$OUT" ] && wc -l <"$OUT" || echo 0; }

say "=== post-crawl queue started $(date -Is) (manifest=$(count))"

# -- 1. wait ------------------------------------------------------------------
say "waiting for the crawl to finish (poll ${WAIT_POLL}s)"
# The bracket trick stops this pattern from matching the watcher itself.
while pgrep -f "[s]ebi_full_crawl.sh" >/dev/null; do
    sleep "$WAIT_POLL"
done
say "crawl finished $(date -Is) (manifest=$(count))"

# -- 2. identity repair -------------------------------------------------------
say "--- repair identities $(date -Is) ---"
.venv/bin/python scripts/07_repair_identity.py --manifest "$OUT" >>"$LOG" 2>&1
say "repair rc=$? manifest=$(count)"

# -- 3. retry failed downloads -----------------------------------------------
say "--- retry fetch_failed $(date -Is) ---"
.venv/bin/python scripts/01_snapshot.py retry --manifest "$OUT" --delay 1.5 >>"$LOG" 2>&1
say "retry rc=$? manifest=$(count)"

# -- 4. re-crawl the years whose runs died early ------------------------------
for y in $RESUME_YEARS; do
    say "--- re-crawl ${y} $(date -Is) manifest=$(count) ---"
    .venv/bin/python scripts/01_snapshot.py fetch --adapter sebi \
        --limit 1000 --delay 1.0 \
        --from-date "${y}-01-01" --to-date "${y}-12-31" \
        --out "$OUT" >>"$LOG" 2>&1
    say "re-crawl ${y} rc=$? manifest=$(count)"
done

# -- 5. report ----------------------------------------------------------------
say "--- final stats $(date -Is) ---"
.venv/bin/python scripts/01_snapshot.py stats --manifest "$OUT" >>"$LOG" 2>&1
say "=== post-crawl queue finished $(date -Is) (manifest=$(count))"
