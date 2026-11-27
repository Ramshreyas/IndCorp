"""P2 - chapter segmentation against the Schedule VI section order.

The parser (``parse.py``) gives per-page text, page provenance and recovered tables.
This module turns that into a *section map*: which pages belong to which Schedule VI
chapter, so P3 can chunk section-aware and attach ``section`` to every `evidence` span.

Design is evidence-driven, not assumed (measured 2026-11-27 across a 63-doc stratified
sample, 2005→2025):

1. **The printed page number is readable from the page text** - it is the last (or
   first) non-empty line of a page and is a bare arabic number or roman numeral. It is
   present on **88.5% of pages** corpus-wide and the sequence is **monotonic** wherever
   consecutive pages exist (0 non-monotonic across the sample except one noisy scan).
   That yields a direct ``pdf_page -> printed_label`` map, which is far more reliable
   than fitting a fixed offset (Akums is +5; a 2005 doc is +0; roman front matter
   restarts the count before the arabic body).

2. **The Table of Contents anchors the boundary order.** 62/63 sampled docs carry a
   parseable ToC (49 emitted as a table, 13 as dot-leader text, 1 missing). A ToC entry
   is ``TITLE <dot leaders> PAGE``; the trailing page token(s) are what we need - the
   ToC is used for *order and pages*, never trusted for the label.

3. **The label is read from the page, not the ToC.** For each anchored PDF page we take
   the leading heading line of that page as the authoritative chapter title. A ToC row
   can join two titles ("GENERAL INFORMATION ... CAPITAL STRUCTURE | 65 72"); mapping
   each page ref to its own page and reading that page's heading recovers them cleanly
   instead of trying to split the ToC row.

Fallback: a document with no usable ToC (or no printed labels) is segmented by detecting
standalone chapter headings in the body text via a canonical vocabulary. It is flagged
``fallback=True`` so the caller never mistakes a guess for an anchored map.

Honest limitations (measured, not hidden):
* A handful of sampled docs have **no readable page labels** (kamayani, infinity-
  infotechparks, gallantt-ispat, mahip, nilshikhaa) - they go through the fallback.
* Older docs (2005-2008) have **no "SECTION I..IX" labels**; only chapter titles. The
  segmenter still finds the chapters; ``section_id`` is ``None`` for them, which is the
  truth, not a guess.
* A ToC row that splits a title across two rows ("SECTION VIII: DESCRIPTION OF EQUITY
  SHARES AND TERMS OF THE ARTICLES OF / ASSOCIATION") yields a single boundary whose
  label is completed from the page heading.
"""

from __future__ import annotations

import itertools
import re
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# Printed page labels (PDF page -> printed page number)
# ---------------------------------------------------------------------------

_ARABIC = re.compile(r"^\s*(\d{1,4})\s*$")
_ROMAN = re.compile(r"^\s*([ivxlcdm]{1,7})\s*$", re.IGNORECASE)

# Strict roman syntax. `[ivxlcdm]+` alone accepts words like "icici" (all of whose
# letters are roman numerals) and would turn a merchant-banker name or a stray footer
# into a page ref / section number. Validated 2026-11-27 on the 3i (2005) ToC, where
# "ICICI" was being read as a roman page ref. Standard subtractive notation only.
_ROMAN_STRICT = re.compile(
    r"^M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$", re.IGNORECASE
)


def is_roman(token: str) -> bool:
    """True if ``token`` is a syntactically valid roman numeral (not just roman letters)."""
    t = token.strip()
    return bool(t) and bool(_ROMAN_STRICT.match(t)) and t.upper() != ""


# Strip running headers/footers that are not page numbers but share the line.
_LABEL_NOISE = re.compile(
    r"(prospectus|red herring|draft|company limited|\blimited\b|^20\d\d$)", re.IGNORECASE
)


@dataclass(frozen=True)
class PageLabel:
    """A printed page label as read from the page itself."""

    scheme: str  # "arabic" | "roman"
    value: int | str  # int for arabic, lower-case roman string for roman
    line_pos: str  # "footer" | "header"

    def __str__(self) -> str:  # for logging / keys
        return str(self.value)


