"""R3 engine: `kind: consistency` rules. The same quantity stated in several documents of one ship must agree.

Deterministic, no LLM. Facts arrive as typed Claims (value + Evidence with a verbatim quote), grouped by quantity.
Outcomes follow the engine vocabulary:
  PASS / FAIL               every claim is verified and >= 2 documents state the quantity
  PROVISIONAL_PASS / _FAIL  the same, but a claim is assumed, or only one document states the quantity
                            (nothing contradicts it, nothing confirms it: never a silent pass)
  CHECK                     two different quantities that look alike (LBP vs LWL): shown, never counted as a conflict
Precedence (e.g. "the specification prevails over the GA") is reported as a warning; it never turns a FAIL into a PASS.
Quantities with no claim at all are returned in `no_claims` (a Finding needs an evidence pointer), never dropped silently.
"""
from dataclasses import dataclass
from itertools import combinations

from src.engine.engine import EngineResult
from src.engine.loader import Rule
from src.engine.model import Evidence, Finding, Input, Nonempty, Provisional, StrictModel


class Claim(StrictModel):
    """One document's statement of one quantity."""
    quantity: Nonempty
    value: float
    unit: str | None = None
    document: Nonempty                 # role key used by the rule's precedence list, e.g. 'spec', 'ga'
    revision: str | None = None        # which edition of the document the value comes from
    assumed: bool = False              # True: not read from the document itself
    derivation: str | None = None      # e.g. "2 x 15" when the value is computed from stated figures
    evidence: Evidence

    @property
    def label(self) -> str:
        return f'{self.document}{f" ({self.revision})" if self.revision else ""}'


@dataclass
class ConsistencyReport:
    results: list[EngineResult]
    no_claims: tuple[str, ...] = ()


def _g(v: float) -> str:
    return f'{v:g}'


def _describe(c: Claim, unit: str | None) -> str:
    where = f'{c.evidence.document} p.{c.evidence.page}'
    deriv = f' = {c.derivation}' if c.derivation else ''
    return f'{c.label} states {_g(c.value)}{" " + unit if unit else ""}{deriv} [{where}: "{c.evidence.quote}"]'


def _inputs(claims: list[Claim]) -> tuple[Input, ...]:
    return tuple(Input(name=f'{c.quantity}@{c.label}', value=c.value, unit=c.unit,
                       status='ASSUMED' if c.assumed else 'CONFIRMED', source=c.evidence,
                       note='assumed value' if c.assumed else c.derivation) for c in claims)


def _common(rule: Rule, claims: list[Claim], rule_id: str) -> dict:
    inputs = _inputs(claims)
    evidence = tuple({e.model_dump_json(): e for e in (c.evidence for c in claims)}.values())
    assumed = [i for i in inputs if i.status == 'ASSUMED']
    return dict(rule_id=rule_id, clause=rule.clause, rule_edition=rule.edition, rule_source=','.join(rule.source_ids),
                source_grade=rule.source_grade, inputs=inputs, evidence=evidence,
                confidence=min(e.confidence for e in evidence), applicability_reason=rule.applicability,
                assumptions=tuple(f'{i.name}: {i.note}' for i in assumed),
                drawing_location=next((e for e in evidence if e.bbox), None))


def _precedence_warning(rule: Rule, claims: list[Claim]) -> tuple[str, ...]:
    if not rule.precedence:
        return ()
    for key in rule.precedence:
        hit = [c for c in claims if c.document == key]
        if hit:
            values = ' / '.join(sorted({_g(c.value) for c in hit}))
            return (f'{key} prevails ({rule.precedence_basis}); it states {values}. '
                    'Precedence says which document controls, not that the other document is right.',)
    return ()


