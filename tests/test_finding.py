"""Contract tests: reject unsupported findings; retain evidence through JSON."""
import importlib

import pytest
from pydantic import ValidationError


def models():
    assert importlib.util.find_spec('src.engine.model') is not None, 'typed finding contract is missing'
    return importlib.import_module('src.engine.model')


def evidence(m):
    return m.Evidence(document='sample.pdf', sha256='a' * 64, page=1,
                      bbox=(10, 20, 30, 40), method='text', quote='WT', frame=102)


def finding(m, **changes):
    values = dict(rule_id='R1', verdict='PASS', clause='SOLAS II-1/12.1',
                  rule_edition='MSC.216(82), 2006', rule_source='SOLAS-R1', source_grade='primary',
                  measured_value=6.2, unit='m', limit='3.37 <= d <= 6.37 m',
                  arithmetic='67.40 - 102 * 0.60 = 6.20 m', applicability_reason='Explicit demo assumption',
                  evidence=(evidence(m),), confidence=0.95)
    return m.Finding(**(values | changes))


def test_finding_json_retains_rule_and_drawing_location():
    m = models()
    result = finding(m)
    restored = m.Finding.model_validate_json(result.model_dump_json())
    assert restored.verdict == 'PASS'
    assert restored.evidence[0].frame == 102
    assert restored.evidence[0].bbox == (10, 20, 30, 40)
    assert restored.rule_edition == 'MSC.216(82), 2006'


@pytest.mark.parametrize('changes', [dict(evidence=()), dict(confidence=1.2),
                                     dict(measured_value=float('nan')), dict(rule_edition='')])
def test_finding_rejects_missing_evidence_or_invalid_values(changes):
    m = models()
    with pytest.raises(ValidationError):
        finding(m, **changes)


def test_text_evidence_requires_quote_and_location():
    m = models()
    with pytest.raises(ValidationError):
        m.Evidence(document='sample.pdf', sha256='a'*64, page=1, method='text')


def test_missing_data_status_is_available_to_all_rule_owners():
    m = models()
    result = finding(m, verdict='NOT_EVALUABLE', measured_value=None, arithmetic='L is missing')
    assert result.verdict == 'NOT_EVALUABLE'


# --- Finding v2: mode, input provenance and the ASSESSMENT gate ---

def confirmed(m, name='frame_spacing', value=0.6):
    return m.Input(name=name, value=value, unit='m', status='CONFIRMED', source=evidence(m))


def assumed(m, name='statutory_length'):
    return m.Input(name=name, value=67.4, unit='m', status='ASSUMED', source=evidence(m),
                   note='Approximated by drawing LPP')


def missing(m, name='freeboard_draught'):
    return m.Input(name=name, value=None, unit='m', status='MISSING')


def test_default_mode_is_assessment():
    assert finding(models()).mode == 'ASSESSMENT'


def test_confirmed_input_requires_a_source_and_value():
    m = models()
    with pytest.raises(ValidationError):
        m.Input(name='L', value=67.4, unit='m', status='CONFIRMED')
    with pytest.raises(ValidationError):
        m.Input(name='L', value=None, unit='m', status='CONFIRMED', source=evidence(m))


def test_missing_input_cannot_carry_a_value_and_assumed_needs_one():
    m = models()
    with pytest.raises(ValidationError):
        m.Input(name='L', value=67.4, unit='m', status='MISSING')
    with pytest.raises(ValidationError):
        m.Input(name='L', value=None, unit='m', status='ASSUMED')


@pytest.mark.parametrize('verdict', ['PASS', 'FAIL', 'WARN'])
@pytest.mark.parametrize('blocker', [assumed, missing])
def test_assessment_with_assumed_or_missing_required_input_cannot_decide(verdict, blocker):
    m = models()
    with pytest.raises(ValidationError, match='NOT_EVALUABLE'):
        finding(m, verdict=verdict, inputs=(confirmed(m), blocker(m)),
                missing_inputs=(blocker(m).name,))


