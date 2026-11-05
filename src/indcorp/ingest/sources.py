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
2. BSE       https://www.bseindia.com/markets/PublicIssues/IPODRHP
             Often JSON-backed behind the page. Check for an XHR endpoint before
             scraping DOM — it is both politer and more stable.
3. NSE       Public issues section. Aggressive anti-bot; expect to need a session
             warm-up and generous delays. Treat 403 as a signal to slow down, not to
             rotate user agents.
4. Issuer / lead-manager sites. Reg 26(1) requires hosting there too, which makes
   them a legitimate fallback when an exchange link has rotted.

Explicitly out of scope (D4): Chittorgarh, Prime Database, Trendlyne, IPO Central,
and any other aggregator.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date

from .manifest import DocType, SourceSite


@dataclass(frozen=True)
class Candidate:
    """A document we believe exists, before we have downloaded it."""

    url: str
    issuer_name: str
    source_site: SourceSite
    doc_type: DocType = DocType.UNKNOWN
    filing_date: date | None = None
    listing_label: str = ""


class SourceAdapter:
    site: SourceSite
    index_url: str

    def discover(self, page: int = 1) -> Iterator[Candidate]:
        raise NotImplementedError

    def parse_listing(self, payload: str) -> list[Candidate]:
        raise NotImplementedError


class SEBIAdapter(SourceAdapter):
    site = SourceSite.SEBI
    index_url = "https://www.sebi.gov.in/filings/public-issues.html"

    def discover(self, page: int = 1) -> Iterator[Candidate]:
        raise NotImplementedError(
            "P1 TODO: confirm the SEBI listing pagination + anchor shape by fetching "
            "index_url once, then implement parse_listing against a saved fixture."
        )

    def parse_listing(self, payload: str) -> list[Candidate]:
        raise NotImplementedError("P1 TODO — depends on the saved fixture above.")


class BSEAdapter(SourceAdapter):
    site = SourceSite.BSE
    index_url = "https://www.bseindia.com/markets/PublicIssues/IPODRHP"

    def discover(self, page: int = 1) -> Iterator[Candidate]:
        raise NotImplementedError(
            "P1 TODO: check for a JSON endpoint behind this page before parsing DOM."
        )

    def parse_listing(self, payload: str) -> list[Candidate]:
        raise NotImplementedError("P1 TODO")


class NSEAdapter(SourceAdapter):
    site = SourceSite.NSE
    index_url = "https://www.nseindia.com/"

    def discover(self, page: int = 1) -> Iterator[Candidate]:
        raise NotImplementedError(
            "P1 TODO: NSE is anti-bot heavy. Warm a session against the homepage, "
            "keep delays >= 3s, and treat 403/429 as 'stop', never as 'retry harder'."
        )

    def parse_listing(self, payload: str) -> list[Candidate]:
        raise NotImplementedError("P1 TODO")


ADAPTERS: dict[str, type[SourceAdapter]] = {
    "sebi": SEBIAdapter,
    "bse": BSEAdapter,
    "nse": NSEAdapter,
}
