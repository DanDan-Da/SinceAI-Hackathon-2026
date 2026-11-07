"""Rules-as-data engine: R1 over ship files, unknown ranges, units and datum."""
from pathlib import Path

import pytest
import yaml

from tests.outcome import core
from src.engine.engine import check, scan
from src.engine.loader import load_rules
from src.engine.ship import load_ship

ROOT = Path(__file__).parents[1]
FT_M = .3048
FIX = Path(__file__).parent / 'fixtures/ships'
SHIPS = ROOT / 'ships'


@pytest.fixture(scope='module')
def r1():
    return load_rules(ROOT / 'rules')['R1']


def ship(name='dana_v_illustrative.yaml'):
    return load_ship((SHIPS if (SHIPS / name).exists() else FIX) / name)


def edited(tmp_path, name='dana_v_illustrative.yaml', **changes):
    """Copy a fixture ship with fact/setting edits: edited(tmp, bulb_projection={'value': 'unknown'})."""
    data = yaml.safe_load(((SHIPS if (SHIPS / name).exists() else FIX) / name).read_text(encoding='utf-8'))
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
    assert core(fail.outcome) == 'FAIL' and fail.finding.margin == pytest.approx(-0.841, abs=1e-9)
    assert check(r1, s, overrides={'bulb_projection': 2.02}).finding.margin == pytest.approx(-0.84, abs=1e-9)
    edge = check(r1, s, overrides={'bulb_projection': 0.34})      # exactly on the limit: inclusive
    assert core(edge.outcome) == 'PASS' and edge.finding.margin == 0
    assert core(check(r1, s, overrides={'bulb_projection': 0.341}).outcome) == 'FAIL'
    assert fail.finding.measured_value == pytest.approx(6.2)


def test_scan_matches_the_hand_computed_table(r1):
    rows = {r.frame: r for r in scan(r1, ship(), range(101, 113))}
    always_fail = {101, 109, 110, 111, 112}
    assert {f for f, r in rows.items() if core(r.outcome) == 'FAIL'} == always_fail
    assert {f for f, r in rows.items() if core(r.outcome) == 'PASS'} == {104, 105, 106}
    th = {f: rows[f].finding.conditional.thresholds[0] for f in (102, 103, 107, 108)}
    assert th == pytest.approx({102: .34, 103: 1.54, 107: .34, 108: 1.54}, abs=1e-6)
    assert 'x <= 1.54 m' in rows[103].finding.conditional.pass_when
    assert 'x >= 0.34 m' in rows[107].finding.conditional.pass_when
    assert [r.frame for r in rows.values() if core(r.outcome) == 'PASS'] == [104, 105, 106]


def test_unknown_without_range_needs_input_and_never_invents_a_default(r1, tmp_path):
    s = edited(tmp_path, bulb_projection={'range': '__drop__'})
    r = check(r1, s)
    assert r.outcome == 'NOT_EVALUABLE'
    assert r.finding.verdict == 'NOT_EVALUABLE' and 'bulb_projection' in r.finding.missing_inputs
    assert r.finding.measured_value is None


def test_same_rule_file_works_unchanged_on_an_imperial_ship_with_frame_zero_at_the_fp(r1):
    s = ship('illustrative-ft-fp.yaml')
    r = check(r1, s)
    # L = 200 ft = 60.96 m; window 3.048-6.048 m; frame 7 * 2 ft = 14 ft = 4.2672 m aft of the FP
    assert core(r.outcome) == 'PASS'
    assert r.finding.measured_value == pytest.approx(4.2672)
    assert r.finding.margin == pytest.approx(1.2192)
    assert any('0.3048' in a or 'ft' in a for a in r.finding.assumptions + r.finding.arithmetic_steps)
    assert check(r1, s, overrides={'collision_bulkhead_frame': 10}).finding.margin == pytest.approx(-0.048)
    on_limit = check(r1, s, overrides={'collision_bulkhead_frame': 5})     # 10 ft = 3.048 m exactly
    assert core(on_limit.outcome) == 'PASS' and on_limit.finding.margin == 0


def test_unit_trap_ten_and_three_metres_are_converted_not_taken_as_feet(r1):
    # L = 1000 ft = 304.8 m: lower = min(0.05L, 10 m) = 10 m = 32.808 ft; a naive "10" would give 10 ft.
    s = ship('illustrative-ft-fp.yaml')
    bigger = check(r1, s, overrides={'statutory_length': 1000, 'collision_bulkhead_frame': 16})  # 32 ft
    assert core(bigger.outcome) == 'FAIL'                  # 32 ft = 9.7536 m < 10 m
    assert core(check(r1, s, overrides={'statutory_length': 1000, 'collision_bulkhead_frame': 17}).outcome) == 'PASS'


