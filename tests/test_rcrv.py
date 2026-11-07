"""RCRV ship file (second ship): facts keep page evidence, unknowns stay unknown, the engine reports what depends on what."""
from pathlib import Path

import pytest

from src.engine.engine import check, scan
from src.engine.loader import load_rules
from src.engine.ship import load_ship
from src.extract.rcrv_ship import rcrv_ship_text

ROOT = Path(__file__).parents[1]
PDFS = ROOT / 'work/resources/pdfs'


@pytest.fixture(scope='module')
def r1():
    return load_rules(ROOT / 'rules')['R1']


@pytest.fixture(scope='module')
def rcrv():
    return load_ship(ROOT / 'ships/rcrv.yaml')


@pytest.mark.skipif(not (PDFS / 'osu-design-summary.pdf').exists(), reason='RCRV PDFs are not in work/resources (not committed)')
def test_committed_rcrv_ship_file_matches_what_the_pdfs_regenerate():
    assert (ROOT / 'ships/rcrv.yaml').read_text(encoding='utf-8') == rcrv_ship_text(PDFS)


def test_facts_carry_verbatim_quotes_pages_and_boxes(rcrv):
    zero = rcrv.settings.frame_zero.evidence
    assert zero.quote == '85.88 feet aft of Frame 0' and zero.page == 8 and zero.bbox
    assert rcrv.settings.frame_spacing.unit == 'in' and rcrv.settings.frame_spacing.value == 24
    assert rcrv.facts['collision_bulkhead_frame'].value is None          # never invented
    assert rcrv.facts['bulb_projection'].range == (0, 13.12) and 'not a measurement' in rcrv.facts['bulb_projection'].source


def test_assessment_names_exactly_what_is_missing_or_only_assumed(r1, rcrv):
    r = check(r1, rcrv)
    assert r.outcome == 'NEEDS_INPUT' and r.finding.mode == 'ASSESSMENT'
    assert set(r.finding.missing_inputs) == {'collision_bulkhead_frame', 'frame_zero'}


def test_benchmark_without_a_bulkhead_frame_still_needs_input(r1, rcrv):
    r = check(r1, rcrv, mode='BENCHMARK')
    assert r.outcome == 'NEEDS_INPUT' and r.finding.missing_inputs == ('collision_bulkhead_frame',)


def brute_force(frame, grid=60):
    """Independent oracle: plain floats over a dense L x bulb grid, nothing from the engine."""
    outcomes = set()
    for i in range(grid + 1):
        for j in range(grid + 1):
            L = (176.64 + (199.5 - 176.64) * i / grid) * .3048
            x = 13.12 * j / grid * .3048
            pos = frame * 2 * .3048
            d = min(x / 2, .015 * L, 3)
            outcomes.add(min(.05 * L, 10) - d <= pos <= max(.08 * L, .05 * L + 3) - d)
    return 'PASS' if outcomes == {True} else 'FAIL' if outcomes == {False} else 'DEPENDS_ON'


def test_two_unknowns_agree_with_an_independent_brute_force_for_every_frame(r1, rcrv):
    rows = scan(r1, rcrv, range(0, 16), mode='BENCHMARK')
    assert {r.frame: r.outcome for r in rows} == {f: brute_force(f) for f in range(0, 16)}
    assert [r.frame for r in rows if r.outcome == 'PASS'] == [5, 6, 7, 8]


@pytest.mark.parametrize('name,ship_path', [('rcrv', ROOT / 'ships/rcrv.yaml'), ('dana', ROOT / 'ships/dana-v.yaml'),
                                            ('fixture', ROOT / 'tests/fixtures/ships/illustrative-m-ap.yaml')])
def test_a_margin_never_contradicts_its_verdict(r1, name, ship_path):
    for r in scan(r1, load_ship(ship_path), range(0, 125), mode='BENCHMARK', overrides={} if name != 'rcrv' else {}):
        f = r.finding
        if r.outcome == 'PASS':
            assert f.margin is not None and f.margin >= -1e-9, (name, r.frame, f.margin)
        if r.outcome == 'FAIL':
            assert f.margin is not None and f.margin < 0, (name, r.frame, f.margin)
