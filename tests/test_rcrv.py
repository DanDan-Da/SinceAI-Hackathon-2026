"""RCRV rev J ship file: forward datum, FP kept separate from Frame 0, bulb measured from Frame 0, L unknown in a range."""
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from tests.outcome import core
from src.engine.engine import check, scan
from src.engine.loader import load_rules
from src.engine.ship import Fact, load_ship

ROOT = Path(__file__).parents[1]
SHIP = ROOT / 'ships/rcrv_revJ.yaml'
FT = .3048


@pytest.fixture(scope='module')
def r1():
    return load_rules(ROOT / 'rules')['R1']


@pytest.fixture(scope='module')
def rcrv():
    return load_ship(SHIP)


def test_rev_j_facts_are_exactly_what_the_drawing_reading_says(rcrv):
    s, f = rcrv.settings, rcrv.facts
    assert s.frame_spacing.value == 2 and s.frame_spacing.unit == 'ft'
    assert s.fp_offset.value is None and s.fp_offset.range == (0, 1.5) and s.fp_offset.unit == 'ft'
    assert f['collision_bulkhead_frame'].value == 5
    assert f['statutory_length'].value is None and f['statutory_length'].range == (55, 61) and f['statutory_length'].unit == 'm'
    assert 'VERIFY' in f['statutory_length'].source and 'Load Lines' in f['statutory_length'].source
    assert f['bulb_forward_of_frame0'].value == 7.5 and f['bulb_forward_of_frame0'].assumed
    assert 'unverified' in f['bulb_forward_of_frame0'].source
    ev = f['collision_bulkhead_frame'].evidence
    assert ev.page == 6 and ev.document.startswith('6096-070-001-(J)') and ev.method == 'user_input'


def test_rev_j_never_mixes_in_the_2016_design_summary_dimensions():
    text = SHIP.read_text(encoding='utf-8')
    assert '193' not in text.replace('0.9', '') or '(193 ft design length)' in text      # only the do-not-mix warning
    data = yaml.safe_load(text)
    assert data['settings']['frame_spacing']['unit'] == 'ft' and data['settings']['frame_spacing']['value'] == 2
    assert 'osu-design-summary' not in text and 'rcrv-particulars' not in text


def oracle_pass_fail(frame, grid=40):
    """Independent plain-float oracle over the two correlated unknowns (L and FP offset); x is derived."""
    seen = set()
    for i in range(grid + 1):
        for j in range(grid + 1):
            L = 55 + (61 - 55) * i / grid
            fpo = 1.5 * j / grid * FT
            x = max(7.5 * FT - fpo, 0)
            pos = frame * 2 * FT + fpo
            d = min(x / 2, .015 * L, 3)
            lo, hi = min(.05 * L, 10) - d, max(.08 * L, .05 * L + 3) - d
            seen.add((lo <= pos <= hi, min(pos - lo, hi - pos)))
    oks = {ok for ok, _ in seen}
    outcome = 'PASS' if oks == {True} else 'FAIL' if oks == {False} else 'DEPENDS_ON'
    return outcome, (min(m for _, m in seen) if outcome == 'PASS' else max(m for _, m in seen) if outcome == 'FAIL' else None)


def test_collision_bulkhead_at_frame_5_passes_for_every_value_in_the_ranges(r1, rcrv):
    r = check(r1, rcrv, mode='BENCHMARK')
    assert core(r.outcome) == 'PASS'
    expected = oracle_pass_fail(5)
    assert expected[0] == 'PASS' and r.finding.margin == pytest.approx(expected[1], abs=2e-3)
    assert r.finding.margin == pytest.approx(0.913, abs=0.005)         # worst case: L = 61 m, FP at Frame 0
    names = {i.name: i.status for i in r.finding.inputs}
    assert names['fp_offset'] == 'RANGE' and names['statutory_length'] == 'RANGE'


