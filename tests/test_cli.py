"""End-to-end offline command contract, including drawing/output integrity."""
import hashlib
import importlib
import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from typer.testing import CliRunner

ROOT = Path(__file__).parents[1]
SAMPLE = ROOT / 'data/samples/dana-v.pdf'


def cli():
    assert importlib.util.find_spec('src.app.cli') is not None, 'offline application command is missing'
    return importlib.import_module('src.app.cli').app


@pytest.fixture
def output_dir():
    # Outputs belong in ignored work/, including during the tests.
    import tempfile
    import shutil
    root = ROOT / 'work'
    root.mkdir(exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix='cli-test-', dir=root))
    yield path
    shutil.rmtree(path)


def test_demo_reproduces_pass_and_standalone_drawing_overlay(output_dir):
    app = cli()
    before = hashlib.sha256(SAMPLE.read_bytes()).hexdigest()
    result = CliRunner().invoke(app, ['demo', '--output-dir', str(output_dir)])
    assert result.exit_code == 0, result.output
    findings = json.loads((output_dir/'findings.json').read_text(encoding='utf-8'))
    assert findings[0]['verdict'] == 'PASS'
    assert findings[0]['measured_value'] == 6.2
    assert findings[0]['margin'] == .17
    html = (output_dir/'report.html').read_text(encoding='utf-8')
    assert 'BENCHMARK ONLY' in html and '6.20' in html and '0.17' in html
    assert '<script src=' not in html and '<link ' not in html
    svg = ET.fromstring((output_dir/'overlay.svg').read_text(encoding='utf-8'))
    ns = {'s': 'http://www.w3.org/2000/svg'}
    image = svg.find('s:image', ns)
    assert image.attrib['href'].startswith('data:image/png;base64,')
    band = svg.find("s:rect[@id='allowed-window']", ns)
    assert float(band.attrib['width']) == pytest.approx(56.694, abs=.02)
    marker = svg.find("s:line[@id='collision-bulkhead']", ns)
    assert float(marker.attrib['x1']) == pytest.approx(1715.8, abs=.2)
    assert hashlib.sha256(SAMPLE.read_bytes()).hexdigest() == before


def test_hypothetical_frame_101_draws_changed_guide_and_returns_failure(output_dir):
    result = CliRunner().invoke(cli(), ['demo', '--what-if-frame', '101', '--output-dir', str(output_dir)])
    assert result.exit_code == 1, result.output
    finding = json.loads((output_dir/'findings.json').read_text(encoding='utf-8'))[0]
    assert finding['verdict'] == 'FAIL'
    assert finding['measured_value'] == 6.8
    assert 'HYPOTHETICAL' in (output_dir/'report.html').read_text(encoding='utf-8')
    svg = ET.fromstring((output_dir/'overlay.svg').read_text(encoding='utf-8'))
    line = svg.find("{http://www.w3.org/2000/svg}line[@id='collision-bulkhead']")
    assert float(line.attrib['x1']) == pytest.approx(1704.46, abs=.2)


def test_general_check_requires_explicit_benchmark_assumptions(output_dir):
    result = CliRunner().invoke(cli(), ['check', str(SAMPLE), '--output-dir', str(output_dir)])
    assert result.exit_code == 2, result.output
    assert json.loads((output_dir/'findings.json').read_text(encoding='utf-8'))[0]['verdict'] == 'NOT_EVALUABLE'


def test_ingest_outputs_provenance_and_schema_is_available(output_dir):
    runner = CliRunner()
    result = runner.invoke(cli(), ['ingest', str(SAMPLE), '--output-dir', str(output_dir)])
    assert result.exit_code == 0, result.output
    drawing = json.loads((output_dir/'extraction.json').read_text(encoding='utf-8'))
    assert [b['frame'] for b in drawing['bulkheads']] == [4,28,43,60,66,78,90,102]
    result = runner.invoke(cli(), ['schema'])
    assert result.exit_code == 0, result.output
    assert 'NOT_EVALUABLE' in result.output


def test_output_cannot_overwrite_bundled_sample():
    before = SAMPLE.read_bytes()
    result = CliRunner().invoke(cli(), ['demo', '--output-dir', str(SAMPLE.parent)])
    assert result.exit_code == 2
    assert SAMPLE.read_bytes() == before


