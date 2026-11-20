# Findings — source-adapter verification (P1) — 2026-11-20

First live verification of the three source adapters in `src/indcorp/ingest/sources.py`
against the real sites (AGENTS.md: "unverified stubs" → now SEBI is verified and
implemented; BSE and NSE remain blocked/pending).

## Verdict

**SEBI is implemented and working end-to-end** (`discover` → `fetch` → manifest →
verify, smoke-tested live). **BSE is edge-blocked** (Akamai 403, even with a browser
UA). **NSE's public-issues URL is not yet confirmed.** SEBI alone lists 2,290 draft
offer documents (DRHP + addenda + abridged), which is enough to start the corpus.

## SEBI — verified shape (OBSERVED)

| Piece | URL / mechanism |
|---|---|
| robots.txt | `User-agent: *` allows everything except `/js`, `/css` (+ `/hindi/*`) |
| Index | `filings/public-issues.html` → four sub-listings keyed by `smid`: **10** Draft Offer Documents, **11** RHP filed with ROC, **12** Final Offer Documents, **78** Other |
| Listing | POST `sebiweb/ajax/home/getnewslistinfo.jsp`. Params: `doDirect` (0-indexed page), `nextValue`, `sid=3`, `ssid=15`, `smid=<n>`, display labels `sText/ssText/smText`. Returns an HTML fragment (split on `#@#`) — a Date/Title table, 25 rows/page. `smid=10` has **2,290 records = 92 pages** |
| WAF | POST without a `Referer` header returns **530 "Unauthorized Request Blocked"**. With `Referer` + modest delay it is stable. The Struts `TOKEN` field on `HomeAction.do` is a red herring — the AJAX endpoint does not need it |
| Detail | each row links to `filings/public-issues/<mon-yyyy>/<slug>_<id>.html`, which embeds the real PDF in an iframe: `<iframe src='…/web/?file=<absolute .pdf URL>'>` |
| Embedded PDFs | many DRHP rows carry a *second* document inline — the **Draft Abridged Prospectus** — as a literal `<a href='…_p.pdf'>` in the title cell. The plain GET render of page 0 *omits* these links; the AJAX render includes them, so the adapter always POSTs |

Title → doc-type mapping (within smid=10): `Addendum to the DRHP` → ADDENDUM,
`UDRHP[-I]` → REVISED_DRHP, `DRHP` → DRHP, `Draft Abridged Prospectus` → ABRIDGED
PROSPECTUS, `Notice to Investors` → UNKNOWN. Issuer name = title up to the first
doc-type marker.

## SEBI — implementation

`SEBIAdapter` now has `parse_listing` (listing → `ListingEntry`s), `parse_detail`
(detail page → PDF URL) and a lazy `discover(max_entries=, smids=, delay_s=)` that
pages through the AJAX endpoint and resolves detail pages only where the listing
lacks a direct PDF link. Each row can emit two candidates: the main filing and the
abridged-prospectus companion. Fixtures under `tests/fixtures/sebi/` (index, two
listing pages, one detail page); 7 parser tests in `tests/test_sources.py`.

## BSE — blocked (OBSERVED)

`www.bseindia.com/markets/PublicIssues/IPODRHP` and
`api.bseindia.com/BseIndiaAPI/api/DRHPPub/getDRHPList` both return **403 Access
Denied** (Akamai `Reference #…`), including with a browser UA and a plain request.
Not implementable until a legitimate route is identified. Low priority — SEBI covers
the same filings first-hand.

## NSE — pending (OBSERVED)

`robots.txt` exists (`User-agent: *` allows all except `/market-data-test`, plus a
sitemap), but the public-issues document URLs are not yet confirmed (guessed paths
return 404). NSE is documented as anti-bot heavy; when tackled, warm a session,
delay ≥3s, treat 403/429 as stop.

## What is left for P1

1. **Full SEBI crawl** — the snapshot itself (`01_snapshot.py fetch --adapter sebi`),
   ~92 pages × 4 sub-listings ≈ 8–9k detail fetches + PDF downloads. Needs a run
   budget and the date-range filter (`fromDate`/`toDate` in the same AJAX form) to
   reach historical filings efficiently instead of paging from newest.
2. **`page_count` in the manifest** — currently 0; fill from the PDF at snapshot time
   (PyMuPDF is already a dependency of the tooling).
3. **CIN** — not in the SEBI listing/detail; comes from the parsed PDF (P2), not P1.
4. **Born-digital vs scanned census** — record per document so the D27 OCR-fallback
   decision can be scoped (see `docs/p2/FINDINGS-vlm-bench-2026-11-20.md`).
