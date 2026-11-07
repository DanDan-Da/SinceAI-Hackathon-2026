"""R2 extraction: drawn berths, title-block persons, SP suffix and cabin breakdown."""
import json
from pathlib import Path

import pytest

from src.extract.dana_accommodation import extract_accommodation
from src.extract.dana_v import ExtractionError

SAMPLE = Path(__file__).parents[1] / 'data/samples/dana-v.pdf'
GOLDEN = json.loads((Path(__file__).parent / 'golden/dana-v-accommodation.json').read_text(encoding='utf-8'))


@pytest.fixture(scope='module')
def acc():
    return extract_accommodation(SAMPLE)


def test_matches_independent_golden(acc):
    assert acc.sha256 == GOLDEN['sha256']
    caps = [b.capacity for b in acc.berth_labels]
    assert caps.count(1) == GOLDEN['single_labels']
    assert caps.count(2) == GOLDEN['double_labels']
    assert acc.drawn_berths == GOLDEN['drawn_berths']
    assert acc.title_block_persons.value == GOLDEN['title_block_persons']
    assert acc.sp_persons.value == GOLDEN['sp_suffix']
    groups = {(g.deck, g.kind): g.count for g in acc.cabin_breakdown}
    assert groups == {('SHELTER', 'single'): 6, ('SHELTER', 'double'): 10, ('FORECASTLE', 'single'): 12}
    assert acc.breakdown_total == GOLDEN['breakdown_total']


def test_every_fact_has_a_verbatim_quote_and_real_location(acc):
    assert acc.title_block_persons.evidence.quote == 'ACCOMMODATION FOR 38 PERSONS'
    assert acc.title_block_persons.evidence.bbox == pytest.approx(tuple(GOLDEN['title_block_persons_bbox']), abs=1)
    assert 'SP38' in acc.sp_persons.evidence.quote
    for g in acc.cabin_breakdown:
        assert g.evidence.quote and g.evidence.bbox
    for b in acc.berth_labels:
        assert b.evidence.quote in ('1 PERS.', '2 PERS.')
        assert b.evidence.sha256 == GOLDEN['sha256']
        assert b.evidence.page == 1


def test_berth_labels_are_distinct_locations(acc):
    assert len({b.evidence.bbox for b in acc.berth_labels}) == len(acc.berth_labels) == 28


def test_non_dana_pdf_is_rejected(tmp_path):
    import pymupdf
    pdf = tmp_path / 'blank.pdf'
    doc = pymupdf.open()
    doc.new_page()
    doc.save(pdf)
    with pytest.raises(ExtractionError):
        extract_accommodation(pdf)
