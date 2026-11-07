"""R2 consistency: drawn berths = title-block persons = SP suffix = breakdown total."""
import pytest

from src.engine.rules.r2 import evaluate
from src.extract.dana_accommodation import extract_accommodation
from tests.test_accommodation import SAMPLE


@pytest.fixture(scope='module')
def acc():
    return extract_accommodation(SAMPLE)


def by_name(result):
    return {i.name: i for i in result.inputs}


def test_dana_v_38_equals_38_passes(acc):
    r = evaluate(acc)
    assert r.verdict == 'PASS'
    assert r.mode == 'ASSESSMENT'
    assert r.measured_value == 38 and r.margin == 0
    assert r.missing_inputs == ()
    assert all(i.status == 'CONFIRMED' for i in r.inputs)
    assert {'drawn_berths', 'title_block_persons', 'sp_suffix', 'breakdown_total'} <= set(by_name(r))
    assert r.clause == 'R2 consistency specification v1'
    assert r.rule_source == 'R2-SPEC-v1'
    assert r.evidence and r.drawing_location.quote == 'ACCOMMODATION FOR 38 PERSONS'
    assert '18 * 1 + 10 * 2 = 38' in r.arithmetic


def test_37_drawn_berths_versus_38_stated_fails_citing_both_sources(acc):
    fewer = acc.model_copy(update={'berth_labels': tuple(
        b for b in acc.berth_labels if b.capacity == 2 or b is not next(x for x in acc.berth_labels if x.capacity == 1))})
    assert fewer.drawn_berths == 37
    r = evaluate(fewer)
    assert r.verdict == 'FAIL'
    assert r.margin == -1
    assert '37' in r.arithmetic and '38' in r.arithmetic
    quotes = {e.quote for e in r.evidence}
    assert 'ACCOMMODATION FOR 38 PERSONS' in quotes and '1 PERS.' in quotes
    assert any('discrepancy' in w.lower() or 'inconsistent' in w.lower() for w in r.warnings)


def test_sp_suffix_disagreement_fails(acc):
    sp = acc.sp_persons.model_copy(update={'value': 36})
    assert evaluate(acc.model_copy(update={'sp_persons': sp})).verdict == 'FAIL'


@pytest.mark.parametrize('field', ['title_block_persons', 'sp_persons'])
def test_missing_fact_is_not_evaluable_and_listed(acc, field):
    r = evaluate(acc.model_copy(update={field: None}))
    assert r.verdict == 'NOT_EVALUABLE'
    assert r.measured_value is None
    assert r.missing_inputs
    assert r.evidence


def test_no_berth_labels_or_no_breakdown_is_not_evaluable(acc):
    assert evaluate(acc.model_copy(update={'berth_labels': ()})).verdict == 'NOT_EVALUABLE'
    r = evaluate(acc.model_copy(update={'cabin_breakdown': ()}))
    assert r.verdict == 'NOT_EVALUABLE' and 'breakdown_total' in r.missing_inputs


def test_fail_is_inconsistency_not_regulatory_violation(acc):
    sp = acc.sp_persons.model_copy(update={'value': 40})
    r = evaluate(acc.model_copy(update={'sp_persons': sp}))
    assert 'not a regulatory' in r.applicability_reason.lower()
