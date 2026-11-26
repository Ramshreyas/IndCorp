"""Source adapters for Indian corporate filings.

⚠️  THESE ARE UNVERIFIED STUBS. Do not trust them until the live page shapes have
been confirmed by a human (or an agent) actually pulling a page and inspecting it.
The point of this module at scaffold time is to pin *where* the data comes from and
what each adapter must produce, per AGENTS.md rule 5 (first-hand sources only) and
roadmap decision D4.

Contract for every adapter
--------------------------
`discover()` yields candidate document URLs plus the metadata visible in the listing
page (issuer name, filing date, doc type if stated). It must NOT download bodies —
downloading is `fetch.PoliteFetcher`'s job, so rate limiting stays in one place.

`parse_listing()` is a pure function over an HTML/text payload and is the part worth
unit-testing. Keep it separate from I/O.

Sources, in order of preference
-------------------------------
1. SEBI      https://www.sebi.gov.in/filings/public-issues.html
             Draft offer documents, RHP filed with ROC, final offer documents.
             Likely server-rendered with paged listings; needs verification.
2. NSE       Public issues section. Aggressive anti-bot; expect to need a session
             warm-up and generous delays. Treat 403 as a signal to stop, not to
             rotate user agents. Unverified as of 2026-11-21.
3. Issuer / lead-manager sites. Reg 26(1) requires hosting there too, which makes
   them a legitimate fallback when an exchange link has rotted.

Explicitly out of scope (D4): Chittorgarh, Prime Database, Trendlyne, IPO Central,
and any other aggregator.

**BSE is out of scope (roadmap D29, 2026-11-21).** It edge-blocks at Akamai (403 on
both the page and the API, browser UA included) and the only routes past that defeat an
anti-bot control, which `AGENTS.md` and D4 do not license. The coverage cost is ~nil:
SEBI hosts the same DRHPs. Do not add a BSE adapter back without reopening D29 — and if
NSE blocks the same way, the same rule applies; it does not get cracked either.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from typing import ClassVar
from urllib.parse import urljoin

import httpx

from .manifest import DocType, SourceSite

USER_AGENT = (
    "munim-research-bot/0.1 (open research corpus of Indian corporate filings; "
    "contact via the repository's takedown policy)"
)


@dataclass(frozen=True)
class Candidate:
    """A document we believe exists, before we have downloaded it."""

    url: str
    issuer_name: str
    source_site: SourceSite
    doc_type: DocType = DocType.UNKNOWN
    filing_date: date | None = None
    listing_label: str = ""
    # Set when the row is a real SEBI filing but not an offer document (corrigenda,
    # public announcements, notices). Those are recorded as excluded *without* being
    # downloaded: they were 1-page scans and they were inflating the `no_text_layer`
    # rate, which is the number that decides whether D30 was right.
    out_of_scope_reason: str = ""


@dataclass(frozen=True)
class ListingEntry:
    """One row of a source listing, before the PDF URL is fully resolved.

    `detail_url` is the HTML page that holds the real PDF link (when the listing
    does not carry it directly); `pdf_url` is the direct PDF link when the listing
    itself exposes one (SEBI embeds abridged-prospectus PDFs in the row).
    """

    issuer_name: str
    title: str
    filing_date: date | None
    detail_url: str
    pdf_url: str = ""
    doc_type: DocType = DocType.UNKNOWN


class SourceAdapter:
    site: SourceSite
    index_url: str

    def discover(self, *, max_entries: int | None = None) -> Iterator[Candidate]:
        raise NotImplementedError

    def parse_listing(self, payload: str) -> list[ListingEntry]:
        raise NotImplementedError

    #: Set True on a concrete adapter once it is verified against the live site.
    implemented: ClassVar[bool] = False


class SEBIAdapter(SourceAdapter):
    """SEBI public-issues filings.

    Verified live 2026-11-20. Shape (all under www.sebi.gov.in):

    1. Index  `filings/public-issues.html` links to four sub-listings by `smid`:
       10 = Draft Offer Documents (DRHP + addenda + abridged), 11 = RHP filed
       with ROC, 12 = Final Offer Documents, 78 = Other.
    2. Listing  `sebiweb/ajax/home/getnewslistinfo.jsp` (POST) returns an HTML
       fragment: a Date/Title table paginated 25/page via `doDirect` (0-indexed
       page) and `nextValue`. The initial GET
       `sebiweb/home/HomeAction.do?doListing=yes&sid=3&ssid=15&smid=<n>` returns
       the same table for page 0.
    3. Detail  each row links to `filings/public-issues/<mon-yyyy>/<slug>_<id>.html`,
       which embeds the real PDF in an iframe:
       `<iframe src='../../../web/?file=<absolute .pdf URL>'>`.
       Some rows ALSO carry a direct abridged-prospectus PDF link in the title cell.

    The Struts token / form POST on HomeAction.do is for the site's own JS pager;
    the AJAX endpoint above does not need it.
    """

    site = SourceSite.SEBI
    index_url = "https://www.sebi.gov.in/filings/public-issues.html"
    implemented = True
    listing_ajax_url = "https://www.sebi.gov.in/sebiweb/ajax/home/getnewslistinfo.jsp"
    listing_page_url = "https://www.sebi.gov.in/sebiweb/home/HomeAction.do"

    # smid -> (DocType, sText, ssText, smText) — display labels the AJAX endpoint echoes.
    SUB_LISTS: ClassVar[dict[int, tuple[DocType, str, str, str]]] = {
        10: (DocType.DRHP, "Filings", "Public Issues", "Draft Offer Documents filed with SEBI"),
        11: (DocType.RHP, "Filings", "Public Issues", "Red Herring Documents filed with ROC"),
        12: (
            DocType.PROSPECTUS,
            "Filings",
            "Public Issues",
            "Final Offer Documents filed with ROC",
        ),
        78: (DocType.UNKNOWN, "Filings", "Public Issues", "Other Documents"),
    }

    # -- pure parsers -----------------------------------------------------

    def parse_listing(self, payload: str) -> list[ListingEntry]:
        from bs4 import BeautifulSoup

        soup = BeautifulSoup(payload, "html.parser")
        table = None
        for t in soup.find_all("table"):
            headers = [c.get_text(" ", strip=True).lower() for c in t.find_all("th")]
            if "date" in headers and "title" in headers:
                table = t
                break
        if table is None:
            return []

        entries: list[ListingEntry] = []
        for tr in table.find_all("tr"):
            tds = tr.find_all("td")
            if len(tds) < 2:
                continue
            date_s = tds[0].get_text(" ", strip=True)
            title_td = tds[1]
            a = title_td.find("a", href=True)
            detail_url = a["href"] if a and a["href"].endswith(".html") else ""
            full_text = a.get_text(" ", strip=True) if a else title_td.get_text(" ", strip=True)
            title = _split_title(full_text)
            pdf_url = _extract_pdf_href(full_text)
            entries.append(
                ListingEntry(
                    issuer_name=_extract_issuer(title),
                    title=title,
                    filing_date=_parse_sebi_date(date_s),
                    detail_url=detail_url,
                    pdf_url=pdf_url,
                    doc_type=_infer_doc_type(title),
                )
            )
        return entries

    def parse_detail(self, payload: str) -> str:
        """Pull the PDF URL out of a SEBI detail page's iframe.

        Two shapes exist. Recent detail pages embed an absolute URL; older ones
        (observed on 2013 filings) embed a bare path:
            <iframe src='../../../web/?file=/sebi_data/attachdocs/1379395353546.pdf'>
        Requiring `https?://` here silently dropped every pre-2016 filing, which is
        most of the training split — so the relative form is resolved, not skipped.
        """
        m = re.search(r"file=(https?://[^'\">]+?\.pdf)", payload, re.I)
        if m:
            return m.group(1)
        m = re.search(r"file=(/[^'\">]+?\.pdf)", payload, re.I)
        if m:
            return urljoin(self.index_url, m.group(1))
        return ""

    # -- discovery --------------------------------------------------------

    def discover(
        self,
        *,
        max_entries: int | None = None,
        smids: Sequence[int] = (10,),
        delay_s: float = 1.0,
        from_date: date | None = None,
        to_date: date | None = None,
        on_event: Callable[[str, dict[str, object]], None] | None = None,
    ) -> Iterator[Candidate]:
        """Yield Candidates from the SEBI sub-listings, oldest-first within a page.

        Lazily pages through each sub-listing (25/page) and, when the listing row
        does not carry a direct PDF link, fetches the detail page to resolve it.
        Every listing row may produce two candidates: the main filing and, when
        present, the embedded abridged-prospectus PDF.

        `from_date`/`to_date` are applied **twice**, deliberately: sent to the server
        in the AJAX form (so a filter respecting server saves us 90+ pages) *and*
        re-applied locally. The server-side format is unverified, so the local pass is
        the authority and any row that survives it outside the requested window is
        reported through `on_event("row_outside_range", ...)`. That count is how we find
        out the server ignored the filter instead of quietly believing it worked.
        """
        yielded = 0
        rows = 0
        outside = 0
        with httpx.Client(
            headers={"User-Agent": USER_AGENT, "X-Requested-With": "XMLHttpRequest"},
            timeout=60.0,
            follow_redirects=True,
        ) as client:
            for smid in smids:
                base_dt, s_text, ss_text, sm_text = self.SUB_LISTS[smid]
                page = 0
                while True:
                    payload = self._fetch_listing_page(
                        client,
                        smid,
                        page,
                        s_text,
                        ss_text,
                        sm_text,
                        from_date=from_date,
                        to_date=to_date,
                    )
                    entries = self.parse_listing(payload)
                    if not entries:
                        break
                    rows += len(entries)

                    # Paging is a request too. Without this the listing loop posts
                    # 90+ pages back-to-back and the politeness contract applies only
                    # to detail pages — which is precisely backwards.
                    time.sleep(delay_s)

                    # An entire page older than the window means we have paged past
                    # the bottom of it — stop instead of crawling to the end of time.
                    if from_date is not None and all(
                        e.filing_date is not None and e.filing_date < from_date for e in entries
                    ):
                        if on_event:
                            on_event("paged_past_from_date", {"smid": smid, "page": page})
                        break

                    for entry in entries:
                        if not _in_window(entry.filing_date, from_date, to_date):
                            outside += 1
                            if on_event:
                                on_event(
                                    "row_outside_range",
                                    {
                                        "smid": smid,
                                        "page": page,
                                        "filing_date": entry.filing_date,
                                        "title": entry.title,
                                    },
                                )
                            continue
                        for cand in self._entry_candidates(entry, base_dt, client, delay_s):
                            yield cand
                            yielded += 1
                            if max_entries is not None and yielded >= max_entries:
                                if on_event:
                                    on_event(
                                        "discovery_summary",
                                        {"rows_scanned": rows, "rows_outside_range": outside},
                                    )
                                return
                    page += 1

        if on_event:
            on_event("discovery_summary", {"rows_scanned": rows, "rows_outside_range": outside})

    def _fetch_listing_page(
        self,
        client: httpx.Client,
        smid: int,
        page: int,
        s_text: str,
        ss_text: str,
        sm_text: str,
        from_date: date | None = None,
        to_date: date | None = None,
    ) -> str:

        data = {
            "nextValue": str(page + 1),
            "next": "n",
            "search": "",
            # Format unverified — the local window filter in `discover` is the
            # authority, and `row_outside_range` events tell us if this is ignored.
            "fromDate": from_date.strftime(_SEBI_FORM_DATE) if from_date else "",
            "toDate": to_date.strftime(_SEBI_FORM_DATE) if to_date else "",
            "fromYear": "",
            "toYear": "",
            "deptId": "",
            "sid": "3",
            "ssid": "15",
            "smid": str(smid),
            "ssidhidden": "15",
            "intmid": "-1",
            "sText": s_text,
            "ssText": ss_text,
            "smText": sm_text,
            "doDirect": str(page),
        }
        resp = _post_with_retry(
            client,
            self.listing_ajax_url,
            data,
            referer=(f"{self.listing_page_url}?doListing=yes&sid=3&ssid=15&smid={smid}"),
        )
        return resp.text

    def _entry_candidates(
        self, entry: ListingEntry, base_dt: DocType, client: httpx.Client, delay_s: float
    ) -> list[Candidate]:
        out: list[Candidate] = []
        dt = entry.doc_type if entry.doc_type != DocType.UNKNOWN else base_dt

        # A corrigendum or public announcement is a SEBI filing but not an offer
        # document. Resolve no PDF for it: the row is recorded as excluded and the
        # download is skipped entirely (they are 1-page scans — see _NOT_OFFER_MARKERS).
        scope = _out_of_scope_reason(entry.title)
        if scope:
            return [
                Candidate(
                    url=entry.detail_url or entry.pdf_url,
                    issuer_name=entry.issuer_name,
                    source_site=SourceSite.SEBI,
                    doc_type=DocType.UNKNOWN,
                    filing_date=entry.filing_date,
                    listing_label=entry.title,
                    out_of_scope_reason=scope,
                )
            ]

        # Main filing. The listing's embedded PDF (when present) is the *abridged*
        # prospectus companion, so the main filing always resolves via the detail
        # page; fall back to the embedded link only if there is no detail page.
        main_url = ""
        if entry.detail_url:
            time.sleep(delay_s)
            main_url = self.parse_detail(_get_with_retry(client, entry.detail_url).text)
        elif entry.pdf_url:
            main_url = entry.pdf_url
        if main_url:
            out.append(
                Candidate(
                    url=main_url,
                    issuer_name=entry.issuer_name,
                    source_site=SourceSite.SEBI,
                    doc_type=dt,
                    filing_date=entry.filing_date,
                    listing_label=entry.title,
                )
            )

        # Embedded abridged-prospectus PDF is a second document (when present).
        if entry.pdf_url and entry.detail_url:
            out.append(
                Candidate(
                    url=entry.pdf_url,
                    issuer_name=entry.issuer_name,
                    source_site=SourceSite.SEBI,
                    doc_type=DocType.ABRIDGED_PROSPECTUS,
                    filing_date=entry.filing_date,
                    listing_label=entry.title,
                )
            )
        return out


class NSEAdapter(SourceAdapter):
    """NSE public-issues section.

    Recon 2026-11-20: the public-issues URL is not yet confirmed (guessed paths
    404). NSE is documented as anti-bot heavy. Warm a session against the
    homepage, keep delays >= 3s, and treat 403/429 as 'stop', never 'retry
    harder'. Secondary to SEBI for the corpus.

    Per D29 the conduct rule is the same as for BSE: if NSE blocks, it is dropped,
    not cracked. Implementing this adapter is optional work, not a blocker — SEBI
    alone covers the ~2,000-DRHP target.
    """

    site = SourceSite.NSE
    index_url = "https://www.nseindia.com/"

    def discover(self, *, max_entries: int | None = None) -> Iterator[Candidate]:
        raise NotImplementedError("NSE URL not yet confirmed — see docstring.")

    def parse_listing(self, payload: str) -> list[ListingEntry]:
        raise NotImplementedError("NSE URL not yet confirmed — see docstring.")


ADAPTERS: dict[str, type[SourceAdapter]] = {
    "sebi": SEBIAdapter,
    # No "bse": dropped by D29 (conduct, not coverage). SEBI supersedes it.
    "nse": NSEAdapter,
}


# ---------------------------------------------------------------------------
# Pure helpers (SEBI)
# ---------------------------------------------------------------------------

_SEBI_DATE = "%b %d, %Y"
_SEBI_FORM_DATE = "%d-%m-%Y"  # unverified — see `_fetch_listing_page`


def _in_window(d: date | None, from_date: date | None, to_date: date | None) -> bool:
    """Local half of the date filter. An undated row is kept, not guessed at."""
    if d is None:
        return True
    if from_date is not None and d < from_date:
        return False
    return not (to_date is not None and d > to_date)


LISTING_ATTEMPTS = 3


def _post_with_retry(
    client: httpx.Client,
    url: str,
    data: dict[str, str],
    *,
    referer: str,
    attempts: int = LISTING_ATTEMPTS,
) -> httpx.Response:
    """POST one listing page, retrying transient network failures.

    A single DNS blip mid-crawl used to abort discovery and discard the whole run, so
    transport errors are retried with backoff. A 4xx/5xx is *not* retried here: it is a
    fact about the endpoint, and retrying harder is exactly what politeness forbids.
    """
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            # Referer is required — SEBI's WAF returns 530 without it.
            resp = client.post(url, data=data, headers={"Referer": referer})
        except httpx.TransportError as exc:
            last = exc
            if attempt < attempts - 1:
                time.sleep(2.0 * (2**attempt))
            continue
        resp.raise_for_status()
        return resp
    raise RuntimeError(f"listing page unreachable after {attempts} attempts: {last}") from last


def _get_with_retry(
    client: httpx.Client, url: str, *, attempts: int = LISTING_ATTEMPTS
) -> httpx.Response:
    """GET a detail page, retrying transport errors only."""
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            resp = client.get(url)
        except httpx.TransportError as exc:
            last = exc
            if attempt < attempts - 1:
                time.sleep(2.0 * (2**attempt))
            continue
        resp.raise_for_status()
        return resp
    raise RuntimeError(f"detail page unreachable after {attempts} attempts: {last}") from last


_DOC_MARKERS: list[tuple[str, DocType]] = [
    ("addendum to", DocType.ADDENDUM),
    ("udrhp", DocType.REVISED_DRHP),
    ("drhp", DocType.DRHP),
    ("abridged prospectus", DocType.ABRIDGED_PROSPECTUS),
    ("notice to investors", DocType.UNKNOWN),
]

# Titles that are filings but not offer documents. Observed 2026-11-21: these are
# single-page scans (corrigenda, public announcements), so counting them as DRHPs both
# mistyped them and made the exclusion rate look like a scanning problem.
#
# Extended 2026-11-26 after auditing the 20 `no_text_layer` records. Three markers were
# missing from the live titles and let those filings be downloaded before being
# excluded as scans:
#   * "issue ad"            — `Emaar MGF Land Limited - Public Issue - Revised Issue Ad`
#   * "update in the objects" — `Montecarlo Limited - Update in the objects of the issue`
#   ("public notice" was already present, but the Cairn/Spice records predate it and
#    were still sitting in the manifest as no_text_layer — see script 10.)
# Each new marker matched exactly one title in the frozen corpus, so the false-positive
# surface is nil.
_NOT_OFFER_MARKERS = (
    "corrigendum",
    "public announcement",
    "public notice",
    "notice to investors",
    "issue advertisement",
    "issue ad",
    "update in the objects",
    "advertisement",
    "press release",
)


def _out_of_scope_reason(title: str) -> str:
    low = title.lower()
    for marker in _NOT_OFFER_MARKERS:
        if marker in low:
            return "not_an_offer_document"
    return ""


_PDF_HREF_RE = re.compile(r"href\s*=\s*['\"]?([^'\">\s]+\.pdf)", re.I)


def _split_title(full_text: str) -> str:
    """The listing cell glues the main title and an embedded link together with
    literal `<br><a href=...>` text. Return just the main title."""
    cut = len(full_text)
    for marker in ("<br", "<a href=", "&lt;br"):
        i = full_text.lower().find(marker)
        if i >= 0:
            cut = min(cut, i)
    return full_text[:cut].strip()


def _extract_pdf_href(text: str) -> str:
    m = _PDF_HREF_RE.search(text)
    return m.group(1) if m else ""


def _parse_sebi_date(s: str) -> date | None:
    try:
        return datetime.strptime(s.strip(), _SEBI_DATE).date()
    except ValueError:
        return None


def _infer_doc_type(title: str) -> DocType:
    low = title.lower()
    if _out_of_scope_reason(title):
        return DocType.UNKNOWN
    for marker, dt in _DOC_MARKERS:
        if marker in low:
            return dt
    return DocType.UNKNOWN


def _extract_issuer(title: str) -> str:
    """Take the title up to the first doc-type marker, then strip separators.

    Some listing labels invert that: `DRHP of SBFC FINANCE LIMITED` puts the issuer
    *after* the marker, so cutting at the marker leaves nothing. That yielded an empty
    issuer, an empty slug and a doc_id of `_2022-11-07_drhp_v1` — which collides across
    issuers filing on the same day and would abort a crawl with a doc_id-clash error.
    When the prefix is empty or degenerate, fall back to what follows ' of '.
    """
    low = title.lower()
    cut = len(title)
    for marker, _ in _DOC_MARKERS:
        i = low.find(marker)
        if i >= 0:
            cut = min(cut, i)
    name = _normalise_name(title[:cut])
    if len(name) >= 4:
        return name

    m = re.search(r"\b(?:of|for)\s+(.+)$", title, re.I)
    if m:
        candidate = _normalise_name(m.group(1))
        if len(candidate) >= 4:
            return candidate

    # `Addendum to DRHP - National Securities Depository Limited`: same inversion with a
    # dash separator instead of 'of' (observed 2026-11-24).
    parts = re.split(r"\s[-\u2013\u2014]\s", title)
    if len(parts) > 1:
        candidate = _normalise_name(parts[-1])
        if len(candidate) >= 4:
            return candidate
    return name


def _normalise_name(text: str) -> str:
    return re.sub(r"[\s_\-\u2013\u2014]+", " ", text).strip(" -_\u2013\u2014").strip()
