"""The YAML R1 over ships/dana-v.yaml must reproduce the audited Python R1 on the real Dana V extraction."""
import json
from pathlib import Path

import pytest

from tests.outcome import core
from src.engine.engine import check
from src.engine.loader import load_rules
from src.engine.rules.r1 import evaluate as python_r1
from src.extract.dana_accommodation import DanaAccommodation
from src.extract.dana_ship import dana_ship_text
from src.extract.dana_v import DanaDrawing
from src.engine.ship import load_ship

ROOT = Path(__file__).parents[1]
ACC = DanaAccommodation.model_validate(json.loads((ROOT / 'data/extracted/dana-v-accommodation.json').read_text(encoding='utf-8')))
DRAWING = DanaDrawing.model_validate(json.loads((ROOT / 'data/extracted/dana-v.json').read_text(encoding='utf-8')))


@pytest.fixture(scope='module')
def r1():
    return load_rules(ROOT / 'rules')['R1']


@pytest.fixture(scope='module')
def dana():
    return load_ship(ROOT / 'ships/dana-v.yaml')


def test_committed_ship_file_is_exactly_what_the_extractor_regenerates():
    assert (ROOT / 'ships/dana-v.yaml').read_text(encoding='utf-8') == dana_ship_text(DRAWING, ACC)


@pytest.mark.parametrize('frame', range(95, 114))
def test_engine_matches_the_python_oracle_frame_by_frame(r1, dana, frame):
    oracle = python_r1(DRAWING, assume_demo_basis=True, what_if_frame=frame)
    got = check(r1, dana, overrides={'bulb_projection': 0, 'collision_bulkhead_frame': frame}, mode='BENCHMARK')
    assert core(got.outcome) == oracle.verdict
    assert got.finding.measured_value == pytest.approx(oracle.measured_value, abs=1e-9)
    assert got.finding.margin == pytest.approx(oracle.margin, abs=1e-9)
    assert bool(got.finding.warnings) == bool(oracle.warnings)


def test_both_endpoints_of_the_window_are_inclusive_in_the_engine(r1, dana):
    # 67.40 - frame * 0.60 = 3.37 and 6.37 need fractional frames; exercise exactly the same way as the oracle.
    from decimal import Decimal
    for distance, want in [('3.37', 'PASS'), ('6.37', 'PASS'), ('3.369', 'FAIL'), ('6.371', 'FAIL')]:
        frame = float((Decimal('67.40') - Decimal(distance)) / Decimal('.60'))
        r = check(r1, dana, overrides={'bulb_projection': 0, 'collision_bulkhead_frame': frame}, mode='BENCHMARK')
        assert core(r.outcome) == want, distance


def test_real_dana_default_result_is_honest_about_the_unknown_bulb(r1, dana):
    r = check(r1, dana, mode='BENCHMARK')
    assert r.outcome == 'DEPENDS_ON'
    assert 'x <= 0.34 m' in r.pass_when
    assert r.finding.evidence[0].sha256 == DRAWING.sha256       # evidence points at the real drawing


def test_assessment_default_is_never_final_on_the_assumed_basis(r1, dana):
    r = check(r1, dana)
    assert r.outcome == 'DEPENDS_ON' and r.finding.mode == 'ASSESSMENT' and r.finding.verdict == 'NOT_EVALUABLE'
    assert {'statutory_length', 'ap_to_fp', 'frame_zero', 'collision_bulkhead_frame'} <= set(r.finding.missing_inputs)
    assert r.finding.settle_with