def test_output_symlink_cannot_escape_work_folder(output_dir, tmp_path):
    link = output_dir/'elsewhere'
    try:
        link.symlink_to(tmp_path, target_is_directory=True)
    except OSError as exc:
        if getattr(exc, 'winerror', None) == 1314:
            pytest.skip('Windows symlink creation needs Developer Mode or elevated privileges')
        raise
    result = CliRunner().invoke(cli(), ['demo', '--output-dir', str(link)])
    assert result.exit_code == 2
    assert list(tmp_path.iterdir()) == []


def test_unreadable_pdf_is_an_explicit_input_error_not_a_traceback(output_dir, tmp_path):
    bad = tmp_path / 'broken.pdf'
    bad.write_bytes(b'not a PDF')
    result = CliRunner().invoke(cli(), ['check', str(bad), '--output-dir', str(output_dir)])
    assert result.exit_code == 2, result.output
    assert 'Cannot evaluate:' in result.output
    assert not (output_dir/'findings.json').exists()


def test_report_bytes_are_utf8_even_with_windows_legacy_default(output_dir, monkeypatch):
    # Emulate a cp1252 host while preserving real filesystem writes.
    original = Path.write_text

    def windows_default(path, data, encoding=None, errors=None, newline=None):
        return original(path, data, encoding=encoding or 'cp1252', errors=errors, newline=newline)

    monkeypatch.setattr(Path, 'write_text', windows_default)
    result = CliRunner().invoke(cli(), ['demo', '--output-dir', str(output_dir)])
    assert result.exit_code == 0, result.output
    html = (output_dir/'report.html').read_bytes().decode('utf-8')
    assert 'Plimsoll · Dana V' in html


# --- R2 in the report ---

def test_demo_adds_r2_pass_to_findings_report_and_overlay(output_dir):
    result = CliRunner().invoke(cli(), ['demo', '--output-dir', str(output_dir)])
    assert result.exit_code == 0, result.output
    findings = json.loads((output_dir/'findings.json').read_text(encoding='utf-8'))
    assert [f['rule_id'] for f in findings] == ['R1', 'R2']
    assert findings[1]['verdict'] == 'PASS' and findings[1]['measured_value'] == 38
    html = (output_dir/'report.html').read_text(encoding='utf-8')
    assert 'R2 consistency specification v1' in html
    assert 'ACCOMMODATION FOR 38 PERSONS' in html and 'SP38' in html
    assert 'not a regulatory' in html.lower()
    assert '<script src=' not in html and '<link ' not in html
    svg = ET.fromstring((output_dir/'accommodation.svg').read_text(encoding='utf-8'))
    ns = {'s': 'http://www.w3.org/2000/svg'}
    assert svg.find('s:image', ns).attrib['href'].startswith('data:image/png;base64,')
    assert len(svg.findall("s:rect[@class='berth']", ns)) == 28


def test_r2_fail_returns_exit_1_even_when_r1_passes(output_dir, monkeypatch):
    import importlib
    mod = importlib.import_module('src.app.cli')
    from src.engine.rules import r2
    real = r2.evaluate

    def one_fewer(acc):
        sp = acc.sp_persons.model_copy(update={'value': 40})
        return real(acc.model_copy(update={'sp_persons': sp}))

    monkeypatch.setattr(mod, 'evaluate_r2', one_fewer)
    result = CliRunner().invoke(mod.app, ['demo', '--output-dir', str(output_dir)])
    assert result.exit_code == 1, result.output
    findings = json.loads((output_dir/'findings.json').read_text(encoding='utf-8'))
    assert [f['verdict'] for f in findings] == ['PASS', 'FAIL']
    assert 'R2 FAIL' in result.output


def test_check_runs_r2_even_when_r1_basis_is_unconfirmed(output_dir):
    result = CliRunner().invoke(cli(), ['check', str(SAMPLE), '--output-dir', str(output_dir)])
    assert result.exit_code == 2, result.output
    findings = json.loads((output_dir/'findings.json').read_text(encoding='utf-8'))
    assert [f['verdict'] for f in findings] == ['NOT_EVALUABLE', 'PASS']


# --- check-ship: rules as data over a ship file ---

SHIP = ROOT / 'ships/dana-v.yaml'


def run_ship(output_dir, *extra):
    return CliRunner().invoke(cli(), ['check-ship', '--ship', str(SHIP), '--output-dir', str(output_dir), *extra])


def test_check_ship_reports_depends_on_x_and_writes_findings(output_dir):
    result = run_ship(output_dir, '--assume-demo-basis')
    assert result.exit_code == 2, result.output
    assert 'DEPENDS_ON' in result.output and 'x <= 0.34 m' in result.output
    findings = json.loads((output_dir/'findings.json').read_text(encoding='utf-8'))
    assert findings[0]['rule_id'] == 'R1' and findings[0]['verdict'] == 'NOT_EVALUABLE'
    assert findings[0]['conditional']['thresholds'] == [0.34]


