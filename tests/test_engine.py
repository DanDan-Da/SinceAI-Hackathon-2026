"""Rules-as-data engine: R1 over ship files, unknown ranges, units and datum."""
from pathlib import Path

import pytest
import yaml

from src.engine.engine import check, scan
from src.engine.loader import load_rules
from src.engine.ship import load_ship

ROOT = Path(__file__).parents[1]
FIX = Path(__file__).parent / 'fixtures/ships'


@pytest.fixture(scope='module')
def r1():
    return load_rules(ROOT / 'rules')['R1']


def ship(name='illustrative-m-ap.yaml'):
    return load_ship(FIX / name)


def edited(tmp_path, name='illustrative-m-ap.yaml', **changes):
    """Copy a fixture ship with fact/setting edits: edited(tmp, bulb_projection={'value': 'unknown'})."""
    data = yaml.safe_load((FIX / name).read_text(encoding='utf-8'))
    for key, patch in changes.items():
        section = data['settings'] if key in data['settings'] else data['facts']
        section[key] = {**section[key], **patch}
        section[key] = {k: v for k, v in section[key].items() if v != '__drop__'}
    path = tmp_path / 'ship.yaml'
    path.write_text(yaml.safe_dump(data), encoding='utf-8')
    return load_ship(path)


def test_unknown_bulb_projection_gives_depends_on_x_with_the_exact_threshold(r1):
    r = check(r1, ship())
    assert r.outcome == 'DEPENDS_ON'
    f = r.finding
    assert f.verdict == 'NOT_EVALUABLE' and f.conditional is not None
    assert f.conditional.variable == 'bulb_projection'
    assert f.conditional.thresholds == pytest.approx((0.34,), abs=1e-6)
    assert 'x <= 0.34 m' in f.conditional.pass_when and f.conditional.pass_when.startswith('passes only if')
    bulb = next(i for i in f.inputs if i.name == 'bulb_projection')
    assert bulb.status == 'RANGE' and bulb.range == (0, 4)


def test_known_projection_gives_a_decisive_result_with_exact_margin(r1):
    s = ship()
    fail = check(r1, s, overrides={'bulb_projection': 2.1})
    assert fail.outcome == 'FAIL' and fail.finding.margin == pytest.approx(-0.841, abs=1e-9)
    assert check(r1, s, overrides={'bulb_projection': 2.02}).finding.margin == pytest.approx(-0.84, abs=1e-9)
    edge = check(r1, s, overrides={'bulb_projection': 0.34})      # exactly on the limit: inclusive
    assert edge.outcome == 'PASS' and edge.finding.margin == 0
    assert check(r1, s, overrides={'bulb_projection': 0.341}).outcome == 'FAIL'
    assert fail.finding.measured_value == pytest.approx(6.2)


def test_scan_matches_the_hand_computed_table(r1):
    rows = {r.frame: r for r in scan(r1, ship(), range(101, 113))}
    always_fail = {101, 109, 110, 111, 112}
    assert {f for f, r in rows.items() if r.outcome == 'FAIL'} == always_fail
    assert {f for f, r in rows.items() if r.outcome == 'PASS'} == {104, 105, 106}
    th = {f: rows[f].finding.conditional.thresholds[0] for f in (102, 103, 107, 108)}
    assert th == pytest.approx({102: .34, 103: 1.54, 107: .34, 108: 1.54}, abs=1e-6)
    assert 'x <= 1.54 m' in rows[103].finding.conditional.pass_when
    assert 'x >= 0.34 m' in rows[107].finding.conditional.pass_when
    assert [r.frame for r in rows.values() if r.outcome == 'PASS'] == [104, 105, 106]


def test_unknown_without_range_needs_input_and_never_invents_a_default(r1, tmp_path):
    s = edited(tmp_path, bulb_projection={'range': '__drop__'})
    r = check(r1, s)
    assert r.outcome == 'NEEDS_INPUT'
    assert r.finding.verdict == 'NOT_EVALUABLE' and r.finding.missing_inputs == ('bulb_projection',)
    assert r.finding.measured_value is None


def test_same_rule_file_works_unchanged_on_an_imperial_ship_with_frame_zero_at_the_fp(r1):
    s = ship('illustrative-ft-fp.yaml')
    r = check(r1, s)
    # L = 200 ft = 60.96 m; window 3.048-6.048 m; frame 7 * 2 ft = 14 ft = 4.2672 m aft of the FP
    assert r.outcome == 'PASS'
    assert r.finding.measured_value == pytest.approx(4.2672)
    assert r.finding.margin == pytest.approx(1.2192)
    assert any('0.3048' in a or 'ft' in a for a in r.finding.assumptions + r.finding.arithmetic_steps)
    assert check(r1, s, overrides={'collision_bulkhead_frame': 10}).finding.margin == pytest.approx(-0.048)
    on_limit = check(r1, s, overrides={'collision_bulkhead_frame': 5})     # 10 ft = 3.048 m exactly
    assert on_limit.outcome == 'PASS' and on_limit.finding.margin == 0


def test_unit_trap_ten_and_three_metres_are_converted_not_taken_as_feet(r1):
    # L = 1000 ft = 304.8 m: lower = min(0.05L, 10 m) = 10 m = 32.808 ft; a naive "10" would give 10 ft.
    s = ship('illustrative-ft-fp.yaml')
    bigger = check(r1, s, overrides={'statutory_length': 1000, 'collision_bulkhead_frame': 16})  # 32 ft
    assert bigger.outcome == 'FAIL'                  # 32 ft = 9.7536 m < 10 m
    assert check(r1, s, overrides={'statutory_length': 1000, 'collision_bulkhead_frame': 17}).outcome == 'PASS'


def test_unknown_frame_zero_is_a_candidate_set_and_the_result_depends_on_it(r1, tmp_path):
    s = edited(tmp_path, frame_zero={'value': 'unknown', 'candidates': ['AP', 'FP']},
               bulb_projection={'value': 0, 'range': '__drop__'})
    r = check(r1, s)
    assert r.outcome == 'DEPENDS_ON'
    assert r.finding.conditional.variable == 'frame_zero'
    assert 'AP' in r.finding.conditional.pass_when and 'FP' not in r.finding.conditional.pass_when.split('only if')[1]
    assert {i.name for i in r.finding.inputs if i.status == 'RANGE'} == {'frame_zero'}


def test_assessment_mode_refuses_to_decide_on_assumed_inputs(r1):
    r = check(r1, ship(), mode='ASSESSMENT', overrides={'bulb_projection': 2.1})
    assert r.outcome == 'NEEDS_INPUT'
    assert r.finding.mode == 'ASSESSMENT' and r.finding.verdict == 'NOT_EVALUABLE'
    assert {'statutory_length', 'ap_to_fp', 'frame_zero'} <= set(r.finding.missing_inputs)


def test_every_finding_carries_clause_edition_source_grade_and_evidence(r1):
    f = check(r1, ship(), overrides={'bulb_projection': 1}).finding
    assert f.clause == 'SOLAS II-1/12.1-12.2' and f.rule_id == 'R1'
    assert f.source_grade == 'primary' and f.rule_source == 'SOLAS-R1,SOLAS-R1-12.2'
    assert f.evidence and f.arithmetic_steps and f.limit
    assert all(i.source is not None for i in f.inputs)


def test_missing_fact_is_reported_by_name(r1, tmp_path):
    s = edited(tmp_path, statutory_length={'value': 'unknown'}, bulb_projection={'value': 0, 'range': '__drop__'})
    r = check(r1, s)
    assert r.outcome == 'NEEDS_INPUT' and 'statutory_length' in r.finding.missing_inputs
