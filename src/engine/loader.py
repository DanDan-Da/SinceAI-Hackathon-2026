"""Rule files (YAML) and the source register. A rule must cite sources that exist in rules/SOURCES.md."""
import re
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import Field, model_validator

from src.engine.expr import ExpressionError, names, parse
from src.engine.model import Nonempty, StrictModel


class RuleError(ValueError):
    pass


class RuleInput(StrictModel):
    name: Nonempty
    fact: str | None = None
    from_frame: str | None = None
    unit: str | None = None

    @model_validator(mode='after')
    def one_source(self):
        if (self.fact is None) == (self.from_frame is None):
            raise ValueError(f'input {self.name!r} needs exactly one of fact / from_frame')
        return self


class Warn(StrictModel):
    when: Nonempty
    text: Nonempty


class Overlay(StrictModel):
    """Which derived values the drawing overlay should draw: the position under test and the legal window edges."""
    position: Nonempty
    low: Nonempty
    high: Nonempty


class Quantity(StrictModel):
    """One quantity a consistency rule compares across documents."""
    name: Nonempty
    title: Nonempty
    unit: str | None = None
    tolerance: Annotated[float, Field(ge=0)] = 0.0     # largest difference still counted as agreement (rounding)


class DistinctPair(StrictModel):
    """Two different quantities that look alike (e.g. LBP and LWL): listed as a check, never as a conflict."""
    a: Nonempty
    b: Nonempty
    note: Nonempty


class Rule(StrictModel):
    id: Nonempty
    title: Nonempty
    kind: Literal['expression', 'consistency']
    clause: Nonempty
    edition: Nonempty
    source_ids: tuple[str, ...]
    applicability: Nonempty
    source_text: Nonempty
    inputs: tuple[RuleInput, ...] = ()
    derived: dict[str, str] = {}
    check: str | None = None
    quantities: tuple[Quantity, ...] = ()               # consistency rules only
    distinct_pairs: tuple[DistinctPair, ...] = ()
    precedence: tuple[str, ...] = ()                    # document keys, most authoritative first
    precedence_basis: str | None = None                 # the clause that sets the precedence
    margin: str | None = None
    measured: str | None = None
    unit: str = 'm'
    warn: Warn | None = None
    scan_input: str | None = None
    overlay: Overlay | None = None
    notes: tuple[str, ...] = ()
    source_grade: Literal['primary', 'secondary', 'unverified'] = 'unverified'

    @model_validator(mode='after')
    def shape_matches_kind(self):
        if self.kind == 'expression':
            if not self.inputs or not self.check:
                raise ValueError('an expression rule needs inputs and a check')
            if self.quantities or self.distinct_pairs or self.precedence:
                raise ValueError('quantities / distinct_pairs / precedence belong to consistency rules')
        else:
            if not self.quantities:
                raise ValueError('a consistency rule needs at least one quantity')
            if self.inputs or self.check or self.derived or self.margin or self.measured:
                raise ValueError('a consistency rule takes quantities, not inputs / check / derived / margin / measured')
            declared = [q.name for q in self.quantities]
            if len(set(declared)) != len(declared):
                raise ValueError('duplicate quantity name')
            if self.precedence and not self.precedence_basis:
                raise ValueError('precedence needs precedence_basis (the clause that sets it)')
        return self


def load_sources(path: Path) -> dict[str, str]:
    """Parse the register table: id -> grade (primary / secondary / unverified)."""
    grades = {}
    for line in Path(path).read_text(encoding='utf-8').splitlines():
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if not line.startswith('|') or len(cells) < 4 or cells[0] in ('ID', '') or set(cells[0]) <= {'-'}:
            continue
        verification = cells[-1].lower()
        grades[cells[0]] = ('unverified' if 'unverified' in verification
                            else 'primary' if 'primary' in verification else 'secondary')
    return grades


def load_rule(path: Path, sources: dict[str, str]) -> Rule:
    try:
        rule = Rule.model_validate(yaml.safe_load(Path(path).read_text(encoding='utf-8')))
    except ValueError as exc:
        raise RuleError(f'{Path(path).name}: {exc}') from exc
    if not rule.source_ids:
        raise RuleError(f'{rule.id}: a rule must cite at least one source_id from rules/SOURCES.md')
    unknown = [s for s in rule.source_ids if s not in sources]
    if unknown:
        raise RuleError(f'{rule.id}: source_id not in rules/SOURCES.md: {", ".join(unknown)}')
    if rule.kind == 'consistency':
        return rule.model_copy(update={'source_grade': _worst_grade(rule, sources)})
    known = {i.name for i in rule.inputs}
    expressions = [(f'derived {k}', v) for k, v in rule.derived.items()]
    try:
        for label, text in expressions:
            unresolved = names(parse(text)) - known
            if unresolved:
                raise RuleError(f'{rule.id}: {label} uses undefined names {sorted(unresolved)}')
            known.add(label.removeprefix('derived '))
        for label, text, extra in (('check', rule.check, set()), ('margin', rule.margin, set()), ('measured', rule.measured, set()),
                                   ('warn.when', rule.warn.when if rule.warn else None, {'margin'})):
            if text is None:
                continue
            unresolved = names(parse(text)) - known - extra
            if unresolved:
                raise RuleError(f'{rule.id}: {label} uses undefined names {sorted(unresolved)}')
    except ExpressionError as exc:
        raise RuleError(f'{rule.id}: {exc}') from exc
    if rule.overlay:
        missing = {rule.overlay.position, rule.overlay.low, rule.overlay.high} - known
        if missing:
            raise RuleError(f'{rule.id}: overlay names undefined values {sorted(missing)}')
    return rule.model_copy(update={'source_grade': _worst_grade(rule, sources)})


def _worst_grade(rule: Rule, sources: dict[str, str]) -> str:
    order = ('unverified', 'secondary', 'primary')
    return min((sources[s] for s in rule.source_ids), key=order.index)


def load_rules(directory: Path) -> dict[str, Rule]:
    directory = Path(directory)
    sources = load_sources(directory / 'SOURCES.md')
    rules = {}
    for path in sorted(directory.glob('*.yaml')):
        rule = load_rule(path, sources)
        if rule.id in rules:
            raise RuleError(f'Duplicate rule id {rule.id}')
        rules[rule.id] = rule
    return rules
