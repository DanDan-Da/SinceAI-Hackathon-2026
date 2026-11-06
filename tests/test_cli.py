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