def test_assessment_not_evaluable_must_list_every_blocking_input():
    m = models()
    inputs = (confirmed(m), assumed(m), missing(m))
    with pytest.raises(ValidationError, match='missing_inputs'):
        finding(m, verdict='NOT_EVALUABLE', measured_value=None, inputs=inputs,
                missing_inputs=('statutory_length',))
    ok = finding(m, verdict='NOT_EVALUABLE', measured_value=None, inputs=inputs,
                 missing_inputs=('statutory_length', 'freeboard_draught', 'Calibration residual too high'))
    assert ok.missing_inputs[-1] == 'Calibration residual too high'


def test_optional_assumed_input_does_not_block_assessment():
    m = models()
    optional = assumed(m).model_copy(update={'required': False})
    assert finding(m, inputs=(confirmed(m), optional)).verdict == 'PASS'


def test_assessment_with_all_inputs_confirmed_may_pass():
    m = models()
    result = finding(m, inputs=(confirmed(m), confirmed(m, 'statutory_length', 67.4)))
    assert result.verdict == 'PASS'
    assert result.missing_inputs == ()


def test_benchmark_may_decide_on_assumed_inputs_but_not_on_missing_ones():
    m = models()
    result = finding(m, mode='BENCHMARK', inputs=(confirmed(m), assumed(m)))
    assert result.verdict == 'PASS'
    with pytest.raises(ValidationError, match='NOT_EVALUABLE'):
        finding(m, mode='BENCHMARK', inputs=(confirmed(m), missing(m)),
                missing_inputs=('freeboard_draught',))


def test_not_applicable_is_allowed_regardless_of_inputs():
    m = models()
    result = finding(m, verdict='NOT_APPLICABLE', measured_value=None, inputs=(missing(m),))
    assert result.verdict == 'NOT_APPLICABLE'


def test_v2_fields_round_trip_through_json():
    m = models()
    result = finding(m, mode='BENCHMARK', inputs=(confirmed(m), assumed(m)),
                     arithmetic_steps=('d = 67.40 - 102 * 0.60', 'd = 6.20 m'),
                     drawing_location=evidence(m))
    restored = m.Finding.model_validate_json(result.model_dump_json())
    assert restored == result
    assert restored.inputs[1].status == 'ASSUMED'
    assert restored.drawing_location.frame == 102


# --- Finding v2.1: RANGE inputs, conditional outcome, located-or-noted user input ---

def test_user_input_evidence_may_be_a_note_without_drawing_location():
    m = models()
    ev = m.Evidence(document='ships/x.yaml', sha256='b' * 64, page=1, method='user_input',
                    quote='Meyer, Sat 10:30')
    assert ev.bbox is None and ev.frame is None
    with pytest.raises(ValidationError):
        m.Evidence(document='ships/x.yaml', sha256='b' * 64, page=1, method='user_input')


def range_input(m, name='bulb_projection'):
    return m.Input(name=name, value='0..4 m', unit='m', status='RANGE', range=(0.0, 4.0),
                   source=evidence(m))


def test_range_input_needs_a_range_or_candidates_and_a_source():
    m = models()
    with pytest.raises(ValidationError):
        m.Input(name='x', value='?', status='RANGE', source=evidence(m))
    with pytest.raises(ValidationError):
        m.Input(name='x', value='0..4', status='RANGE', range=(0.0, 4.0))
    ok = m.Input(name='frame_zero', value='AP|FP', status='RANGE', candidates=('AP', 'FP'),
                 source=evidence(m))
    assert ok.candidates == ('AP', 'FP')


def test_range_input_does_not_block_a_verdict_proven_over_the_whole_range():
    m = models()
    assert finding(m, inputs=(confirmed(m), range_input(m))).verdict == 'PASS'


def test_conditional_outcome_round_trips_and_only_goes_with_not_evaluable():
    m = models()
    cond = m.Conditional(variable='bulb_projection', unit='m', pass_when='passes only if x <= 0.34 m',
                         thresholds=(0.34,))
    r = finding(m, verdict='NOT_EVALUABLE', measured_value=None, inputs=(range_input(m),), conditional=cond)
    assert m.Finding.model_validate_json(r.model_dump_json()).conditional.thresholds == (0.34,)
    with pytest.raises(ValidationError, match='conditional'):
        finding(m, verdict='PASS', conditional=cond)
