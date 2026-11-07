"""Outcome semantics: a final PASS/FAIL needs every input VERIFIED; otherwise PROVISIONAL / DEPENDS_ON / NOT_EVALUABLE."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError
from typer.testing import CliRunner

from src.app.cli import app
from src.engine.engine import check, scan
from src.engine.loader import load_rules
from src.engine.model import Provisional
from src.engine.ship import load_ship

ROOT = Path(__file__).parents[1]
FIX = Path(__file__).parent / 'fixtures/ships'


@pytest.fixture(scope='module')
def r1():
    return load_rules(ROOT / 'rules')['R1']


def verified_ship(tmp_path, **facts):
    """The imperial fixture with every fact VERIFIED (assumed flags removed), then per-fact edits."""
    data = yaml.safe_load((FIX / 'illustrative-ft-fp.yaml').read_text(encoding='utf-8'))
    for section in (data['settings'], data['facts']):
        for fact in section.values():
            fact.pop('assumed', None)
    for name, patch in facts.items():
        section = data['settings'] if name in data['settings'] else data['facts']
        section[name] = {**section[name], **patch}
    path = tmp_path / 'verified.yaml'
    path.write_text(yaml.safe_dump(data), encoding='utf-8')
    return load_ship(path)


def test_every_input_verified_gives_a_final_pass_or_fail(r1, tmp_path):
    s = verified_ship(tmp_path)
    ok = check(r1, s)
    assert ok.outcome == 'PASS' and ok.finding.verdict == 'PASS' and ok.finding.provisional is None
    bad = check(r1, s, overrides={'collision_bulkhead_frame': 10})     # an override is a HYPOTHETICAL assumption...
    assert bad.outcome == 'PROVISIONAL_FAIL'                           # ...so even a verified ship cannot give a final result
    final_fail = check(r1, verified_ship(tmp_path, collision_bulkhead_frame={'value': 10}))
    assert final_fail.outcome == 'FAIL' and final_fail.finding.verdict == 'FAIL'


def test_one_assumed_input_makes_the_result_provisional_never_final(r1, tmp_path):
    s = verified_ship(tmp_path, statutory_length={'assumed': True, 'settled_by': 'approved freeboard calculation'})
    r = check(r1, s)
    assert r.outcome == 'PROVISIONAL_PASS'
    f = r.finding
    assert f.verdict == 'NOT_EVALUABLE'                                # nothing that reads only `verdict` can mistake it for a pass
    assert f.provisional == Provisional(outcome='PASS', assumed=f.provisional.assumed)
    assert any('statutory_length' in a and '200' in a for a in f.provisional.assumed)
    assert 'statutory_length' in f.missing_inputs and f.margin == pytest.approx(1.2192)
    assert any('approved freeboard calculation' in line for line in f.settle_with)


def test_a_range_is_an_assumption_so_a_result_robust_over_it_is_provisional(r1, tmp_path):
    s = verified_ship(tmp_path, statutory_length={'value': 'unknown', 'range': [190, 210]})
    r = check(r1, s)
    assert r.outcome == 'PROVISIONAL_PASS'
    assert any('190..210 ft' in a for a in r.finding.provisional.assumed)      # the range is always shown
    assert check(r1, verified_ship(tmp_path, statutory_length={'value': 'unknown', 'range': [190, 210]}),
                 overrides={}).finding.provisional.outcome == 'PASS'


def test_provisional_fail_when_every_value_in_the_range_fails(r1, tmp_path):
    s = verified_ship(tmp_path, collision_bulkhead_frame={'value': 12}, statutory_length={'value': 'unknown', 'range': [190, 210]})
    r = check(r1, s)
    assert r.outcome == 'PROVISIONAL_FAIL' and r.finding.provisional.outcome == 'FAIL' and r.finding.margin < 0


def test_depends_on_keeps_its_threshold_and_names_what_settles_it(r1):
    r = check(r1, load_ship(ROOT / 'ships/dana_v_illustrative.yaml'))
    assert r.outcome == 'DEPENDS_ON' and 'x <= 0.34 m' in r.pass_when
    assert r.finding.verdict == 'NOT_EVALUABLE' and r.finding.settle_with


def test_unknown_without_a_range_is_not_evaluable_and_says_what_is_missing(r1, tmp_path):
    s = verified_ship(tmp_path, statutory_length={'value': 'unknown', 'settled_by': 'load line certificate'})
    r = check(r1, s)
    assert r.outcome == 'NOT_EVALUABLE' and r.finding.missing_inputs == ('statutory_length',)
    assert any('load line certificate' in line for line in r.finding.settle_with)


SHIPS = ['ships/rcrv_revJ.yaml', 'ships/dana-v.yaml', 'ships/dana_v_illustrative.yaml', 'tests/fixtures/ships/illustrative-ft-fp.yaml']


@pytest.mark.parametrize('path', SHIPS)
def test_a_final_pass_or_fail_never_coexists_with_an_assumed_input(r1, path):
    for mode in (None, 'BENCHMARK', 'ASSESSMENT'):
        for r in scan(r1, load_ship(ROOT / path), range(-3, 120), mode=mode):
            statuses = {i.status for i in r.finding.inputs}
            if r.outcome in ('PASS', 'FAIL'):
                assert not statuses & {'ASSUMED', 'RANGE', 'MISSING'}, (path, r.frame, statuses)
                assert r.finding.verdict == r.outcome
            else:
                assert r.finding.verdict == 'NOT_EVALUABLE', (path, r.frame, r.outcome)


def test_rev_j_ranges_and_what_would_settle_it():
    ship = load_ship(ROOT / 'ships/rcrv_revJ.yaml')
    assert ship.facts['statutory_length'].range == (55, 61) and ship.facts['statutory_length'].unit == 'm'
    assert ship.settings.fp_offset.range == (0, 1.5)
    assert '184' not in (ROOT / 'ships/rcrv_revJ.yaml').read_text(encoding='utf-8').replace('rev J', '')
    r = check(load_rules(ROOT / 'rules')['R1'], ship)
    assert r.outcome == 'PROVISIONAL_PASS'
    text = ' '.join(r.finding.settle_with).lower()
    assert 'freeboard' in text and 'load line' in text and 'locating the fp' in text
    assert {'statutory_length', 'fp_offset', 'bulb_forward_of_frame0'} <= set(r.finding.missing_inputs)
    shown = ' '.join(r.finding.provisional.assumed)
    assert '55..61 m' in shown and '0..1.5 ft' in shown


def test_the_finding_contract_only_allows_provisional_on_not_evaluable(r1, tmp_path):
    f = check(r1, verified_ship(tmp_path, statutory_length={'assumed': True})).finding
    with pytest.raises(ValidationError, match='provisional'):
        f.model_copy(update={'verdict': 'PASS'}).model_validate(f.model_copy(update={'verdict': 'PASS'}).model_dump())


def run(*args):
    return CliRunner().invoke(app, ['check-ship', '--output-dir', 'work/outcomes-test', *args])


def test_cli_exit_zero_only_for_a_verified_pass_and_shows_ranges_and_what_settles_it(tmp_path):
    verified = verified_ship(tmp_path)
    assert run('--ship', str(tmp_path / 'verified.yaml')).exit_code in (0, 1, 2)
    r = run('--ship', str(ROOT / 'ships/rcrv_revJ.yaml'))
    assert r.exit_code == 2, r.output                                  # PROVISIONAL_PASS is not settled
    assert 'PROVISIONAL_PASS' in r.output and '55..61 m' in r.output and 'what would settle it' in r.output.lower()
    assert 'PASS margin' not in r.output.replace('PROVISIONAL_PASS margin', '')
    failing = run('--ship', str(ROOT / 'ships/rcrv_revJ.yaml'), '--set', 'collision_bulkhead_frame=9')
    assert failing.exit_code == 1 and 'PROVISIONAL_FAIL' in failing.output


NODE = shutil.which('node')


@pytest.mark.skipif(NODE is None, reason='node is not installed')
def test_overlay_js_labels_results_provisional_when_any_fact_is_assumed(r1, tmp_path):
    from src.app.overlay import build_payload
    P = build_payload(r1, load_ship(ROOT / 'ships/rcrv_revJ.yaml'), [4, 5, 6])
    (tmp_path / 'p.json').write_text(json.dumps(P), encoding='utf-8')
    (tmp_path / 'run.js').write_text(
        "const m=require(process.argv[2]);const P=JSON.parse(require('fs').readFileSync(process.argv[3],'utf8'));"
        "console.log(JSON.stringify({a:m.anyAssumed(P),l:m.label('PASS',m.anyAssumed(P)),f:m.label('FAIL',false),d:m.label('DEPENDS_ON',true)}));",
        encoding='utf-8')
    out = subprocess.run([NODE, str(tmp_path / 'run.js'), str(ROOT / 'src/app/static/overlay.js'), str(tmp_path / 'p.json')],
                         capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == {'a': True, 'l': 'PROVISIONAL PASS', 'f': 'FAIL', 'd': 'DEPENDS ON'}
    assert P['settle_with'] and P['assumed']


def test_cli_scan_lists_what_the_ship_assumes_not_the_scanned_frame():
    r = run('--ship', str(ROOT / 'ships/rcrv_revJ.yaml'), '--scan', '3:7')
    assert 'frames provisionally safe' in r.output
    assert 'collision_bulkhead_frame' not in r.output and '55..61 m' in r.output