def _quantity(rule: Rule, q, claims: list[Claim]) -> EngineResult:
    rule_id = f'{rule.id}.{q.name}'
    units = {c.unit for c in claims}
    if len(units) > 1:
        raise ValueError(f'{q.name}: claims use different units {sorted(map(str, units))}; refusing to compare')
    unit = q.unit or next(iter(units))
    documents = {c.document for c in claims}
    steps = tuple(_describe(c, unit) for c in claims)
    conflicts = [(a, b) for a, b in combinations(claims, 2) if abs(a.value - b.value) > q.tolerance]
    values = [c.value for c in claims]
    spread = max(values) - min(values)
    disagree = tuple(f'{a.label} disagrees with {b.label}: {_g(a.value)} vs {_g(b.value)}'
                     f'{" " + unit if unit else ""} (difference {_g(abs(a.value - b.value))})'
                     for a, b in conflicts)
    common = _common(rule, claims, rule_id)
    tol = f' (tolerance {_g(q.tolerance)})' if q.tolerance else ''
    limit = f'every statement of {q.title.lower()} agrees{tol}'
    unsettled = tuple(i.name for i in common['inputs'] if i.status == 'ASSUMED')
    settle = tuple(f'{i.name}: the document itself stating {q.name}' for i in common['inputs'] if i.status == 'ASSUMED')
    base = dict(**common, unit=unit, limit=limit, arithmetic_steps=steps + disagree,
                measured_value=None, margin=-spread,
                warnings=_precedence_warning(rule, claims) if conflicts else ())
    single = len(documents) < 2
    if conflicts:
        text = f'{q.title}: {len(conflicts)} disagreement(s). ' + '; '.join(disagree)
        outcome = 'FAIL'
    elif single:
        text = f'{q.title}: only {claims[0].label} states it ({_g(claims[0].value)}): not cross-checked'
        outcome = 'PASS'
    else:
        text = f'{q.title}: all {len(claims)} statements agree at {_g(values[0])}{" " + unit if unit else ""}'
        outcome = 'PASS'
    provisional = bool(unsettled) or single
    if not provisional:
        return EngineResult(rule_id, outcome, Finding(**base, verdict=outcome, arithmetic=text))
    why = ('assumed: ' + ', '.join(unsettled)) if unsettled else 'single source'
    if single and not unsettled:
        settle = (f'{q.name}: a second document stating {q.name}',)
        unsettled = (f'{q.name}@second-document',)
    return EngineResult(rule_id, f'PROVISIONAL_{outcome}', Finding(
        **base, verdict='NOT_EVALUABLE', missing_inputs=unsettled, settle_with=settle,
        provisional=Provisional(outcome=outcome, assumed=(why,)), arithmetic=f'{text} -> provisional {outcome} ({why})'))


def _pair(rule: Rule, p, claims_a: list[Claim], claims_b: list[Claim]) -> EngineResult:
    rule_id = f'{rule.id}.{p.a}_vs_{p.b}'
    claims = claims_a + claims_b
    unit = next(iter({c.unit for c in claims}))
    steps = tuple(_describe(c, unit) for c in claims)
    common = _common(rule, claims, rule_id)
    return EngineResult(rule_id, 'CHECK', Finding(
        **common, verdict='NOT_EVALUABLE', unit=unit, arithmetic_steps=steps,
        limit=f'{p.a} and {p.b} are different quantities',
        arithmetic=f'{p.a} {_g(claims_a[0].value)} vs {p.b} {_g(claims_b[0].value)}: {p.note}',
        warnings=(f'not a conflict: {p.note}',), missing_inputs=(f'{p.a}/{p.b} definitions',),
        settle_with=(f'the document defining {p.a} and {p.b}',)))


def check_consistency(rule: Rule, claims: list[Claim]) -> ConsistencyReport:
    if rule.kind != 'consistency':
        raise ValueError(f'{rule.id} is not a consistency rule')
    declared = {q.name for q in rule.quantities} | {n for p in rule.distinct_pairs for n in (p.a, p.b)}
    unknown = sorted({c.quantity for c in claims} - declared)
    if unknown:
        raise ValueError(f'quantity not declared in rule {rule.id}: {", ".join(unknown)}')
    by_quantity: dict[str, list[Claim]] = {}
    for c in claims:
        by_quantity.setdefault(c.quantity, []).append(c)
    results, empty = [], []
    for q in rule.quantities:
        if q.name in by_quantity:
            results.append(_quantity(rule, q, by_quantity[q.name]))
        else:
            empty.append(q.name)
    for p in rule.distinct_pairs:
        if p.a in by_quantity and p.b in by_quantity:
            results.append(_pair(rule, p, by_quantity[p.a], by_quantity[p.b]))
    return ConsistencyReport(results, tuple(empty))
