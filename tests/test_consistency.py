"""R3 engine: `kind: consistency` rules compare one quantity across the documents of one ship."""
import pytest

from src.engine.consistency import Claim, check_consistency
from src.engine.loader import Rule
from src.engine.model import Evidence

SHA = 'a' * 64


def ev(doc, page, quote, method='text'):
    return Evidence(document=doc, sha256=SHA, page=page, bbox=(10, 10, 50, 20), method=method, quote=quote, confidence=.9)


def claim(quantity, value, doc, page=1, assumed=False, unit='persons', **kw):
    return Claim(quantity=quantity, value=value, unit=unit, document=doc, assumed=assumed,
                 evidence=ev(f'{doc}.pdf', page, f'{quantity} {value}'), **kw)


def rule(**changes):
    data = dict(
        id='R3', title='Cross-document conflicts', kind='consistency', clause='R3 consistency specification v1',
        edition='R3 spec v1', source_ids=('R3-SPEC-v1',), applicability='any ship with two documents',
        source_text='the same quantity stated in two documents must agree',
        quantities=[{'name': 'crew', 'title': 'Crew', 'unit': 'persons'},
                    {'name': 'loa', 'title': 'Length overall', 'unit': 'm', 'tolerance': 0.01},
                    {'name': 'speed', 'title': 'Speed', 'unit': 'kn'}],
        precedence=['spec', 'ga'], precedence_basis='spec sec 1.1: the specification prevails over the GA',
        distinct_pairs=[{'a': 'lbp', 'b': 'lwl', 'note': 'different lengths, confirm definitions'}])
    data.update(changes)
    return Rule.model_validate(data)


def one(report, quantity):
    return next(r for r in report.results if r.rule_id == f'R3.{quantity}')


def test_agreement_in_two_documents_is_a_verified_pass():
    r = one(check_consistency(rule(), [claim('crew', 4, 'spec'), claim('crew', 4, 'ga')]), 'crew')
    assert r.outcome == 'PASS' and r.finding.verdict == 'PASS'
    assert {e.document for e in r.finding.evidence} == {'spec.pdf', 'ga.pdf'}
    assert r.finding.margin == 0


def test_conflict_between_verified_facts_is_a_verified_fail_citing_both_sources():
    r = one(check_consistency(rule(), [claim('crew', 2, 'spec', 14), claim('crew', 4, 'ga', 72)]), 'crew')
    assert r.outcome == 'FAIL' and r.finding.verdict == 'FAIL'
    assert r.finding.margin == -2
    assert 'spec' in r.finding.arithmetic and 'ga' in r.finding.arithmetic
    assert '2' in r.finding.arithmetic and '4' in r.finding.arithmetic
    assert {(e.document, e.page) for e in r.finding.evidence} == {('spec.pdf', 14), ('ga.pdf', 72)}


def test_every_disagreeing_pair_is_listed():
    claims = [claim('speed', 16, 'spec', unit='kn'), claim('speed', 16, 'ga', unit='kn'),
              claim('speed', 12, 'weight', unit='kn')]
    r = one(check_consistency(rule(), claims), 'speed')
    pairs = [s for s in r.finding.arithmetic_steps if 'disagrees' in s]
    assert len(pairs) == 2           # weight vs spec, weight vs ga; spec and ga agree
    assert all('weight' in s for s in pairs)


def test_conflict_with_an_assumed_value_is_only_provisional():
    r = one(check_consistency(rule(), [claim('crew', 2, 'spec'), claim('crew', 4, 'ga', assumed=True)]), 'crew')
    assert r.outcome == 'PROVISIONAL_FAIL'
    assert r.finding.verdict == 'NOT_EVALUABLE' and r.finding.provisional.outcome == 'FAIL'
    assert r.finding.missing_inputs and r.finding.settle_with


def test_agreement_with_an_assumed_value_is_only_provisional_pass():
    r = one(check_consistency(rule(), [claim('crew', 4, 'spec'), claim('crew', 4, 'ga', assumed=True)]), 'crew')
    assert r.outcome == 'PROVISIONAL_PASS' and r.finding.verdict == 'NOT_EVALUABLE'


def test_a_single_source_is_never_a_silent_pass():
    r = one(check_consistency(rule(), [claim('crew', 4, 'ga')]), 'crew')
    assert r.outcome == 'PROVISIONAL_PASS' and r.finding.verdict == 'NOT_EVALUABLE'
    assert 'not cross-checked' in r.finding.arithmetic


def test_quantity_without_any_claim_is_named_not_dropped():
    report = check_consistency(rule(), [claim('crew', 4, 'ga')])
    assert set(report.no_claims) == {'loa', 'speed'}
    assert not any(r.rule_id in ('R3.loa', 'R3.speed') for r in report.results)


def test_tolerance_absorbs_rounding_but_not_real_differences():
    near = check_consistency(rule(), [claim('loa', 19.5, 'spec', unit='m'), claim('loa', 19.504, 'ga', unit='m')])
    assert one(near, 'loa').outcome == 'PASS'
    far = check_consistency(rule(), [claim('loa', 19.5, 'spec', unit='m'), claim('loa', 19.6, 'ga', unit='m')])
    assert one(far, 'loa').outcome == 'FAIL'


def test_unit_mismatch_between_claims_is_rejected_not_compared():
    with pytest.raises(ValueError, match='unit'):
        check_consistency(rule(), [claim('crew', 4, 'spec'), claim('crew', 4, 'ga', unit='count')])


def test_precedence_names_the_controlling_document_without_deciding_for_it():
    r = one(check_consistency(rule(), [claim('crew', 2, 'spec'), claim('crew', 4, 'ga')]), 'crew')
    assert r.outcome == 'FAIL'                       # precedence never turns a conflict into a pass
    assert any('spec' in w and 'prevails' in w for w in r.finding.warnings)


def test_distinct_quantities_are_reported_as_a_check_not_a_conflict():
    claims = [claim('lbp', 18.65, 'weight', unit='m'), claim('lwl', 17.40, 'spec', unit='m')]
    report = check_consistency(rule(), claims)
    r = one(report, 'lbp_vs_lwl')
    assert r.outcome == 'CHECK' and r.finding.verdict == 'NOT_EVALUABLE'
    assert any('not a conflict' in w for w in r.finding.warnings)
    assert {e.document for e in r.finding.evidence} == {'weight.pdf', 'spec.pdf'}


def test_claim_of_an_unlisted_quantity_is_rejected():
    with pytest.raises(ValueError, match='not declared'):
        check_consistency(rule(), [claim('colour', 1, 'spec')])