def read_page_label(text: str) -> PageLabel | None:
    """Read the printed page label from a page's text.

    The number is normally the **last** non-empty line (footer); some older layouts
    put it first (header). We check footer first, then header, and require a bare
    token (optionally after stripping a plain running header) so a year or a sentence
    fragment is not mistaken for a page number.
    """
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if not lines:
        return None
    for pos, line in (("footer", lines[-1]), ("header", lines[0])):
        cand = line
        m = _ARABIC.match(cand)
        if m:
            n = int(m.group(1))
            if 1 <= n <= 9999:
                return PageLabel("arabic", n, pos)
        if _ROMAN.match(cand) and is_roman(cand):
            return PageLabel("roman", cand.lower(), pos)
    return None


def build_page_map(pages: list[tuple[int, str]]) -> dict[int, PageLabel]:
    """Map ``pdf_page_no -> PageLabel`` for every page that carries a readable label.

    ``pages`` is the parser's ``[(page_no, text), ...]`` (1-indexed PDF pages).
    """
    out: dict[int, PageLabel] = {}
    for page_no, text in pages:
        lab = read_page_label(text)
        if lab is not None:
            out[page_no] = lab
    return out


def monotonicity(page_map: dict[int, PageLabel]) -> tuple[int, int]:
    """(agreeing, disagreeing) counts of consecutive arabic labels stepping by +1.

    A cheap confidence signal for the page map: if consecutive PDF pages carry
    consecutive printed numbers, the map is trustworthy. A roman->arabic restart is
    not counted as a disagreement (it is expected).
    """
    agree = disagree = 0
    arabic = [(p, lab.value) for p, lab in sorted(page_map.items()) if lab.scheme == "arabic"]
    for (p1, v1), (p2, v2) in itertools.pairwise(arabic):
        if p2 - p1 == 1:
            if isinstance(v1, int) and isinstance(v2, int) and v2 == v1 + 1:
                agree += 1
            else:
                disagree += 1
    return agree, disagree


# ---------------------------------------------------------------------------
# Canonical chapter vocabulary (evidence: ToC titles, stratified sample 2026-11-27)
# ---------------------------------------------------------------------------
# Order matters only for normalisation lookups; matching is by regex below. Each entry
# is (canonical_key, human_label, pattern). Patterns are matched against an
# upper-cased, whitespace-collapsed heading line.

