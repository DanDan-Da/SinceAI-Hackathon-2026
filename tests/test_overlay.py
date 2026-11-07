"""Overlay page: the JS evaluates the rule's own YAML expressions and must agree with the Python engine."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.outcome import core
from src.app.overlay import build_payload, render_html
from src.engine.engine import scan
from src.engine.loader import load_rules
from src.engine.ship import load_ship

ROOT = Path(__file__).parents[1]
STATIC = ROOT / 'src/app/static'
NODE = shutil.which('node')


@pytest.fixture(scope='module')
def r1():
    return load_rules(ROOT / 'rules')['R1']


def payload(ship, r1, frames=range(-3, 16)):
    return build_payload(r1, load_ship(ROOT / ship), list(frames), mode='BENCHMARK')


def test_template_has_no_ship_numbers_or_clause_logic():
    text = ' '.join((STATIC / n).read_text(encoding='utf-8') for n in ('overlay.js', 'overlay.html'))
    for forbidden in ('SOLAS', 'RCRV', 'Dana', 'DANA', '67.4', '0.34', '6.37', '0.015', '0.05', 'collision', 'bulkhead'):
        assert forbidden not in text, forbidden


def test_payload_carries_rule_expressions_and_ship_facts_in_metres():
    p = payload('ships/rcrv_revJ.yaml', r1_rule())
    assert p['rule']['check'] == 'min_pos <= pos <= max_pos'
    assert p['rule']['overlay'] == {'position': 'pos', 'low': 'min_pos', 'high': 'max_pos'}
    f = p['facts']
    assert f['frame_spacing'] == {**f['frame_spacing'], 'kind': 'fixed', 'value': pytest.approx(0.6096)}
    assert f['fp_offset']['kind'] == 'range' and f['fp_offset']['hi'] == pytest.approx(1.5 * .3048)
    assert f['statutory_length']['lo'] == 55 and f['bulb_projection']['kind'] == 'computed'
    assert f['frame_zero']['values'] == ['FP']
    assert [s['frame'] for s in p['scan']][:2] == [-3, -2] and p['mode'] == 'BENCHMARK'


def r1_rule():
    return load_rules(ROOT / 'rules')['R1']


def test_html_is_self_contained_and_embeds_the_payload_and_image(tmp_path):
    png = b'\x89PNG\r\n\x1a\n' + b'0' * 20
    html = render_html(payload('ships/dana_v_illustrative.yaml', r1_rule(), [101, 102]), png)
    assert 'data:image/png;base64,' in html
    assert not re.search(r'<script[^>]+src=|<link[^>]+href=|https?://(?!www\.w3\.org/)', html)
    data = json.loads(re.search(r'<script id="payload" type="application/json">(.*?)</script>', html, re.S).group(1))
    assert data['ship'] == 'DANA-V-ILLUSTRATIVE'


JS = r'''
const m = require(process.argv[2]); const P = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
const zero = P.facts.frame_zero.values[0]; const out = {};
for (const f of P.frames) { const r = m.robust(P, zero, f); out[f] = r; }
out.window = m.windowFrames(P, zero);
console.log(JSON.stringify(out));
'''


def run_js(p, tmp_path):
    (tmp_path / 'p.json').write_text(json.dumps(p), encoding='utf-8')
    (tmp_path / 'run.js').write_text(JS, encoding='utf-8')
    out = subprocess.run([NODE, str(tmp_path / 'run.js'), str(STATIC / 'overlay.js'), str(tmp_path / 'p.json')],
                         capture_output=True, text=True, check=True, timeout=120)
    return json.loads(out.stdout)


@pytest.mark.skipif(NODE is None, reason='node is not installed (only needed for this parity test)')
@pytest.mark.parametrize('ship', ['ships/rcrv_revJ.yaml', 'ships/dana_v_illustrative.yaml', 'ships/dana-v.yaml'])
def test_js_agrees_with_the_python_engine_on_every_frame(ship, tmp_path, r1):
    frames = list(range(-3, 16)) if 'rcrv' in ship else list(range(95, 114))
    p = payload(ship, r1, frames)
    js = run_js(p, tmp_path)
    py = {r.frame: r for r in scan(r1, load_ship(ROOT / ship), frames, mode='BENCHMARK')}
    for f in frames:
        want = core(py[f].outcome)
        assert js[str(f)]['verdict'] == want, (ship, f, js[str(f)], want)
        if want in ('PASS', 'FAIL'):
            assert js[str(f)]['margin'] == pytest.approx(py[f].finding.margin, abs=1e-6), (ship, f)


@pytest.mark.skipif(NODE is None, reason='node is not installed')
def test_possible_and_certain_windows_match_the_hand_computed_dana_frames(tmp_path, r1):
    js = run_js(payload('ships/dana_v_illustrative.yaml', r1, [102]), tmp_path)
    # x in 0-4 m: lowest low edge 3.37-1.011, highest high edge 6.37; AP datum: frame = (67.4 - p) / 0.6
    assert js['window']['possible'] == pytest.approx([(67.4 - 6.37) / .6, (67.4 - 2.359) / .6], abs=1e-6)
    assert js['window']['certain'] == pytest.approx([(67.4 - 5.359) / .6, (67.4 - 3.37) / .6], abs=1e-6)


def test_page_source_never_prints_a_bare_verdict_for_a_result(r1):
    """Every place the page shows a verdict must go through label(), so assumed inputs can never render a final PASS/FAIL."""
    html = (STATIC / 'overlay.html').read_text(encoding='utf-8')
    assert 'hereL' in html and 'robL' in html and 'label(rob.verdict, ASSUMED)' in html
    assert "' + hereV + ' ' +" not in html and "+ rob.verdict + (rob.margin" not in html


def test_candidate_frames_are_not_listed_as_assumptions_about_the_ship(r1):
    """A scanned frame is a hypothesis being tested, not an assumed fact of the ship file."""
    p = payload('ships/rcrv_revJ.yaml', r1, [2, 3, 4, 5])
    assert not any('collision_bulkhead_frame' in a for a in p['assumed'])
    assert not any('collision_bulkhead_frame' in s for s in p['settle_with'])
    assert any('55..61 m' in a for a in p['assumed'])
    dana = payload('ships/dana-v.yaml', r1, [101, 102])          # there the bulkhead identity IS assumed (A3)
    assert any('collision_bulkhead_frame' in a for a in dana['assumed'])


def test_page_has_zoom_and_staggers_frame_labels():
    html = (STATIC / 'overlay.html').read_text(encoding='utf-8')
    assert 'id="zoom"' in html and 'id="stage"' in html
