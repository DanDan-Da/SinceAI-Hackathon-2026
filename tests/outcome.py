"""Test helper: the arithmetic result, ignoring whether it is final or provisional (see tests/test_outcomes.py)."""


def core(outcome: str) -> str:
    return outcome.removeprefix('PROVISIONAL_')