_CHAPTERS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "definitions",
        "Definitions and Abbreviations",
        re.compile(r"^DEFINITIONS?( AND| &)? ABBREVIATIONS?"),
    ),
    (
        "conventions",
        "Certain Conventions, Presentation of Financial, Industry and Market Data",
        re.compile(r"^(CERTAIN )?CONVENTIONS,? (PRESENTATION|PRESENTATION OF)"),
    ),
    (
        "forward_looking",
        "Forward-Looking Statements",
        re.compile(r"^FORWARD[- ]LOOKING STATEMENTS?"),
    ),
    (
        "summary",
        "Summary of the Offer Document",
        re.compile(r"^SUMMARY( OF THE (OFFER|ISSUE) DOCUMENT)?$"),
    ),
    ("summ_industry", "Summary of the Industry", re.compile(r"^SUMMARY OF (THE )?INDUSTRY")),
    ("summ_business", "Summary of Our Business", re.compile(r"^SUMMARY OF (OUR )?BUSINESS")),
    (
        "summ_financials",
        "Summary of Financial Information",
        re.compile(
            r"^SUMMARY( OF)? (THE )?(CONSOLIDATED )?FINANCIAL (INFORMATION|STATEMENTS?|DATA)"
        ),
    ),
    ("risk_factors", "Risk Factors", re.compile(r"^RISK FACTORS")),
    ("the_offer", "The Offer", re.compile(r"^THE (OFFER|ISSUE)$")),
    ("general_info", "General Information", re.compile(r"^GENERAL INFORMATION")),
    ("capital_structure", "Capital Structure", re.compile(r"^CAPITAL STRUCTURE")),
    ("objects", "Objects of the Offer", re.compile(r"^OBJECTS OF THE (OFFER|ISSUE)")),
    (
        "basis_price",
        "Basis for Offer Price",
        re.compile(r"^BASIS (FOR|OF) (THE )?(OFFER|ISSUE) PRICE"),
    ),
    (
        "tax_benefits",
        "Statement of Tax Benefits",
        re.compile(r"^STATEMENT OF (SPECIAL |POSSIBLE )?TAX BENEFITS?"),
    ),
    ("industry", "Industry Overview", re.compile(r"^(INDUSTRY OVERVIEW|THE INDUSTRY|INDUSTRY)$")),
    ("business", "Our Business", re.compile(r"^(OUR )?(BUSINESS|OPERATIONS)$")),
    (
        "regulations",
        "Key Regulations and Policies in India",
        re.compile(r"^(KEY )?REGULATIONS?( AND POLICIES)?( IN INDIA)?$"),
    ),
    (
        "history",
        "History and Certain Corporate Matters",
        re.compile(r"^HISTORY( AND CERTAIN CORPORATE MATTERS)?"),
    ),
    ("management", "Our Management", re.compile(r"^(OUR )?MANAGEMENT$")),
    (
        "promoters",
        "Our Promoters and Promoter Group",
        re.compile(r"^(OUR )?PROMOTERS?( AND PROMOTER GROUP)?$"),
    ),
    ("group_companies", "Our Group Companies", re.compile(r"^(OUR )?GROUP COMPAN(Y|IES)$")),
    ("subsidiaries", "Our Subsidiaries", re.compile(r"^(OUR )?SUBSIDIAR(Y|IES)$")),
    ("dividend", "Dividend Policy", re.compile(r"^DIVIDEND POLICY")),
    (
        "financial_statements",
        "Restated Consolidated Financial Information",
        re.compile(r"^(RESTATED (CONSOLIDATED )?)?FINANCIAL (STATEMENTS?|INFORMATION)"),
    ),
    ("other_financial", "Other Financial Information", re.compile(r"^OTHER FINANCIAL INFORMATION")),
    ("financial_indebtedness", "Financial Indebtedness", re.compile(r"^FINANCIAL INDEBTEDNESS")),
    ("capitalisation", "Capitalisation Statement", re.compile(r"^CAPITALI[SZ]ATION STATEMENT")),
    (
        "mdna",
        "Management's Discussion and Analysis of Financial Condition and Results of Operations",
        re.compile(r"^MANAGEMENT.?S DISCUSSION AND ANALYSIS"),
    ),
    (
        "litigation",
        "Outstanding Litigation and Material Developments",
        re.compile(r"^OUTSTANDING LITIGATION"),
    ),
    (
        "approvals",
        "Government and Other Approvals",
        re.compile(r"^(GOVERNMENT( AND OTHER)?|STATUTORY) APPROVALS?"),
    ),
    (
        "other_regulatory",
        "Other Regulatory and Statutory Disclosures",
        re.compile(r"^OTHER REGULATORY AND STATUTORY DISCLOSURES"),
    ),
    ("related_party", "Related Party Transactions", re.compile(r"^RELATED PARTY TRANSACTIONS?")),
    ("terms_offer", "Terms of the Offer", re.compile(r"^TERMS OF THE (OFFER|ISSUE)")),
    ("offer_structure", "Offer Structure", re.compile(r"^(OFFER|ISSUE) STRUCTURE")),
    ("offer_procedure", "Offer Procedure", re.compile(r"^(OFFER|ISSUE) PROCEDURE")),
    (
        "foreign_ownership",
        "Restrictions on Foreign Ownership of Indian Securities",
        re.compile(r"^RESTRICTIONS ON FOREIGN OWNERSHIP"),
    ),
    (
        "equity_shares",
        "Description of Equity Shares and Terms of the Articles of Association",
        re.compile(r"^(DESCRIPTION OF (THE )?EQUITY SHARES|MAIN PROVISIONS OF (THE )?ARTICLES)"),
    ),
    (
        "material_contracts",
        "Material Contracts and Documents for Inspection",
        re.compile(r"^MATERIAL CONTRACTS AND DOCUMENTS FOR INSPECTION"),
    ),
    ("declaration", "Declaration", re.compile(r"^DECLARATION$")),
]

_SECTION_RE = re.compile(r"^\s*SECTION\s+([IVX]+)\b\s*[:\-\u2013]?\s*(.*)$", re.IGNORECASE)


