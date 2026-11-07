"""R3 end to end on the real PERSEUS 6790.4 documents: spec vs GA vs weight estimate."""
import json
import shutil
import tempfile
from pathlib import Path

import pytest
from typer.testing import CliRunner

from src.engine.consistency import check_consistency
from src.engine.loader import load_rules
from src.extract.perseus import extract_perseus

ROOT = Path(__file__).parents[1]
PDF = ROOT / 'designs' / '6790.4_Final.pdf'
pytestmark = pytest.mark.skipif(not PDF.exists(), reason='run scripts/fetch_designs.sh first')


@pytest.fixture(scope='module')
def report():
    return check_consistency(load_rules(ROOT / 'rules')['R3'], list(extract_perseus(PDF).claims))


def get(report, name):
    return next(r for r in report.results if r.rule_id == f'R3.{name}')


def test_rule_loads_with_registered_primary_sources():
    rule = load_rules(ROOT / 'rules')['R3']
    assert rule.kind == 'consistency' and rule.source_grade == 'primary'
    assert set(rule.source_ids) == {'R3-SPEC-v1', 'PERSEUS-SPEC-1.1'}


@pytest.mark.parametrize('name,disagreements', [
    ('crew', 2), ('persons_total', 2), ('speed', 2),
    ('liferaft_count', 1), ('liferaft_capacity_each', 1), ('liferaft_capacity_total', 1)])
def test_known_conflicts_fail_and_list_each_disagreeing_pair(report, name, disagreements):
    r = get(report, name)
    assert r.outcome == 'FAIL' and r.finding.verdict == 'FAIL'
    assert sum('disagrees' in s for s in r.finding.arithmetic_steps) == disagreements


@pytest.mark.parametrize('name', ['loa', 'beam', 'depth'])
def test_agreeing_quantities_pass_with_three_sources(report, name):
    r = get(report, name)
    assert r.outcome == 'PASS' and len({e.page for e in r.finding.evidence}) == 3


def test_crew_conflict_cites_spec_p14_ga_p72_and_weight_estimate_p99(report):
    f = get(report, 'crew').finding
    assert {e.page for e in f.evidence} == {14, 72, 99}
    assert f.margin == -2
    assert any('spec prevails' in w and 'states 2' in w for w in f.warnings)


def test_speed_conflict_is_the_weight_estimate_against_spec_and_ga(report):
    pairs = [s for s in get(report, 'speed').finding.arithmetic_steps if 'disagrees' in s]
    assert all('weight_estimate' in s for s in pairs)


def test_lbp_vs_lwl_is_a_check_not_a_conflict(report):
    r = get(report, 'lbp_vs_lwl')
    assert r.outcome == 'CHECK' and any('not a conflict' in w for w in r.finding.warnings)
    assert not any(x.rule_id in ('R3.lbp', 'R3.lwl') for x in report.results)


def test_nothing_is_dropped_and_every_finding_has_evidence(report):
    assert report.no_claims == ()
    assert len(report.results) == 10
    assert all(r.finding.evidence and r.finding.confidence > 0 for r in report.results)


def test_cli_check_docs_exits_1_on_conflict_and_writes_findings():
    from src.app.cli import app
    out = Path(tempfile.mkdtemp(prefix='r3-test-', dir=ROOT / 'work'))
    try:
        result = CliRunner().invoke(app, ['check-docs', str(PDF), '--output-dir', str(out)])
        assert result.exit_code == 1, result.output
        assert 'R3.crew FAIL' in result.output and 'R3.loa PASS' in result.output and 'CHECK' in result.output
        assert len(json.loads((out / 'findings.json').read_text(encoding='utf-8'))) == 10
    finally:
        shutil.rmtree(out)


def test_check_ship_skips_consistency_rules():
    from src.app.cli import app
    result = CliRunner().invoke(app, ['check-ship', '--ship', str(ROOT / 'ships/rcrv_revJ.yaml'),
                                      '--output-dir', 'work/r3-skip'])
    assert 'R3' not in result.output and result.exit_code in (0, 1, 2)
    shutil.rmtree(ROOT / 'work/r3-skip', ignore_errors=True)
