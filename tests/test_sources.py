"""Tests for the SEBI source adapter (verified against live fixtures).

Fixtures are one-time snapshots of real SEBI pages taken 2026-11-20 (see
`docs/p2/FINDINGS-vlm-bench-2026-11-20.md` for context; the SEBI shape is
documented in `sources.SEBIAdapter`). No network access here — the parser must
behave identically on a saved payload and on the live site.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

from indcorp.ingest.manifest import DocType
from indcorp.ingest.sources import (
    ListingEntry,
    SEBIAdapter,
    _extract_issuer,
    _in_window,
    _infer_doc_type,
    _out_of_scope_reason,
    _parse_sebi_date,
    _split_title,
)

FIXTURES = Path(__file__).parent / "fixtures" / "sebi"


def _load(name: str) -> str:
    return (FIXTURES / name).read_text()


def test_parse_listing_ajax_page() -> None:
    """Page 0 via the AJAX endpoint: 25 rows, embedded abridged PDFs present."""
    entries = SEBIAdapter().parse_listing(_load("listing_drhp_p0_ajax.txt"))
    assert len(entries) == 25

    by_title = {e.title: e for e in entries}
    # A DRHP row with an embedded abridged-prospectus link.
    drhp = by_title["IL JIN ELECTRONICS (INDIA) LIMITED - DRHP"]
    assert drhp.doc_type == DocType.DRHP
    assert drhp.issuer_name == "IL JIN ELECTRONICS (INDIA) LIMITED"
    assert drhp.filing_date == date(2026, 11, 17)
    assert drhp.pdf_url.endswith(".pdf")
    assert ".html" in drhp.detail_url

    # An addendum row has no embedded link.
    add = by_title["Chartered Speed Limited_Addendum to the DRHP"]
    assert add.doc_type == DocType.ADDENDUM
    assert add.pdf_url == ""
    assert ".html" in add.detail_url


def test_parse_listing_get_page_has_no_embedded_links() -> None:
    """The plain GET render concatenates the abridged title but carries no link."""
    entries = SEBIAdapter().parse_listing(_load("listing_drhp_p0.html"))
    assert len(entries) == 25
    assert all(e.pdf_url == "" for e in entries)
    assert all(".html" in e.detail_url for e in entries if e.detail_url)


def test_parse_detail_extracts_pdf_url() -> None:
    pdf = SEBIAdapter().parse_detail(_load("detail_chartered.html"))
    assert pdf == "https://www.sebi.gov.in/sebi_data/attachdocs/nov-2026/1795063723841.pdf"


def test_infer_doc_type() -> None:
    assert _infer_doc_type("IL JIN ELECTRONICS (INDIA) LIMITED - DRHP") == DocType.DRHP
    assert _infer_doc_type("Rediff com India Limited - UDRHP-I") == DocType.REVISED_DRHP
    assert _infer_doc_type("Chartered Speed Limited_Addendum to the DRHP") == DocType.ADDENDUM
    assert _infer_doc_type("X Limited - Draft Abridged Prospectus") == DocType.ABRIDGED_PROSPECTUS
    assert _infer_doc_type("X LIMITED - Notice to Investors") == DocType.UNKNOWN


def test_extract_issuer() -> None:
    assert (
        _extract_issuer("IL JIN ELECTRONICS (INDIA) LIMITED - DRHP")
        == "IL JIN ELECTRONICS (INDIA) LIMITED"
    )
    assert (
        _extract_issuer("Chartered Speed Limited_Addendum to the DRHP") == "Chartered Speed Limited"
    )
    assert (
        _extract_issuer("Sagar Defence Engineering Limited -UDRHP- I")
        == "Sagar Defence Engineering Limited"
    )
    assert _extract_issuer("Pentacle Consultants I Limited") == "Pentacle Consultants I Limited"


def test_parse_sebi_date() -> None:
    assert _parse_sebi_date("Nov 19, 2026") == date(2026, 11, 19)
    assert _parse_sebi_date("Oct 06, 2026") == date(2026, 10, 6)
    assert _parse_sebi_date("garbage") is None


def test_split_title() -> None:
    text = (
        "Pentacle Consultants (I) Limited - DRHP <br><a href= 'https://www.sebi.gov.in/"
        "sebi_data/commondocs/oct-2026/x.pdf'>Pentacle - Draft Abridged Prospectus</a>"
    )
    assert _split_title(text) == "Pentacle Consultants (I) Limited - DRHP"
    assert _split_title("Arohan Financial Services Limited - Addendum to DRHP") == (
        "Arohan Financial Services Limited - Addendum to DRHP"
    )


def test_date_window_is_applied_locally() -> None:
    """The server-side fromDate/toDate format is unverified, so the local filter is
    the authority. An undated row is kept rather than guessed at."""
    lo, hi = date(2004, 1, 1), date(2023, 12, 31)
    assert _in_window(date(2015, 6, 30), lo, hi) is True
    assert _in_window(date(2003, 12, 31), lo, hi) is False
    assert _in_window(date(2024, 1, 1), lo, hi) is False
    assert _in_window(date(2004, 1, 1), lo, hi) is True  # inclusive
    assert _in_window(date(2023, 12, 31), lo, hi) is True  # inclusive
    assert _in_window(None, lo, hi) is True
    assert _in_window(date(2015, 6, 30), None, None) is True
    assert _in_window(date(2015, 6, 30), lo, None) is True
    assert _in_window(date(2015, 6, 30), None, hi) is True


# -- historical shape (2012-2013), added 2026-11-21 ---------------------------
# Saved from the live site: a real date-filtered listing page and a real 2013 detail
# page. These exist because the first historical crawl returned 0 documents — the
# detail regex required an absolute URL and every pre-2016 filing was dropped.


def test_listing_2013_parses() -> None:
    payload = (FIXTURES / "listing_2012_2013.html").read_text()
    entries = SEBIAdapter().parse_listing(payload)
    assert len(entries) == 25
    assert entries[0].issuer_name == "Great Eastern Energy Corporation Limited"
    assert entries[0].filing_date == date(2013, 9, 17)
    # Old rows carry no embedded abridged-prospectus PDF in the title cell.
    assert entries[0].pdf_url == ""
    assert entries[0].detail_url.endswith("_25384.html")


def test_detail_page_relative_file_path_is_resolved() -> None:
    payload = (FIXTURES / "detail_2013_relative.html").read_text()
    url = SEBIAdapter().parse_detail(payload)
    assert url == "https://www.sebi.gov.in/sebi_data/attachdocs/1379395353546.pdf"


def test_detail_page_absolute_url_still_wins() -> None:
    assert (
        SEBIAdapter().parse_detail('<iframe src="https://x/web/?file=https://a/b.pdf">')
        == "https://a/b.pdf"
    )


def test_detail_page_without_a_pdf_is_empty_not_a_guess() -> None:
    assert SEBIAdapter().parse_detail("<html><body>no filing here</body></html>") == ""


# -- out-of-scope filings (2026-11-21) ---------------------------------------
# Corrigenda and public announcements arrive in the DRHP sub-listing and used to be
# typed as DRHPs, downloaded, then excluded as no_text_layer (they are 1-page scans).
# That mistyping inflated the D30 exclusion rate, which is a decision-bearing number.


def test_corrigendum_is_not_an_offer_document() -> None:
    assert (
        _out_of_scope_reason("Corrigendum to A - Team Edutech Limited") == "not_an_offer_document"
    )
    assert (
        _out_of_scope_reason("SREI Equipment Finance Limited - Corrigendum to DRHP")
        == "not_an_offer_document"
    )
    assert (
        _out_of_scope_reason("GVR Infra Projects Limited - Public Announcement")
        == "not_an_offer_document"
    )


def test_offer_documents_are_not_flagged_out_of_scope() -> None:
    for title in (
        "Brainbees Solutions Limited - DRHP",
        "Arohan Financial Services Limited - Addendum to DRHP",
        "Some Issuer Limited - UDRHP-I",
        "Some Issuer Limited",
    ):
        assert _out_of_scope_reason(title) == ""


def test_corrigendum_candidate_is_not_resolved_to_a_pdf() -> None:
    """The adapter must not spend a request on a document it will not use."""
    entry = ListingEntry(
        issuer_name="A - Team Edutech Limited",
        title="Corrigendum to A - Team Edutech Limited",
        filing_date=date(2011, 12, 22),
        detail_url="https://www.sebi.gov.in/filings/public-issues/dec-2011/x_1.html",
        pdf_url="",
        doc_type=_infer_doc_type("Corrigendum to A - Team Edutech Limited"),
    )
    cands = SEBIAdapter()._entry_candidates(
        entry,
        DocType.DRHP,
        client=None,
        delay_s=0.0,  # type: ignore[arg-type]
    )
    assert len(cands) == 1
    assert cands[0].out_of_scope_reason == "not_an_offer_document"
    assert cands[0].doc_type is DocType.UNKNOWN


def test_public_notice_and_advertisement_are_not_offer_documents() -> None:
    """Observed 2026-11-24 in the full crawl: 'Public Notice' and issue advertisements
    were typed DRHP, downloaded, and excluded as scans — the same mistyping as the
    corrigenda, one marker further along."""
    for title in (
        "Cairn India Ltd - Public Notice",
        "Spice Communications Limited - Public Notice",
        "Emaar MGF Land Limited - Public Issue Revised Issue Advertisement",
    ):
        assert _out_of_scope_reason(title) == "not_an_offer_document"


def test_revised_issue_ad_and_objects_update_are_not_offer_documents() -> None:
    """2026-11-26: two live titles still slipped past the filter when the 20
    `no_text_layer` records were audited. `Revised Issue Ad` (not the full word
    'advertisement') and `Update in the objects of the issue` (a corrigendum-like
    notice) were both downloaded and then excluded as scans."""
    assert (
        _out_of_scope_reason("Emaar MGF Land Limited - Public Issue - Revised Issue Ad")
        == "not_an_offer_document"
    )
    assert (
        _out_of_scope_reason("Montecarlo Limited - Update in the objects of the issue")
        == "not_an_offer_document"
    )


def test_new_markers_do_not_catch_genuine_addenda() -> None:
    """The `issue ad` / `update in the objects` markers must not touch an addendum —
    addenda are a real corpus doc_type (90 in corpus)."""
    for title in (
        "Arohan Financial Services Limited - Addendum to DRHP",
        "Akums Drugs and Pharmaceuticals Limited - Addendum to DRHP",
        "Some Issuer Limited - DRHP",
    ):
        assert _out_of_scope_reason(title) == ""


# -- inverted listing labels (2026-11-24) ------------------------------------
# Six records in the live manifest had an empty issuer name. Cause: these labels put
# the issuer AFTER the marker, so cutting at the marker returns ''. The consequence was
# not cosmetic — doc_id became `_2022-11-07_drhp_v1`, which collides across issuers
# filing on the same day and aborts a crawl with a doc_id-clash error.


def test_issuer_after_the_marker_is_recovered() -> None:
    assert _extract_issuer("DRHP of SBFC FINANCE LIMITED") == "SBFC FINANCE LIMITED"
    assert (
        _extract_issuer("Addendum to DRHP of Fusion Micro Finance Limited")
        == "Fusion Micro Finance Limited"
    )
    assert _extract_issuer("DRHP of Navi Technologies Limited") == "Navi Technologies Limited"


def test_normal_label_shape_is_unchanged() -> None:
    assert _extract_issuer("Brainbees Solutions Limited - DRHP") == "Brainbees Solutions Limited"
    assert (
        _extract_issuer("Arohan Financial Services Limited - Addendum to DRHP")
        == "Arohan Financial Services Limited"
    )


def test_two_issuers_same_day_do_not_collide() -> None:
    """The real consequence: identical dates used to produce identical doc_ids."""
    from indcorp.ingest.manifest import DocumentRecord

    a, _ = DocumentRecord.build_identity(
        _extract_issuer("DRHP of SBFC FINANCE LIMITED"), date(2022, 11, 7), DocType.DRHP
    )
    b, _ = DocumentRecord.build_identity(
        _extract_issuer("DRHP of Navi Technologies Limited"), date(2022, 11, 7), DocType.DRHP
    )
    assert a != b
    assert not a.startswith("_")


def test_issuer_after_the_marker_with_a_dash_separator() -> None:
    """`Addendum to DRHP - Issuer Name` — the same inversion, dash instead of 'of'."""
    assert (
        _extract_issuer("Addendum to DRHP - National Securities Depository Limited")
        == "National Securities Depository Limited"
    )
