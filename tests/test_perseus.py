"""PERSEUS 6790.4 fact extraction for R3. Golden values were read by hand from the PDF (see docs/R3.md)."""
from pathlib import Path

import pymupdf
import pytest

from src.extract.dana_v import ExtractionError
from src.extract.perseus import extract_perseus, locate_quote

PDF = Path(__file__).parents[1] / 'designs' / '6790.4_Final.pdf'
pytestmark = pytest.mark.skipif(not PDF.exists(), reason='run scripts/fetch_designs.sh first')


@pytest.fixture(scope='module')
def facts():
    return extract_perseus(PDF)


def pick(facts, quantity, document):
    return [c for c in facts.claims if c.quantity == quantity and c.document == document]


# (quantity, document, value, page) hand-verified against the PDF
GOLDEN = [
    ('crew', 'spec', 2, 14), ('crew', 'ga', 4, 72), ('crew', 'weight_estimate', 4, 99),
    ('persons_total', 'spec', 8, 14), ('persons_total', 'ga', 12, 72), ('persons_total', 'weight_estimate', 12, 99),
    ('speed', 'spec', 16, 14), ('speed', 'ga', 16, 72), ('speed', 'weight_estimate', 12, 99),
    ('liferaft_count', 'spec', 2, 28), ('liferaft_count', 'weight_estimate', 4, 105),
    ('liferaft_capacity_each', 'spec', 15, 28), ('liferaft_capacity_each', 'weight_estimate', 6, 105),
    ('liferaft_capacity_total', 'spec', 30, 28), ('liferaft_capacity_total', 'weight_estimate', 24, 105),
    ('loa', 'spec', 19.5, 14), ('loa', 'ga', 19.5, 72), ('loa', 'weight_estimate', 19.5, 99),
    ('beam', 'spec', 6.7, 14), ('beam', 'ga', 6.7, 72), ('beam', 'weight_estimate', 6.7, 99),
    ('depth', 'spec', 3.2, 14), ('depth', 'ga', 3.2, 72), ('depth', 'weight_estimate', 3.2, 99),
    ('lwl', 'spec', 17.4, 14), ('lbp', 'weight_estimate', 18.65, 99),
]


@pytest.mark.parametrize('quantity,document,value,page', GOLDEN)
def test_golden_value_and_page(facts, quantity, document, value, page):
    (c,) = pick(facts, quantity, document)
    assert c.value == pytest.approx(value)
    assert c.evidence.page == page
    assert c.evidence.bbox is not None and c.evidence.quote


def test_every_text_quote_is_found_verbatim_in_the_source_page(facts):
    with pymupdf.open(PDF) as doc:
        for c in facts.claims:
            if c.evidence.method in ('text', 'table'):
                page_text = ' '.join(doc[c.evidence.page - 1].get_text().split())
                assert ' '.join(c.evidence.quote.split()) in page_text, c


def test_text_bbox_really_contains_the_quoted_text(facts):
    with pymupdf.open(PDF) as doc:
        for c in facts.claims:
            if c.evidence.method in ('text', 'table'):
                words = doc[c.evidence.page - 1].get_textbox(pymupdf.Rect(c.evidence.bbox) + (-2, -2, 2, 2))
                assert ' '.join(c.evidence.quote.split()).split()[-1] in words, c


def test_ga_page_has_no_text_layer_so_its_facts_are_hand_read_and_labelled_so(facts):
    ga = [c for c in facts.claims if c.document == 'ga']
    assert ga and all(c.evidence.method == 'user_input' and c.evidence.page == 72 for c in ga)
    with pymupdf.open(PDF) as doc:
        assert doc[71].get_text().strip() == ''


def test_derived_values_carry_their_arithmetic(facts):
    assert pick(facts, 'liferaft_capacity_total', 'spec')[0].derivation == '2 x 15'
    assert pick(facts, 'liferaft_capacity_total', 'weight_estimate')[0].derivation == '4 x 6'
    assert pick(facts, 'persons_total', 'weight_estimate')[0].derivation == '4 + 8'
    assert pick(facts, 'persons_total', 'ga')[0].derivation == '4 + (4+4)'


def test_precedence_clause_is_quoted_from_spec_section_1_1(facts):
    e = facts.precedence
    assert e.page == 10 and 'Specification shall prevail' in e.quote


def test_quote_that_is_not_in_the_page_is_rejected():
    with pymupdf.open(PDF) as doc:
        with pytest.raises(ExtractionError, match='not found'):
            locate_quote(doc[13], 'the crew is defined to be 7 persons')


def test_ambiguous_quote_is_rejected_unless_anchored():
    with pymupdf.open(PDF) as doc:
        page = doc[104]
        with pytest.raises(ExtractionError, match='ambiguous'):
            locate_quote(page, '4,0')
        assert locate_quote(page, '4,0', near='automatic inflatable life raft 6 persons')


def test_anchor_on_a_different_row_is_rejected():
    with pymupdf.open(PDF) as doc:
        with pytest.raises(ExtractionError, match='same row'):
            locate_quote(doc[98], '6,70', near='SPEED')


def test_a_different_pdf_is_refused(tmp_path):
    other = tmp_path / 'x.pdf'
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), 'not perseus')
        doc.save(other)
    with pytest.raises(ExtractionError):
        extract_perseus(other)