def test_result_holds_for_any_bulb_measurement_that_is_actually_a_bulb(r1, rcrv):
    for bulb_ft in (1.5, 3, 7.5, 13.12):
        r = check(r1, rcrv, overrides={'bulb_forward_of_frame0': bulb_ft}, mode='BENCHMARK')
        assert core(r.outcome) == 'PASS', bulb_ft


def test_with_no_bulb_at_all_frame_5_is_marginal_to_two_millimetres(r1, rcrv):
    # x = 0: lower limit 0.05 L = 3.05 m at L = 61 m, but frame 5 with the FP at Frame 0 is 5 * 0.6096 = 3.048 m.
    r = check(r1, rcrv, overrides={'bulb_forward_of_frame0': 0}, mode='BENCHMARK')
    assert r.outcome == 'DEPENDS_ON' and r.finding.verdict == 'NOT_EVALUABLE'
    assert any(abs(t - 60.96) < 1e-6 for t in r.thresholds)        # 3.048 m / 0.05: passes only if L <= 60.96 m


def test_result_is_provisional_because_three_inputs_are_assumed(r1, rcrv):
    r = check(r1, rcrv)
    assert r.outcome == 'PROVISIONAL_PASS' and r.finding.verdict == 'NOT_EVALUABLE'
    assert set(r.finding.missing_inputs) == {'statutory_length', 'fp_offset', 'bulb_forward_of_frame0'}


def test_negative_frames_are_forward_and_every_frame_agrees_with_the_independent_oracle(r1, rcrv):
    rows = scan(r1, rcrv, range(-3, 16), mode='BENCHMARK')
    assert {r.frame: core(r.outcome) for r in rows} == {f: oracle_pass_fail(f)[0] for f in range(-3, 16)}
    assert core(next(r for r in rows if r.frame == -3).outcome) == 'FAIL'      # forward of the FP-side datum: not a legal position
    assert 5 in [r.frame for r in rows if core(r.outcome) == 'PASS']


def test_flipping_only_the_ship_file_frame_direction_changes_the_result(r1, tmp_path):
    base = yaml.safe_load(SHIP.read_text(encoding='utf-8'))
    flipped = yaml.safe_load(SHIP.read_text(encoding='utf-8'))
    flipped['settings']['frame_zero'] = {'value': 'AP', 'source': 'flipped for the test: frames increase forward',
                                         'assumed': True}
    flipped['settings']['ap_to_fp'] = {'value': 58.0, 'unit': 'm', 'source': 'test value', 'assumed': True}
    results = {}
    for name, data in (('base', base), ('flipped', flipped)):
        path = tmp_path / f'{name}.yaml'
        path.write_text(yaml.safe_dump(data), encoding='utf-8')
        results[name] = core(check(r1, load_ship(path), mode='BENCHMARK').outcome)
    assert results == {'base': 'PASS', 'flipped': 'FAIL'}              # frame 5 counted forward from the AP: nowhere near the FP


@pytest.mark.parametrize('path', ['ships/rcrv_revJ.yaml', 'ships/dana-v.yaml', 'ships/dana_v_illustrative.yaml'])
def test_a_margin_never_contradicts_its_verdict(r1, path):
    for r in scan(r1, load_ship(ROOT / path), range(-5, 125), mode='BENCHMARK'):
        f = r.finding
        if core(r.outcome) == 'PASS':
            assert f.margin is not None and f.margin >= -1e-9, (path, r.frame, f.margin)
        if core(r.outcome) == 'FAIL':
            assert f.margin is not None and f.margin < 0, (path, r.frame, f.margin)


def test_a_fact_is_either_known_computed_or_ranged_never_two_at_once():
    with pytest.raises(ValidationError):
        Fact(value=3, expr='a + 1', source='x')
    with pytest.raises(ValidationError):
        Fact(expr='a + 1', range=(0, 1), source='x')
    with pytest.raises(ValidationError):
        Fact(expr='__import__("os")', source='x')
