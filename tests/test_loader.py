"""Rule files are data, but they cannot cite unregistered sources or carry unsafe expressions."""
import shutil
from pathlib import Path

import pytest
import yaml

from src.engine.loader import RuleError, load_rules, load_sources

ROOT = Path(__file__).parents[1]


@pytest.fixture
def rules_dir(tmp_path):
    shutil.copy(ROOT / 'rules/SOURCES.md', tmp_path / 'SOURCES.md')
    return tmp_path


def write_rule(directory, **changes):
    data = yaml.safe_load((ROOT / 'rules/r1_collision_bulkhead.yaml').read_text(encoding='utf-8'))
    data.update(changes)
    (directory / 'rule.yaml').write_text(yaml.safe_dump(data), encoding='utf-8')
    return directory


def test_source_register_is_parsed_with_grades():
    sources = load_sources(ROOT / 'rules/SOURCES.md')
    assert sources['SOLAS-R1'] == 'primary' and sources['SOLAS-R1-12.2'] == 'primary'
    assert sources['SOLAS-R1-CURRENT'] == 'unverified'
    assert sources['R2-SPEC-v1'] == 'primary'


def test_shipped_rules_load_and_take_their_grade_from_the_register():
    rules = load_rules(ROOT / 'rules')
    assert rules['R1'].source_grade == 'primary'
    assert rules['R1'].scan_input == 'collision_bulkhead_frame'


def test_rule_citing_an_unregistered_source_is_rejected(rules_dir):
    with pytest.raises(RuleError, match='NOT-A-SOURCE'):
        load_rules(write_rule(rules_dir, source_ids=['SOLAS-R1', 'NOT-A-SOURCE']))


def test_rule_without_any_source_is_rejected(rules_dir):
    with pytest.raises(RuleError, match='source_id'):
        load_rules(write_rule(rules_dir, source_ids=[]))


def test_a_rule_is_only_as_trustworthy_as_its_weakest_source(rules_dir):
    assert load_rules(write_rule(rules_dir, source_ids=['SOLAS-R1', 'SOLAS-R1-CURRENT']))['R1'].source_grade == 'unverified'


@pytest.mark.parametrize('field,value', [
    ('check', '__import__("os").system("true")'),
    ('check', 'min_pos <= pos.real <= max_pos'),
    ('margin', 'open("x")'),
    ('derived', {'d': 'eval("1")'}),
])
def test_unsafe_expressions_are_rejected_at_load_time(rules_dir, field, value):
    with pytest.raises(RuleError):
        load_rules(write_rule(rules_dir, **{field: value}))


def test_undefined_names_are_rejected_at_load_time(rules_dir):
    with pytest.raises(RuleError, match='undefined'):
        load_rules(write_rule(rules_dir, check='min_pos <= nothere <= max_pos'))


def test_duplicate_rule_ids_are_rejected(rules_dir):
    write_rule(rules_dir)
    shutil.copy(rules_dir / 'rule.yaml', rules_dir / 'again.yaml')
    with pytest.raises(RuleError, match='Duplicate'):
        load_rules(rules_dir)
