"""Contract tests: reject unsupported findings; retain evidence through JSON."""
import importlib

import pytest
from pydantic import ValidationError


def models():
    assert importlib.util.find_spec('src.engine.model') is not None, 'typed finding contract is missing'
    return importlib.import_module('src.engine.model')


def evidence(m):
    return m.Evidence(document='sample.pdf', sha256='a' * 64, page=1,
                      bbox=(10, 20, 30, 40), method='text', quote='WT', frame=102)


def finding(m, **changes):
    values = dict(rule_id='R1', verdict='PASS', clause='SOLAS II-1/12.1',
                  rule_edition='MSC.216(82), 2006', rule_source='SOLAS-R1', source_grade='primary',
                  measured_value=6.2, unit='m', limit='3.37 <= d <= 6.37 m',
                  arithmetic='67.40 - 102 * 0.60 = 6.20 m', applicability_reason='Explicit demo assumption',
                  evidence=(evidence(m),), confidence=0.95)
    return m.Finding(**(values | changes))


def test_finding_json_retains_rule_and_drawing_location():
    m = models()
    result = finding(m)
    restored = m.Finding.model_validate_json(result.model_dump_json())
    assert restored.verdict == 'PASS'
    assert restored.evidence[0].frame == 102
    assert restored.evidence[0].bbox == (10, 20, 30, 40)
    assert restored.rule_edition == 'MSC.216(82), 2006'


@pytest.mark.parametrize('changes', [dict(evidence=()), dict(confidence=1.2),
                                     dict(measured_value=float('nan')), dict(rule_edition='')])
def test_finding_rejects_missing_evidence_or_invalid_values(changes):
    m = models()
    with pytest.raises(ValidationError):
        finding(m, **changes)


def test_text_evidence_requires_quote_and_location():
    m = models()
    with pytest.raises(ValidationError):
        m.Evidence(document='sample.pdf', sha256='a'*64, page=1, method='text')


def test_missing_data_status_is_available_to_all_rule_owners():
    m = models()
    result = finding(m, verdict='NOT_EVALUABLE', measured_value=None, arithmetic='L is missing')
    assert result.verdict == 'NOT_EVALUABLE'
