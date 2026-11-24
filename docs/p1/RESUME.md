# Resuming the corpus crawl after a shutdown

**Short answer: shut down freely. Nothing is lost. Two commands restart everything.**

Shutdown kills both background jobs (the crawl and the post-crawl supervisor). `nohup`
survives a closed terminal, not a powered-off machine. Nothing else is affected.

## What is already durable on disk

| Thing | Where | Why it survives |
|---|---|---|
| The manifest (every document record) | `data/manifest.jsonl` | rewritten **atomically** after every document |
| PDFs, by SHA-256 | `data/archive/<issuer>/<doc_id>.pdf` | written before the record that points at it |
| Download cache (1,712 bodies, 9.4 GB) | `data/cache/` | a re-run does not re-download anything |
| Completed years | `data/.crawl-state/<year>.done` | written only on a **clean** exit |

## Restart

```bash
cd ~/Documents/Dev/IndCorp

# 1. the crawl — skips years already marked done, resumes the rest
nohup bash scripts/sebi_full_crawl.sh >/dev/null 2>&1 &

# 2. the supervisor — waits for the crawl, then repairs / retries / re-crawls
nohup bash scripts/post_crawl.sh >/dev/null 2>&1 &
```

Start them in that order. The supervisor polls for a running crawl; if one is running it
waits, otherwise it proceeds. Starting it second is what keeps the repair step from
racing a crawler.

Check either:

```bash
tail -f runs/*/sebi-full-crawl/crawl.log
tail -f runs/*/post-crawl/post-crawl.log
```

## Years still incomplete as of 2026-11-24 22:30Z

`2010` · `2017` · `2020` · `2021` — each had its run die mid-year (listing page
unreachable, transport). **2025** was still running when this was written.

A year is only marked done on a clean exit, so re-running the crawl attempts these
automatically. The supervisor also re-crawls them explicitly (`RESUME_YEARS`).

## If the machine died mid-write

`data/manifest.jsonl.tmp` may be left behind. The real manifest is intact — the temp file
is only ever renamed into place, never partially copied over the good one. Delete the
`.tmp` at your leisure; the next save overwrites it.

## What a fresh session should do first

1. `tail` both logs.
2. `.venv/bin/python scripts/01_snapshot.py stats --manifest data/manifest.jsonl`
3. Read `docs/status.md` — it is rewritten every session and says what is next.