def test_unknown_frame_zero_is_a_candidate_set_and_the_result_depends_on_it(r1, tmp_path):
    s = edited(tmp_path, frame_zero={'value': 'unknown', 'candidates': ['AP', 'FP']},
               bulb_projection={'value': 0, 'range': '__drop__'})
    r = check(r1, s)
    assert r.outcome == 'DEPENDS_ON'
    assert r.finding.conditional.variable == 'frame_zero'
    assert 'AP' in r.finding.conditional.pass_when and 'FP' not in r.finding.conditional.pass_when.split('only if')[1]
    assert {i.name for i in r.finding.inputs if i.status == 'RANGE'} == {'frame_zero'}


def test_assumed_inputs_never_give_a_final_verdict_in_any_mode(r1):
    r = check(r1, ship(), mode='ASSESSMENT', overrides={'bulb_projection': 2.1})
    assert r.outcome == 'PROVISIONAL_FAIL'                      # same arithmetic, but not settled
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
    assert r.outcome == 'NOT_EVALUABLE' and 'statutory_length' in r.finding.missing_inputs


# --- FP is separate from Frame 0; computed facts; Dana illustrative = ships/dana_v_illustrative.yaml ---

def test_fp_offset_moves_the_bulkhead_aft_of_a_forward_datum_fp(r1, tmp_path):
    s = edited(tmp_path, 'illustrative-ft-fp.yaml', fp_offset={'value': 1.0})      # FP 1 ft forward of Frame 0
    r = check(r1, s)
    assert r.finding.measured_value == pytest.approx(15 * FT_M)                        # frame 7: 14 ft + 1 ft
    assert r.finding.margin == pytest.approx(1.476, abs=1e-3)


def test_forward_datum_without_an_fp_offset_is_needs_input_not_a_silent_zero(r1, tmp_path):
    s = edited(tmp_path, 'illustrative-ft-fp.yaml', fp_offset={'value': 'unknown'})
    r = check(r1, s)
    assert r.outcome == 'NOT_EVALUABLE' and 'fp_offset' in r.finding.missing_inputs


def test_frame_zero_value_may_be_written_as_a_descriptive_forward_datum(r1, tmp_path):
    s = edited(tmp_path, 'illustrative-ft-fp.yaml', frame_zero={'value': 'FP-side/forward datum'})
    assert core(check(r1, s).outcome) == 'PASS'


def test_computed_fact_uses_the_same_unknown_as_the_position_so_they_stay_correlated(r1, tmp_path):
    data = yaml.safe_load((FIX / 'illustrative-ft-fp.yaml').read_text(encoding='utf-8'))
    data['settings']['fp_offset'] = {'value': 'unknown', 'unit': 'ft', 'range': [0, 1.5], 'source': 'fixture range'}
    data['facts']['bulb_forward_of_frame0'] = {'value': 7.5, 'unit': 'ft', 'source': 'fixture', 'assumed': True}
    data['facts']['bulb_projection'] = {'expr': 'max(bulb_forward_of_frame0 - fp_offset, 0)', 'unit': 'ft', 'source': 'derived'}
    path = tmp_path / 'computed.yaml'
    path.write_text(yaml.safe_dump(data), encoding='utf-8')
    r = check(r1, load_ship(path))
    assert core(r.outcome) == 'PASS'
    assert any('bulb_projection' in step and 'max(' in step for step in r.finding.arithmetic_steps)
    assert 'bulb_projection' not in {i.name for i in r.finding.inputs}           # its inputs are listed, not the derived value
    assert {'bulb_forward_of_frame0', 'fp_offset'} <= {i.name for i in r.finding.inputs}


def test_computed_fact_with_an_unknown_dependency_names_it(r1, tmp_path):
    data = yaml.safe_load((FIX / 'illustrative-ft-fp.yaml').read_text(encoding='utf-8'))
    data['facts']['bulb_projection'] = {'expr': 'bulb_forward_of_frame0 - 1', 'unit': 'ft', 'source': 'derived'}
    path = tmp_path / 'missingdep.yaml'
    path.write_text(yaml.safe_dump(data), encoding='utf-8')
    r = check(r1, load_ship(path))
    assert r.outcome == 'NOT_EVALUABLE' and 'bulb_forward_of_frame0' in r.finding.missing_inputs


def test_flipping_frame_direction_in_the_ship_file_changes_the_dana_result_with_no_code_change(r1, tmp_path):
    base = check(r1, ship('dana_v_illustrative.yaml'))
    flipped = check(r1, edited(tmp_path, 'dana_v_illustrative.yaml', frame_zero={'value': 'FP'}))
    assert base.outcome == 'DEPENDS_ON' and 'x <= 0.34 m' in base.pass_when
    assert core(flipped.outcome) == 'FAIL'                                                   # frame 102 * 0.6 m aft of the FP: 61.2 m


def test_l_is_documented_as_the_load_lines_length_to_verify(r1):
    assert 'Load Lines length' in ' '.join(r1.notes) and 'VERIFY' in ' '.join(r1.notes)