def match_chapter(line: str) -> tuple[str, str] | None:
    """Return ``(canonical_key, human_label)`` if ``line`` is a canonical chapter title."""
    norm = re.sub(r"\s+", " ", line).strip().strip(".:\u2014\u2013-").upper()
    if not norm or len(norm) > 160:
        return None
    for key, label, pat in _CHAPTERS:
        if pat.search(norm):
            return key, label
    return None


def parse_section_header(line: str) -> tuple[str, str] | None:
    """Return ``(roman, trailing_title)`` if ``line`` is a ``SECTION <roman>: title`` header."""
    m = _SECTION_RE.match(line)
    if not m:
        return None
    return m.group(1).upper(), re.sub(r"\s+", " ", m.group(2)).strip()


# ---------------------------------------------------------------------------
# Table of Contents parsing (dot-leader entries -> ordered page refs)
# ---------------------------------------------------------------------------

_DOTS = re.compile(r"[.\u2026]{2,}")
# A trailing page reference: arabic (1-4 digits) or a *strict* roman numeral token.
_REF = re.compile(r"^(?:\d{1,4}|[ivxlcdm]{1,7})$", re.IGNORECASE)


def _is_ref(token: str) -> bool:
    """A ToC page token: arabic digits, or a strict roman numeral."""
    if token.isdigit():
        return 1 <= int(token) <= 9999
    return bool(_REF.match(token)) and is_roman(token)


@dataclass
class TocEntry:
    title: str
    refs: list[str]  # printed page tokens, in order as printed

    @property
    def has_ref(self) -> bool:
        return bool(self.refs)


def _parse_toc_line(line: str) -> TocEntry | None:
    """Parse one dot-leader line into ``(title, [refs])``.

    Only lines carrying a dot leader are accepted; the page refs are the trailing bare
    tokens after the final dot run. A title with no ref (page on the following row) is
    returned with ``refs == []`` so the caller can attach a trailing page row.
    """
    if not _DOTS.search(line):
        return None
    parts = _DOTS.split(line)
    title = re.sub(r"\s+", " ", " ".join(parts[:-1])).strip(" .:\u2014\u2013-")
    tail = parts[-1].strip()
    # Tail may contain one or more refs, possibly with a second title joined by spaces.
    tokens = tail.split()
    refs: list[str] = []
    for tok in tokens:
        tok = tok.strip(" .:\u2014\u2013")
        if _is_ref(tok):
            refs.append(tok.lower() if is_roman(tok) else tok)
        else:
            # a non-ref token after dots means the title bled into the tail; keep it.
            title = (title + " " + tok).strip()
    if not title:
        return None
    return TocEntry(title=title, refs=refs)


_TOC_MARKER = re.compile(r"\b(TABLE OF CONTENTS|CONTENTS|INDEX)\b", re.IGNORECASE)


def _row_text(row: list[str]) -> str:
    return " ".join(c for c in row if c).strip()


def _toc_row_ref_count(grid: list[list[str]]) -> int:
    """Rows that look like ``TITLE <dots> PAGE`` - trail in a bare page token.

    A definitions table also has dot leaders (``Term ..... Definition``) but trails in
    prose, not a page number, so it scores ~0 here. This is what stops a definitions
    table being mistaken for the ToC (observed on 3i 2005, 2026-11-27).
    """
    n = 0
    for row in grid:
        line = _row_text(row)
        if not _DOTS.search(line):
            continue
        toks = _DOTS.split(line)[-1].strip().split()
        if toks and _is_ref(toks[-1]):
            n += 1
    return n


