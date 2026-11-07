"""PERSEUS 6790.4 facts for R3 (cross-document conflicts). Read-only; no LLM.

Three documents live in the one PDF: the specification (text, pp.10-28), the general arrangement (p.72, vector
drawing with NO text layer) and the weight estimate (pp.99-105, rotated table text). Text facts are located by
quote-or-reject: the quote must occur in the page text, exactly once (or be anchored to a label on the same row),
and its bbox is the match rectangle. The GA facts are read by eye from the drawing's MAIN CHARACTERISTICS block and
carry method=user_input with a hand-measured bbox, so they are never presented as extracted text.
"""
import hashlib
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from src.engine.consistency import Claim
from src.engine.model import BBox, Evidence
from src.extract.dana_v import ExtractionError

SPEC, GA, WEIGHT = 'spec', 'ga', 'weight_estimate'
GA_PAGE = 72
# bbox (PDF points) of each row of the GA "MAIN CHARACTERISTICS" block, measured on an 8x render of page 72.
GA_ROWS: dict[str, tuple[str, BBox]] = {
    'LOA': ('LOA: 19.5 m', (468.5, 605.0, 541.5, 611.0)),
    'B': ('B: 6.7 m', (468.5, 612.5, 541.5, 618.0)),
    'D': ('D: 3.2 m', (468.5, 620.0, 541.5, 625.5)),
    'Speed': ('Speed: 16 knots', (468.5, 632.8, 541.5, 639.4)),
    'Crew': ('Crew: 4', (468.5, 641.5, 541.5, 646.8)),
    'Scientists': ('Scientists: 4+4', (468.5, 647.2, 541.5, 653.8)),
}


@dataclass(frozen=True)
class PerseusFacts:
    document: str
    sha256: str
    claims: tuple[Claim, ...]
    precedence: Evidence            # spec 1.1: "Specification shall prevail"


def _norm(text: str) -> str:
    return ' '.join(text.split())


def _union(rects) -> BBox:
    r = pymupdf.Rect(rects[0])
    for x in rects[1:]:
        r |= pymupdf.Rect(x)
    return (r.x0, r.y0, r.x1, r.y1)


def _same_row(a: pymupdf.Rect, b: pymupdf.Rect) -> bool:
    """Label and value share a row: y-ranges overlap for horizontal text, x-ranges for rotated (vertical) text."""
    if b.height > b.width * 2:
        return min(a.x1, b.x1) - max(a.x0, b.x0) > 0
    return min(a.y1, b.y1) - max(a.y0, b.y0) > 0


def locate_quote(page, quote: str, near: str | None = None) -> BBox:
    """Quote-or-reject. The (whitespace-normalised) quote must be in the page text; a repeated quote needs `near`,
    a label on the same row. Returns the bbox of the match."""
    if _norm(quote) not in _norm(page.get_text()):
        raise ExtractionError(f'quote not found on page {page.number + 1}: {quote!r}')
    hits = page.search_for(quote)
    if not hits:
        raise ExtractionError(f'quote not found on page {page.number + 1}: {quote!r}')
    if near is None:
        if _norm(page.get_text()).count(_norm(quote)) > 1:
            raise ExtractionError(f'ambiguous quote on page {page.number + 1}: {quote!r} (anchor it with near=)')
        return _union(hits)       # one match may be several line fragments
    labels = page.search_for(near)
    if not labels:
        raise ExtractionError(f'anchor label not found on page {page.number + 1}: {near!r}')
    label = labels[0]
    row = [h for h in hits if _same_row(h, label)]
    if not row:
        raise ExtractionError(f'quote {quote!r} is not on the same row as {near!r} on page {page.number + 1}')
    best = min(row, key=lambda h: ((h.x0 + h.x1 - label.x0 - label.x1) ** 2 + (h.y0 + h.y1 - label.y0 - label.y1) ** 2))
    return _union([best])


