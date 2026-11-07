"""Safe expression evaluator: whitelist only, exact decimals, interval arithmetic."""
from decimal import Decimal as D

import pytest

from src.engine.expr import ExpressionError, Interval, evaluate, parse


def point(v):
    return Interval(D(str(v)), D(str(v)))


def ev(text, **env):
    return evaluate(parse(text), {k: v if isinstance(v, Interval) else point(v) for k, v in env.items()})


def test_arithmetic_is_exact_decimal_not_float():
    assert ev('0.05 * L', L=67.4) == point('3.37')
    assert ev('67.40 - 102 * 0.60') == point('6.2')


def test_min_max_abs_and_power():
    assert ev('min(a, b, 3.0)', a=5, b=2) == point(2)
    assert ev('max(0.08 * L, 0.05 * L + 3.0)', L=67.4) == point('6.37')
    assert ev('abs(a - b)', a=1, b=4) == point(3)
    assert ev('a ** 2', a=3) == point(9)


@pytest.mark.parametrize('text,want', [
    ('3.37 <= p <= 6.37', True), ('p == 3.37', True), ('p < 3.37', False), ('p != 3.37', False),
    ('3.38 <= p <= 6.37', False), ('3.37 <= p <= 3.36', False)])
def test_comparisons_including_chained_are_inclusive(text, want):
    assert ev(text, p='3.37') is want


def test_interval_arithmetic_propagates_and_comparison_is_three_valued():
    x = Interval(D(0), D(4))
    assert ev('x / 2', x=x) == Interval(D(0), D(2))
    assert ev('min(x / 2, 1.011)', x=x) == Interval(D(0), D('1.011'))
    assert ev('x >= 0', x=x) is True
    assert ev('x > 5', x=x) is False
    assert ev('x <= 1', x=x) is None            # depends on x
    assert ev('6.37 - x / 2', x=x) == Interval(D('4.37'), D('6.37'))


def test_boolean_operators_are_three_valued():
    x = Interval(D(0), D(4))
    assert ev('x <= 1 and x >= 0', x=x) is None
    assert ev('x <= 1 and x > 9', x=x) is False
    assert ev('x <= 1 or x >= 0', x=x) is True


@pytest.mark.parametrize('bad', [
    '__import__("os").system("true")', 'a.b', 'a[0]', '(lambda: 1)()', 'open("f")', 'eval("1")',
    '[i for i in range(3)]', 'min(a, key=abs)', 'a if b else c', '__x', 'f"{a}"', '"text"',
    'a ** b', 'max.__call__(1)', 'sum(a)', '1 if 1 else 2', 'a := 3'])
def test_everything_outside_the_whitelist_is_rejected_at_parse_time(bad):
    with pytest.raises(ExpressionError):
        parse(bad)


def test_unknown_name_is_an_error_not_a_silent_zero():
    with pytest.raises(ExpressionError, match='nothere'):
        ev('nothere + 1')


def test_division_by_an_interval_containing_zero_is_rejected():
    with pytest.raises(ExpressionError):
        ev('1 / x', x=Interval(D(-1), D(1)))