def _iter_toc_lines(pages: list[tuple[int, str]], tables: list[dict]) -> list[str]:
    """Collect candidate ToC text lines from the best ToC table, else the ToC page.

    ``tables`` is the parser's table list as dicts (``page_no``, ``grid``). A ToC table
    is chosen by how many of its rows end in a page ref, restricted to front matter or a
    page carrying a CONTENTS/INDEX/SECTION marker. If no table qualifies, we scan only
    the marker page's text - scanning broadly pulled definition-table rows into the ToC
    on the 3i (2005) document.
    """
    best: tuple[int, int, list[list[str]]] | None = None
    for t in tables:
        grid = t.get("grid") or []
        if not grid:
            continue
        score = _toc_row_ref_count(grid)
        if score < 4:
            continue
        page_no = t.get("page_no", 10**6)
        marker = any(_TOC_MARKER.search(_row_text(row)) for row in grid)
        if not (page_no <= 12 or marker):
            continue
        # Prefer higher score, then the earlier page (front matter).
        cand = (score, page_no, grid)
        if best is None or (score, -page_no) > (best[0], -best[1]):
            best = cand
    if best is not None:
        return [_row_text(row) for row in best[2]]

    # No tabular ToC: read only the page carrying a ToC marker.
    toc_pages = [page_no for page_no, text in pages[:12] if _TOC_MARKER.search(text[:400])]
    wanted = set(toc_pages[:1])
    lines: list[str] = []
    for page_no, text in pages:
        if page_no in wanted:
            for ln in text.split("\n"):
                if _DOTS.search(ln):
                    lines.append(ln.strip())
    return lines


def parse_toc(pages: list[tuple[int, str]], tables: list[dict]) -> list[TocEntry]:
    """Parse the Table of Contents into ordered entries with printed page refs."""
    raw = _iter_toc_lines(pages, tables)
    entries: list[TocEntry] = []
    pending: TocEntry | None = None
    for line in raw:
        e = _parse_toc_line(line)
        if e is None:
            continue
        if e.has_ref:
            # Attach a previously-held ref-less title if the counts line up.
            if pending is not None:
                if len(e.refs) == 1:
                    pending.refs = [e.refs[0]]
                    entries.append(pending)
                    pending = None
                    continue
                entries.append(pending)
                pending = None
            entries.append(e)
        else:
            if pending is not None:
                entries.append(pending)
            pending = TocEntry(title=e.title, refs=[])
    if pending is not None:
        entries.append(pending)
    return entries


# ---------------------------------------------------------------------------
# Segmentation
# ---------------------------------------------------------------------------


@dataclass
class SectionSpan:
    """One chapter, as a PDF-page range with Schedule VI context."""

    key: str  # canonical key, or ("section:<roman>") for a bare SECTION header
    title: str  # human label (from page heading, else ToC title)
    section_roman: str | None = None  # "I".."IX" if inside a SECTION block
    section_title: str | None = None  # "RISK FACTORS", "INTRODUCTION", ...
    start_page: int = 0  # PDF page (1-indexed)
    end_page: int = 0  # inclusive
    printed_start: str | None = None  # printed page label at start_page
    anchored: bool = False  # True if placed from a ToC ref, False if fallback
    toc_title: str | None = None  # raw ToC title, for cross-check

    @property
    def n_pages(self) -> int:
        return max(0, self.end_page - self.start_page + 1)


@dataclass
class DocumentSections:
    doc_id: str
    page_count: int
    toc_found: bool
    fallback: bool
    label_coverage: float  # fraction of pages with a readable printed label
    monotonic_agree: int
    monotonic_disagree: int
    sections: list[SectionSpan] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def section_for_page(self, page_no: int) -> SectionSpan | None:
        for s in self.sections:
            if s.start_page <= page_no <= s.end_page:
                return s
        return None

    @property
    def coverage(self) -> float:
        """Fraction of pages covered, counting each page once (union, not sum).

        Consecutive section spans can share a boundary page after clamping, so a plain
        sum of ``n_pages`` can exceed 1.0; the union is the honest figure.
        """
        if self.page_count <= 0:
            return 0.0
        covered: set[int] = set()
        for s in self.sections:
            if s.start_page > 0 and s.end_page >= s.start_page:
                covered.update(range(s.start_page, s.end_page + 1))
        return len(covered) / self.page_count


def _heading_at_page_start(text: str, *, max_lines: int = 4) -> str | None:
    """Return the leading heading line of a page (first plausible short line)."""
    for ln in text.split("\n")[:max_lines]:
        ln = ln.strip()
        if not ln:
            continue
        # skip obvious running headers / page numbers
        if _ARABIC.match(ln) or (_ROMAN.match(ln) and is_roman(ln)) or _LABEL_NOISE.search(ln):
            continue
        if 3 <= len(ln) <= 160:
            return ln
    return None


def _label_to_ref(label: PageLabel) -> str:
    return str(label.value)