def extract_perseus(path: Path) -> PerseusFacts:
    path = Path(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with pymupdf.open(path) as doc:
        if len(doc) != 148 or '1.7 Crew' not in doc[13].get_text() or 'PERSEUS' not in doc[13].get_text():
            raise ExtractionError('not the PERSEUS 6790.4 specification (expected 148 pages, 1.7 Crew on p.14)')
        if doc[GA_PAGE - 1].get_text().strip():
            raise ExtractionError('PERSEUS GA page 72 now has a text layer: the hand-read bboxes no longer apply')
        claims: list[Claim] = []

        def text_ev(page_no, quote, near=None, method='text', conf=.95) -> Evidence:
            bbox = locate_quote(doc[page_no - 1], quote, near)
            return Evidence(document=path.name, sha256=digest, page=page_no, bbox=bbox, method=method,
                            quote=quote, confidence=conf)

        def add(quantity, value, unit, document, evidence, derivation=None, revision=None):
            claims.append(Claim(quantity=quantity, value=value, unit=unit, document=document, evidence=evidence,
                                derivation=derivation, revision=revision))

        # --- specification (Deliverable 7.4) ---
        for q, v, quote in (('loa', 19.5, 'Length overall (LOA) 19. 50 m'), ('beam', 6.7, 'Maximum beam at deck 6.70 m'),
                            ('depth', 3.2, 'Depth 3.20 m'), ('lwl', 17.4, 'Length at waterline 17.40 m')):
            add(q, v, 'm', SPEC, text_ev(14, quote))
        add('crew', 2, 'persons', SPEC, text_ev(14, 'crew is defined to be 2 persons'))
        # "8 pax. total" sits under the heading "Total Number of Persons on board": read as all persons aboard.
        add('persons_total', 8, 'persons', SPEC, text_ev(14, '8 pax. total', conf=.85))
        add('speed', 16, 'kn', SPEC, text_ev(14, 'speed of 16 Knots'))
        raft = text_ev(28, 'Two (2) life rafts of capacity 15 persons each')
        add('liferaft_count', 2, 'count', SPEC, raft)
        add('liferaft_capacity_each', 15, 'persons', SPEC, raft)
        add('liferaft_capacity_total', 30, 'persons', SPEC, raft, derivation='2 x 15')

        # --- weight estimate (rotated table text; each value is anchored to its row label) ---
        for q, v, unit, quote, label in (('loa', 19.5, 'm', '19,50', 'LENGHT OVER ALL'), ('beam', 6.7, 'm', '6,70', 'BEAM MOULDED'),
                                         ('depth', 3.2, 'm', '3,20', 'DEPTH (AT SIDE'), ('lbp', 18.65, 'm', '18,65', 'LENGHT BETW. PB'),
                                         ('speed', 12, 'kn', '12.0 knots', 'SPEED')):
            add(q, v, unit, WEIGHT, text_ev(99, quote, near=label))
        crew = text_ev(99, '4+8', near='CREW')           # "CREW ... 4+8" = 4 crew + 8 scientists (matches the GA's 4 + 4+4)
        add('crew', 4, 'persons', WEIGHT, crew, derivation='first term of 4+8')
        add('persons_total', 12, 'persons', WEIGHT, crew, derivation='4 + 8')
        label = 'automatic inflatable life raft 6 persons'
        add('liferaft_capacity_each', 6, 'persons', WEIGHT, text_ev(105, label))
        add('liferaft_count', 4, 'count', WEIGHT, text_ev(105, '4,0', near=label, method='table'))
        add('liferaft_capacity_total', 24, 'persons', WEIGHT, text_ev(105, label), derivation='4 x 6')

        # --- general arrangement (p.72, no text layer: read by eye from the MAIN CHARACTERISTICS block) ---
        def ga_ev(*rows) -> Evidence:
            quote = ' / '.join(GA_ROWS[r][0] for r in rows)
            return Evidence(document=path.name, sha256=digest, page=GA_PAGE, bbox=_union([GA_ROWS[r][1] for r in rows]),
                            method='user_input', quote=quote, confidence=.85)

        add('loa', 19.5, 'm', GA, ga_ev('LOA'))
        add('beam', 6.7, 'm', GA, ga_ev('B'))
        add('depth', 3.2, 'm', GA, ga_ev('D'))
        add('speed', 16, 'kn', GA, ga_ev('Speed'))
        add('crew', 4, 'persons', GA, ga_ev('Crew'))
        add('persons_total', 12, 'persons', GA, ga_ev('Crew', 'Scientists'), derivation='4 + (4+4)')

        precedence = text_ev(10, 'Specification shall prevail')
    return PerseusFacts(document=path.name, sha256=digest, claims=tuple(claims), precedence=precedence)