def test_check_ship_with_a_known_projection_decides(output_dir):
    ok = run_ship(output_dir, '--assume-demo-basis', '--set', 'bulb_projection=0')
    assert ok.exit_code == 2, ok.output                      # decided on assumed inputs: PROVISIONAL_PASS, nothing settled
    assert 'PROVISIONAL_PASS' in ok.output
    assert json.loads((output_dir/'findings.json').read_text(encoding='utf-8'))[0]['margin'] == .17
    bad = run_ship(output_dir, '--assume-demo-basis', '--set', 'bulb_projection=2.1')
    assert bad.exit_code == 1 and 'PROVISIONAL_FAIL' in bad.output


def test_check_ship_default_is_assessment_and_is_never_final_on_assumed_inputs(output_dir):
    result = run_ship(output_dir)
    assert result.exit_code == 2 and 'DEPENDS_ON' in result.output
    assert 'statutory_length' in result.output


def test_check_ship_scan_lists_every_frame(output_dir):
    result = run_ship(output_dir, '--assume-demo-basis', '--scan', '101:112')
    assert result.exit_code == 1, result.output          # frames 101 and 109+ always fail
    lines = {int(l.split()[2]): l for l in result.output.splitlines() if l.startswith('R1 frame ')}
    assert sorted(lines) == list(range(101, 113))
    assert 'PASS' in lines[104] and 'FAIL' in lines[101] and 'x <= 1.54 m' in lines[103]
    assert 'safe for every value in the unknown ranges' in result.output and '104, 105, 106' in result.output


def test_check_ship_rejects_bad_input_explicitly(output_dir, tmp_path):
    bad = run_ship(output_dir, '--set', 'oops')
    assert bad.exit_code == 2 and 'Cannot evaluate:' in bad.output
    missing = CliRunner().invoke(cli(), ['check-ship', '--ship', str(tmp_path/'none.yaml'), '--output-dir', str(output_dir)])
    assert missing.exit_code == 2


# --- overlay command ---

DANA_CLIP = '0,0,2384,820'


def run_overlay(output_dir, *extra, ship='ships/dana-v.yaml', pdf='data/samples/dana-v.pdf'):
    return CliRunner().invoke(cli(), ['overlay', '--ship', str(ROOT / ship), '--pdf', str(ROOT / pdf),
                                      '--output-dir', str(output_dir), *extra])


def test_overlay_command_writes_a_self_contained_page(output_dir):
    result = run_overlay(output_dir, '--clip', DANA_CLIP, '--assume-demo-basis', '--frames', '101,102,104')
    assert result.exit_code == 0, result.output
    html = (output_dir/'overlay.html').read_text(encoding='utf-8')
    assert 'data:image/png;base64,' in html and '"frames": [101, 102, 104]' in html
    assert '<script src=' not in html and '<link ' not in html


def test_overlay_defaults_to_frames_around_the_ships_own_bulkhead(output_dir):
    result = run_overlay(output_dir, '--clip', DANA_CLIP, '--assume-demo-basis')
    assert result.exit_code == 0, result.output
    assert '"frames": [99, 100, 101, 102, 103, 104, 105]' in (output_dir/'overlay.html').read_text(encoding='utf-8')


def test_overlay_rejects_bad_input_explicitly(output_dir):
    assert run_overlay(output_dir, '--clip', '1,2,3').exit_code == 2
    assert run_overlay(output_dir, '--frames', 'a,b').exit_code == 2
    assert run_overlay(output_dir, '--rule', 'R99').exit_code == 2
    assert run_overlay(output_dir, '--page', '9').exit_code == 2


def test_legacy_demo_report_never_shows_a_bare_pass_while_inputs_are_assumed(output_dir):
    result = CliRunner().invoke(cli(), ['demo', '--output-dir', str(output_dir)])
    assert result.exit_code == 0, result.output
    html = (output_dir/'report.html').read_text(encoding='utf-8')
    assert 'class="metric PASS prov">PROVISIONAL PASS<' in html          # R1: assumptions A1-A4 are not verified facts
    assert 'R1 PROVISIONAL PASS' in result.output
    hypo = CliRunner().invoke(cli(), ['demo', '--what-if-frame', '101', '--output-dir', str(output_dir)])
    assert 'R1 PROVISIONAL FAIL' in hypo.output
