"""Independent arithmetic targets and fail-closed applicability checks."""
import importlib
import json
from pathlib import Path

import pytest

from src.extract.dana_v import DanaDrawing

DATA = Path(__file__).parents[1] / 'data/extracted/dana-v.json'


def rule():
    assert importlib.util.find_spec('src.engine.rules.r1') is not None, 'R1 deterministic rule is missing'
    return importlib.import_module('src.engine.rules.r1')


def drawing(**changes):
    data = json.loads(DATA.read_text(encoding='utf-8')) | changes
    return DanaDrawing.model_validate(data)


def test_dana_v_passes_with_low_margin_under_explicit_benchmark_basis():
    result = rule().evaluate(drawing(), assume_demo_basis=True)
    assert result.verdict == 'PASS'
    assert result.measured_value == 6.2
    assert result.margin == .17
    assert result.warnings
    assert result.source_grade == 'primary'
    assert result.assumptions
    assert result.evidence[-1].frame == 102


def test_frame_101_fails_and_preserves_original_data():
    original = drawing()
    result = rule().evaluate(original, assume_demo_basis=True, what_if_frame=101)
    assert result.verdict == 'FAIL'
    assert result.measured_value == 6.8
    assert result.margin == -.43
    assert any('HYPOTHETICAL' in a for a in result.assumptions)
    assert result.evidence[-1].frame == 101
    assert original.bulkheads[-1].frame == 102


@pytest.mark.parametrize('changes', [dict(lpp_m=None), dict(frame_spacing_m=None), dict(bulkheads=[])])
def test_missing_input_never_silently_passes(changes):
    result = rule().evaluate(drawing(**changes), assume_demo_basis=True)
    assert result.verdict == 'NOT_EVALUABLE'
    assert result.measured_value is None
    assert result.evidence


def test_unknown_statutory_basis_does_not_become_pass():
    assert rule().evaluate(drawing()).verdict == 'NOT_EVALUABLE'


def test_known_non_applicability_is_distinct_from_missing_data():
    assert rule().evaluate(drawing(), applicable=False).verdict == 'NOT_APPLICABLE'


@pytest.mark.parametrize(('distance', 'want'), [(3.37, 'PASS'), (6.37, 'PASS'),
                                               (3.369, 'FAIL'), (6.371, 'FAIL')])
def test_window_boundaries_are_inclusive_without_rounded_verdicts(distance, want):
    # 67.40 - frame*0.60 = distance. Decimal arithmetic avoids float fuzz at endpoints.
    from decimal import Decimal
    frame = (Decimal('67.40') - Decimal(str(distance))) / Decimal('.60')
    result = rule().evaluate(drawing(), assume_demo_basis=True, what_if_frame=float(frame))
    assert result.verdict == want


def test_window_and_drawing_envelope_share_the_same_engine_formula():
    w = rule().window(67.4, 67.4, .6)
    assert w.lower_m == 3.37
    assert w.upper_m == 6.37
    assert w.min_frame == pytest.approx(101.7166667)
    assert w.max_frame == pytest.approx(106.7166667)


@pytest.mark.parametrize('frame', [float('nan'), float('inf'), -1])
def test_invalid_hypothetical_position_is_rejected(frame):
    with pytest.raises(ValueError):
        rule().evaluate(drawing(), assume_demo_basis=True, what_if_frame=frame)


# --- Finding v2: R1 states its inputs and mode ---

def by_name(result):
    return {i.name: i for i in result.inputs}


def test_default_check_is_an_assessment_listing_what_blocks_a_verdict():
    result = rule().evaluate(drawing())
    assert result.mode == 'ASSESSMENT'
    assert result.verdict == 'NOT_EVALUABLE'
    inputs = by_name(result)
    assert inputs['frame_spacing'].status == 'CONFIRMED'
    assert inputs['statutory_length'].status == 'ASSUMED'
    assert {'statutory_length', 'fp_position', 'collision_bulkhead_identity',
            'bow_reference', 'applicability'} <= set(result.missing_inputs)
    assert 'frame_spacing' not in result.missing_inputs


def test_demo_basis_is_a_benchmark_with_assumed_inputs_and_steps():
    result = rule().evaluate(drawing(), assume_demo_basis=True)
    assert result.mode == 'BENCHMARK'
    assert result.verdict == 'PASS'
    assert by_name(result)['statutory_length'].value == 67.4
    assert by_name(result)['collision_bulkhead_frame'].value == 102
    assert result.arithmetic_steps
    assert result.drawing_location.frame == 102


def test_benchmark_missing_lpp_is_listed_as_missing():
    result = rule().evaluate(drawing(lpp_m=None), assume_demo_basis=True)
    assert result.verdict == 'NOT_EVALUABLE'
    assert by_name(result)['statutory_length'].status == 'MISSING'
    assert 'statutory_length' in result.missing_inputs
