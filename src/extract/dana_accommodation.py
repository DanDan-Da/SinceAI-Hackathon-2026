"""Read-only Dana V accommodation facts for R2. Text lines only, no LLM; every fact keeps its quote."""
import hashlib
import re
from pathlib import Path
from typing import Annotated, Literal

import pymupdf
from pydantic import Field

from src.engine.model import Evidence, StrictModel
from src.extract.dana_v import ExtractionError


class IntFact(StrictModel):
    value: Annotated[int, Field(gt=0)]
    evidence: Evidence


class BerthLabel(StrictModel):
    capacity: Literal[1, 2]
    evidence: Evidence


class CabinGroup(StrictModel):
    deck: Literal['SHELTER', 'FORECASTLE']
    kind: Literal['single', 'double']
    count: Annotated[int, Field(gt=0)]
    evidence: Evidence


class DanaAccommodation(StrictModel):
    document: str
    sha256: str
    page: int = 1
    berth_labels: tuple[BerthLabel, ...]
    title_block_persons: IntFact | None
    sp_persons: IntFact | None
    cabin_breakdown: tuple[CabinGroup, ...]
    issues: tuple[str, ...] = ()

    @property
    def drawn_berths(self) -> int:
        return sum(b.capacity for b in self.berth_labels)

    @property
    def breakdown_total(self) -> int:
        return sum(g.count * (2 if g.kind == 'double' else 1) for g in self.cabin_breakdown)


def _lines(page):
    out = []
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines', []):
            text = ' '.join(s['text'] for s in line['spans']).strip()
            if text:
                out.append((text, tuple(line['bbox'])))
    return out


def extract_accommodation(path: Path) -> DanaAccommodation:
    path = Path(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with pymupdf.open(path) as document:
        if len(document) != 1:
            raise ExtractionError('Dana V adapter expects a single-page general arrangement')
        lines = _lines(document[0])

    def evidence(text, bbox):
        # The quote is the source text line itself, never reformatted.
        return Evidence(document=path.name, sha256=digest, page=1, bbox=bbox, method='text',
                        quote=text, confidence=.95)

    if not any(t.startswith('ACCOMMODATION FOR') for t, _ in lines) and \
            not any(re.fullmatch(r'[12]\s*PERS\.?', t) for t, _ in lines):
        raise ExtractionError('No Dana V accommodation text found')

    labels, seen = [], set()
    for text, bbox in lines:
        m = re.fullmatch(r'([12])\s*PERS\.?', text)
        if m and bbox not in seen:
            seen.add(bbox)
            labels.append(BerthLabel(capacity=int(m[1]), evidence=evidence(text, bbox)))

    def unique(pattern, source=None):
        hits = [(m, t, b) for t, b in lines for m in [re.fullmatch(pattern, t)] if m]
        return hits[0] if len(hits) == 1 else None

    issues = []
    hit = unique(r'ACCOMMODATION FOR (\d+) PERSONS')
    title = IntFact(value=int(hit[0][1]), evidence=evidence(hit[1], hit[2])) if hit else None
    if title is None:
        issues.append('Title-block persons not found uniquely')
    sp_lines = [(re.search(r'\bSP(\d+)\b', t), t, b) for t, b in lines if 'Special Service' in t]
    sp_lines = [h for h in sp_lines if h[0]]
    sp = IntFact(value=int(sp_lines[0][0][1]), evidence=evidence(sp_lines[0][1], sp_lines[0][2])) \
        if len(sp_lines) == 1 else None
    if sp is None:
        issues.append('SP suffix not found uniquely in the class notation')

    groups = []
    for text, bbox in lines:
        deck = re.fullmatch(r"(SHELTER|FO'C'SLE) DECK:?\s*(.*)", text)
        if not deck:
            continue
        name = 'SHELTER' if deck[1] == 'SHELTER' else 'FORECASTLE'
        rest, box = deck[2], bbox
        if not rest:  # count sits in a separate text line on the same row
            same = [(t, b) for t, b in lines if abs(b[1] - bbox[1]) < 3 and b[0] > bbox[2] - 1]
            if len(same) == 1:
                rest, box = same[0][0], (bbox[0], min(bbox[1], same[0][1][1]),
                                         same[0][1][2], max(bbox[3], same[0][1][3]))
        quote = text if deck[2] else f'{text} {rest}'
        for count, kind in re.findall(r'(\d+)\s+(SINGLE|DOUBLE)', rest):
            groups.append(CabinGroup(deck=name, kind=kind.lower(), count=int(count),
                                     evidence=evidence(quote, box)))
    if not groups:
        issues.append('Cabin breakdown not found')
    return DanaAccommodation(document=path.name, sha256=digest, berth_labels=tuple(labels),
                             title_block_persons=title, sp_persons=sp,
                             cabin_breakdown=tuple(groups), issues=tuple(issues))
