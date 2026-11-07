"""R2 as a rule file: drawn berths = title-block persons = SP suffix = cabin breakdown total."""
import json
from pathlib import Path

import pytest

from tests.outcome import core
from src.engine.engine import check
from src.engine.loader import load_rules
from src.engine.rules.r2 import evaluate as python_r2
from src.engine.ship import load_ship
from src.extract.dana_accommodation import DanaAccommodation

ROOT = Path(__file__).parents[1]
ACC = DanaAccommodation.model_validate(json.loads((ROOT / 'data/extracted/dana-v-accommodation.json').read_text(encoding='utf-8')))


@pytest.fixture(scope='module')
def r2():
    return load_rules(ROOT / 'rules')['R2']


@pytest.fixture(scope='module')
def dana():
    return load_ship(ROOT / 'ships/dana-v.yaml')


def test_dana_v_passes_in_assessment_mode_like_the_python_rule(r2, dana):
    r = check(r2, dana)
    oracle = python_r2(ACC)
    assert core(r.outcome) == 'PASS' and r.finding.mode == 'ASSESSMENT'
    assert r.finding.measured_value == oracle.measured_value == 38
    assert r.finding.margin == oracle.margin == 0
    assert r.finding.unit == 'persons'
    assert r.finding.rule_source == 'R2-SPEC-v1,BV-NR467-SP' and r.finding.source_grade == 'primary'
    assert 'not a regulatory' in r.finding.applicability_reason.lower()


@pytest.mark.parametrize('fact,value', [('title_block_persons', 37), ('sp_suffix', 40), ('breakdown_total', 36), ('drawn_berths', 39)])
def test_any_disagreeing_source_fails_with_the_size_of_the_gap(r2, dana, fact, value):
    r = check(r2, dana, overrides={fact: value}, mode='BENCHMARK')
    assert core(r.outcome) == 'FAIL'
    assert r.finding.margin == pytest.approx(-abs(38 - value))


def test_missing_fact_needs_input_and_is_named(r2, dana):
    import yaml
    data = yaml.safe_load((ROOT / 'ships/dana-v.yaml').read_text(encoding='utf-8'))
    del data['facts']['sp_suffix']
    path = ROOT / 'work' / 'r2-missing-sp.yaml'
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(data), encoding='utf-8')
    r = check(r2, load_ship(path))
    assert r.outcome == 'NOT_EVALUABLE' and r.finding.missing_inputs == ('sp_suffix',)