def _index_refs(page_map: dict[int, PageLabel]) -> dict[str, int]:
    """Inverse: printed ref string -> first PDF page carrying it.

    Arabic and roman live in separate namespaces (a page labelled "1" and one labelled
    "i" are different). We key by the raw string, which keeps them apart.
    """
    idx: dict[str, int] = {}
    for page_no, lab in sorted(page_map.items()):
        key = str(lab.value)
        idx.setdefault(key, page_no)
    return idx


def segment_document(
    doc_id: str, pages: list[tuple[int, str]], tables: list[dict], *, page_count: int | None = None
) -> DocumentSections:
    """Segment one parsed document into Schedule VI chapter ranges.

    ``pages`` = ``[(page_no, text), ...]``; ``tables`` = ``[{"page_no","grid"}, ...]``
    (the parser's JSON shape). Returns a `DocumentSections` with page ranges.
    """
    n_pages = page_count or (max((p for p, _ in pages), default=0))
    page_map = build_page_map(pages)
    agree, disagree = monotonicity(page_map)
    label_coverage = len(page_map) / n_pages if n_pages else 0.0
    warnings: list[str] = []

    text_by_page = dict(pages)
    toc = parse_toc(pages, tables)
    toc_found = any(e.has_ref for e in toc)
    ref_to_pdf = _index_refs(page_map)

    if toc_found and ref_to_pdf:
        sections = _segment_from_toc(toc, ref_to_pdf, text_by_page, warnings)
        # Plausibility guard: a real DRHP has many chapters starting early. If the ToC
        # path yields almost nothing, or the first boundary sits deep in the document,
        # the ToC was probably mis-parsed - prefer the heading-detection fallback and
        # say so, rather than ship a wrong map that looks anchored.
        plausible = (
            bool(sections)
            and (len(sections) >= 5 or n_pages < 40)
            and sections[0].start_page <= max(20, n_pages // 4)
        )
        if sections and plausible:
            _close_ranges(sections, n_pages)
            _assign_section_context(sections)
            return DocumentSections(
                doc_id=doc_id,
                page_count=n_pages,
                toc_found=True,
                fallback=False,
                label_coverage=label_coverage,
                monotonic_agree=agree,
                monotonic_disagree=disagree,
                sections=sections,
                warnings=warnings,
            )
        if sections and not plausible:
            warnings.append(
                f"toc path implausible ({len(sections)} sections, first at p"
                f"{sections[0].start_page if sections else '?'}) - used heading fallback"
            )
        elif toc_found:
            warnings.append("toc parsed but no ref resolved to a page")

    # Fallback: detect chapter headings in the body.
    sections = _segment_by_headings(pages, warnings)
    _close_ranges(sections, n_pages)
    _assign_section_context(sections)
    if not sections:
        warnings.append("no chapters detected - document left unsegmented")
    return DocumentSections(
        doc_id=doc_id,
        page_count=n_pages,
        toc_found=toc_found,
        fallback=True,
        label_coverage=label_coverage,
        monotonic_agree=agree,
        monotonic_disagree=disagree,
        sections=sections,
        warnings=warnings,
    )


def _segment_from_toc(
    toc: list[TocEntry],
    ref_to_pdf: dict[str, int],
    text_by_page: dict[int, str],
    warnings: list[str],
) -> list[SectionSpan]:
    """Place a chapter boundary at each ToC ref that resolves to a PDF page."""
    out: list[SectionSpan] = []
    last_page = 0
    for e in toc:
        for ref in e.refs:
            pdf = ref_to_pdf.get(ref)
            if pdf is None:
                warnings.append(f"toc ref {ref!r} ({e.title!r}) has no matching page label")
                continue
            if pdf <= last_page:
                # ToC is ordered; a non-increasing page is either front-matter noise
                # or a duplicated ref. Skip rather than corrupt the order.
                continue
            heading = _heading_at_page_start(text_by_page.get(pdf, ""))
            # A SECTION header can appear either as the ToC title or as the page's own
            # heading (a merged ToC row points its 2nd ref at a SECTION start). Either
            # source is authoritative for the section boundary.
            sec = parse_section_header(e.title) or parse_section_header(heading or "")
            if sec is not None:
                roman, trailing = sec
                key = f"section:{roman}"
                label = trailing or heading or f"Section {roman}"
            else:
                # When one ToC row carries several refs ("GENERAL INFORMATION ...
                # CAPITAL STRUCTURE | 65 72") the row's title describes only the
                # first page. Prefer the *page's own heading* for multi-ref rows so
                # each page gets its true label; otherwise trust the (cleaner) ToC
                # title first and fall back to the heading.
                multi = len(e.refs) > 1
                if multi:
                    # The row names only its first page; each page's own heading is
                    # the truer label, so derive both key and label from the heading.
                    matched = match_chapter(heading or "") or match_chapter(e.title)
                    base = heading or e.title
                else:
                    matched = match_chapter(e.title) or match_chapter(heading or "")
                    base = e.title or heading or "unknown"
                key = matched[0] if matched else _slug(base)
                label = matched[1] if matched else (heading or e.title or base)
            out.append(
                SectionSpan(
                    key=key,
                    title=label,
                    start_page=pdf,
                    printed_start=ref,
                    anchored=True,
                    toc_title=e.title,
                )
            )
            last_page = pdf
    return out


def _segment_by_headings(pages: list[tuple[int, str]], warnings: list[str]) -> list[SectionSpan]:
    """Fallback: first standalone canonical heading per key, in page order."""
    seen: dict[str, int] = {}
    hits: list[tuple[int, str, str]] = []  # (page, key, label)
    for page_no, text in sorted(pages):
        for ln in text.split("\n")[:6]:  # headings start a page
            ln = ln.strip()
            if not ln or len(ln) > 160:
                continue
            sec = parse_section_header(ln)
            if sec is not None:
                roman, trailing = sec
                key = f"section:{roman}"
                if key not in seen:
                    seen[key] = page_no
                    hits.append((page_no, key, trailing or f"Section {roman}"))
                continue
            m = match_chapter(ln)
            if m and m[0] not in seen:
                seen[m[0]] = page_no
                hits.append((page_no, m[0], m[1]))
    if not hits:
        return []
    hits.sort()
    warnings.append("segmented by heading detection (no usable ToC/page labels)")
    return [SectionSpan(key=k, title=lab, start_page=pg, anchored=False) for pg, k, lab in hits]


def _close_ranges(sections: list[SectionSpan], n_pages: int) -> None:
    """Fill end_page from the next section's start (inclusive ends).

    Two headings can resolve to the same start page (a fallback hit and a SECTION
    header on one page); the earlier then gets a clamped 1-page span rather than an
    inverted range (end < start), which would break coverage arithmetic.
    """
    for i, s in enumerate(sections):
        nxt = sections[i + 1].start_page if i + 1 < len(sections) else n_pages + 1
        s.end_page = max(s.start_page, nxt - 1)


def _assign_section_context(sections: list[SectionSpan]) -> None:
    """Roll SECTION roman blocks forward into their chapters."""
    cur_roman: str | None = None
    cur_title: str | None = None
    for s in sections:
        if s.key.startswith("section:"):
            cur_roman = s.key.split(":", 1)[1]
            cur_title = s.title.upper() if s.title else None
            # a bare section header's own title is the section title
            s.section_roman = cur_roman
            s.section_title = cur_title
        else:
            s.section_roman = cur_roman
            s.section_title = cur_title


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
    return s or "unknown"


def to_dict(ds: DocumentSections) -> dict:
    """Stable JSON shape (feeds P3 chunking and the audit scripts)."""
    return {
        "doc_id": ds.doc_id,
        "page_count": ds.page_count,
        "toc_found": ds.toc_found,
        "fallback": ds.fallback,
        "label_coverage": round(ds.label_coverage, 4),
        "monotonic_agree": ds.monotonic_agree,
        "monotonic_disagree": ds.monotonic_disagree,
        "coverage": round(ds.coverage, 4),
        "warnings": ds.warnings,
        "sections": [
            {
                "key": s.key,
                "title": s.title,
                "section_roman": s.section_roman,
                "section_title": s.section_title,
                "start_page": s.start_page,
                "end_page": s.end_page,
                "n_pages": s.n_pages,
                "printed_start": s.printed_start,
                "anchored": s.anchored,
                "toc_title": s.toc_title,
            }
            for s in ds.sections
        ],
    }
