"""Rules-as-data engine. Knows nothing about SOLAS, ship names or frame numbers.

Resolves a rule's inputs from a ship file, then evaluates the check exactly (Decimal). An unknown input with a
range is an interval and an unknown with candidates is a discrete set; the result is PASS (holds for every
value), FAIL (holds for none) or DEPENDS_ON the variable, with the exact thresholds. Unknown without a
range -> NOT_EVALUABLE. A final PASS/FAIL needs every input VERIFIED; if any input is ASSUMED (a placeholder,
range or candidate set) a result that holds across the whole assumed range is only PROVISIONAL_PASS / PROVISIONAL_FAIL.
Nothing is ever defaulted.
"""
import itertools
import re
from dataclasses import dataclass, field
from decimal import Decimal

from src.engine.expr import Interval, evaluate, names, parse, point
from src.engine.loader import Rule
from src.engine.model import Conditional, Evidence, Finding, Input, Mode, Provisional
from src.engine.ship import LENGTH_TO_M, Fact, Ship, ShipError

SAMPLES = 400
BISECTIONS = 90
GRID = 20                      # 2-unknown classification grid: (GRID + 1) ** 2 exact evaluations
NANOMETRE = Decimal('1e-9')    # positions are resolved to 1 nm: absorbs binary-float noise in frame inputs


class EngineError(ValueError):
    pass


@dataclass
class EngineResult:
    rule_id: str
    outcome: str      # PASS | FAIL (all inputs verified) | PROVISIONAL_PASS | PROVISIONAL_FAIL | DEPENDS_ON | NOT_EVALUABLE
    finding: Finding
    frame: float | None = None
    thresholds: tuple[float, ...] = ()
    pass_when: str | None = None


@dataclass
class Dom:
    name: str
    fact: Fact
    kind: str                        # fixed | range | set | missing
    factor: Decimal = Decimal(1)     # native unit -> metres (1 for non-lengths)
    lo: Decimal | None = None
    hi: Decimal | None = None
    values: tuple = ()
    status: str = 'CONFIRMED'
    deps: tuple = ()                 # computed facts: the fact names the expression uses


def _num(v) -> Decimal:
    return Decimal(str(v))


def _resolve(name: str, fact: Fact | None, unit: str | None, overrides: dict) -> Dom:
    if name in overrides:
        v = overrides[name]
        base = fact or Fact(source='override')
        fact = Fact(value=v, unit=base.unit, source=f'override {name}={v} (HYPOTHETICAL)', assumed=True,
                    note='HYPOTHETICAL override supplied at run time', settled_by=base.settled_by)
    if fact is None:
        fact = Fact(source='not present in the ship file')
    if fact.expr:
        return Dom(name, fact, 'computed', LENGTH_TO_M.get(fact.unit, Decimal(1)), status='CONFIRMED')
    if unit == 'm' and fact.unit not in LENGTH_TO_M:
        raise EngineError(f'{name}: the rule needs a length but the ship file gives unit {fact.unit!r}')
    if unit not in (None, 'm') and fact.unit not in (None, unit):
        raise EngineError(f'{name}: unit {fact.unit!r} does not match the rule unit {unit!r}')
    factor = LENGTH_TO_M.get(fact.unit, Decimal(1)) if (unit == 'm' or fact.unit in LENGTH_TO_M) else Decimal(1)
    if fact.value is not None:
        if isinstance(fact.value, str):
            return Dom(name, fact, 'fixed', factor, values=(fact.value,), status='ASSUMED' if fact.assumed else 'CONFIRMED')
        v = _num(fact.value) * factor
        return Dom(name, fact, 'fixed', factor, v, v, status='ASSUMED' if fact.assumed else 'CONFIRMED')
    if fact.range:
        return Dom(name, fact, 'range', factor, _num(fact.range[0]) * factor, _num(fact.range[1]) * factor, status='RANGE')
    if fact.candidates:
        vals = tuple(c if isinstance(c, str) else _num(c) * factor for c in fact.candidates)
        return Dom(name, fact, 'set', factor, values=vals, status='RANGE')
    return Dom(name, fact, 'missing', factor, status='MISSING')


def _norm_zero(v) -> str:
    """frame_zero may be written descriptively ("FP-side/forward datum"): AP = frames increase forward, FP = frames increase aft."""
    s = str(v).strip().upper()
    if s.startswith('FP'):
        return 'FP'
    if s.startswith('AP'):
        return 'AP'
    raise EngineError(f'frame_zero must be an AP or an FP datum, got {v!r}')


def _native(dom: Dom, v: Decimal) -> float:
    return float((v / dom.factor).quantize(Decimal('1e-9')))


def _fmt(v: Decimal, unit: str | None = None) -> str:
    text = f'{v.quantize(Decimal("1e-6")).normalize():f}'
    return f'{text} {unit}' if unit else text


@dataclass
class Setup:
    rule: Rule
    doms: dict[str, Dom]                       # fact name -> domain
    inputs: dict[str, Dom]                     # rule variable -> domain
    frame_inputs: dict[str, str]               # rule variable -> frame fact name
    order: list[str] = field(default_factory=list)   # fact names in report order


def _setup(rule: Rule, ship: Ship, overrides: dict) -> Setup:
    doms, inputs, frames, order = {}, {}, {}, []

    def need(fact_name, unit):
        if fact_name not in doms:
            doms[fact_name] = _resolve(fact_name, ship.get(fact_name), unit, overrides)
            order.append(fact_name)
            if doms[fact_name].kind == 'computed':
                deps = tuple(sorted(names(parse(doms[fact_name].fact.expr))))
                doms[fact_name].deps = deps
                for dep in deps:
                    f = ship.get(dep)
                    need(dep, 'm' if f is not None and f.unit in LENGTH_TO_M else (f.unit if f is not None else None))
        return doms[fact_name]

    for i in rule.inputs:
        if i.fact:
            inputs[i.name] = need(i.fact, i.unit)
        else:
            frames[i.name] = i.from_frame
            need(i.from_frame, 'frame')
    if frames:
        need('frame_zero', None)
        need('frame_spacing', 'm')
        fz = doms['frame_zero']
        fz.values = tuple(_norm_zero(v) for v in fz.values)
        if 'AP' in fz.values:
            need('ap_to_fp', 'm')
        if 'FP' in fz.values:
            need('fp_offset', 'm')
    return Setup(rule, doms, inputs, frames, order)


def _nm(v: Interval) -> Interval:
    return Interval(v.lo.quantize(NANOMETRE), v.hi.quantize(NANOMETRE))


def _box_eval(setup: Setup, assign: dict, box: dict[str, Interval]):
    """Evaluate derived values, check and margin for one discrete assignment and one continuous box."""
    def iv(dom: Dom) -> Interval:
        if dom.kind == 'computed':
            return evaluate(parse(dom.fact.expr), {d: iv(setup.doms[d]) for d in dom.deps})
        if dom.name in box:
            return box[dom.name]
        if dom.kind == 'set':
            return point(assign[dom.name])
        return Interval(dom.lo, dom.hi)

    env, steps = {}, []
    for var, dom in setup.inputs.items():
        env[var] = iv(dom)
        if dom.kind == 'computed':
            steps.append(f'{dom.name} = {dom.fact.expr} = {env[var]} m')
    for var, fact_name in setup.frame_inputs.items():
        f, sp = iv(setup.doms[fact_name]), iv(setup.doms['frame_spacing'])
        fz = assign.get('frame_zero') or setup.doms['frame_zero'].values[0]
        if fz == 'FP':
            fpo = iv(setup.doms['fp_offset'])
            env[var] = _nm(f * sp + fpo)
            steps.append(f'{var} = frame {f} * frame_spacing {sp} m + fp_offset {fpo} m = {env[var]} m aft of the FP (forward datum: frames increase aft)')
        else:
            ap = iv(setup.doms['ap_to_fp'])
            env[var] = _nm(ap - f * sp)
            steps.append(f'{var} = ap_to_fp {ap} m - frame {f} * frame_spacing {sp} m = {env[var]} m aft of the FP (frame 0 at the AP)')
    for name, text in setup.rule.derived.items():
        env[name] = evaluate(parse(text), env)
        steps.append(f'{name} = {text} = {env[name]}')
    tri = evaluate(parse(setup.rule.check), env)
    margin = evaluate(parse(setup.rule.margin), env) if setup.rule.margin else None
    return tri, env, margin, steps


def _corner_margin(setup, assign, cont, verdict, fallback):
    """True worst-case margin over the box: exact point evaluations at every corner and midpoint (exact for
    piecewise-linear rules). The interval margin is only a loose bound because it treats repeated unknowns as independent."""
    if not cont:
        return fallback
    axes = [[d.lo, (d.lo + d.hi) / 2, d.hi] for d in cont]
    samples = [_box_eval(setup, assign, {d.name: point(v) for d, v in zip(cont, combo)})[2]
               for combo in itertools.product(*axes)]
    return _worst_margin(samples, verdict) or fallback


def _scalar(setup, assign, fixed_box, var, v) -> bool:
    tri, *_ = _box_eval(setup, assign, {**fixed_box, var: point(v)})
    return tri is True


def _worst_margin(samples: list, verdict: str):
    """Decisive margin from exact point evaluations: smallest for PASS, closest to zero for FAIL.
    (Interval arithmetic over-approximates and can give a margin whose sign contradicts the verdict.)"""
    margins = [m for m in samples if m is not None]
    if not margins:
        return None
    return Interval(min(m.lo for m in margins), min(m.lo for m in margins)) if verdict == 'PASS' \
        else Interval(max(m.hi for m in margins), max(m.hi for m in margins))


def _sweep(setup, assign, other, var, lo, hi):
    xs = [lo + (hi - lo) * i / SAMPLES for i in range(SAMPLES + 1)]
    vals = [_scalar(setup, assign, other, var, x) for x in xs]
    thresholds, intervals, start = [], [], (xs[0] if vals[0] else None)
    for i in range(SAMPLES):
        if vals[i] == vals[i + 1]:
            continue
        a, b = xs[i], xs[i + 1]
        for _ in range(BISECTIONS):
            mid = (a + b) / 2
            if _scalar(setup, assign, other, var, mid) == vals[i]:
                a = mid
            else:
                b = mid
        pass_side = a if vals[i] else b
        thresholds.append(pass_side)
        if vals[i]:
            intervals.append((start, pass_side))
            start = None
        else:
            start = pass_side
    if vals[-1] and start is not None:
        intervals.append((start, xs[-1]))
    return thresholds, intervals


@dataclass
class ComboResult:
    assign: dict
    state: str                       # PASS | FAIL | DEPENDS
    var: str | None = None
    thresholds: list = field(default_factory=list)
    intervals: list = field(default_factory=list)
    slices: list = field(default_factory=list)   # (second var name | None, its value | None, thresholds, intervals)
    margin: Interval | None = None
    env: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)


def _classify(setup: Setup, assign: dict) -> ComboResult:
    cont = [d for d in setup.doms.values() if d.kind == 'range']
    if len(cont) > 2:
        raise EngineError('At most two unknown ranges are supported per check')
    box = {d.name: Interval(d.lo, d.hi) for d in cont}
    tri, env, margin, steps = _box_eval(setup, assign, box)
    if tri is not None:
        verdict = 'PASS' if tri else 'FAIL'
        return ComboResult(assign, verdict, margin=_corner_margin(setup, assign, cont, verdict, margin), env=env, steps=steps)
    # Interval arithmetic is inconclusive (it over-approximates): confirm by sweep + bisection.
    first = cont[0]
    if len(cont) == 1:
        thresholds, intervals = _sweep(setup, assign, {}, first.name, first.lo, first.hi)
        if not thresholds:
            full = _scalar(setup, assign, {}, first.name, first.lo)
            xs = [first.lo + (first.hi - first.lo) * i / 40 for i in range(41)]
            m = _worst_margin([_box_eval(setup, assign, {first.name: point(x)})[2] for x in xs], 'PASS' if full else 'FAIL')
            return ComboResult(assign, 'PASS' if full else 'FAIL', margin=m, env=env, steps=steps)
        return ComboResult(assign, 'DEPENDS', first.name, thresholds, intervals, [(None, None, thresholds, intervals)],
                           margin, env, steps)
    second = cont[1]
    n = GRID
    points = [_box_eval(setup, assign, {first.name: point(first.lo + (first.hi - first.lo) * i / n),
                                        second.name: point(second.lo + (second.hi - second.lo) * j / n)})
              for i in range(n + 1) for j in range(n + 1)]
    grid = [t is True for t, *_ in points]
    if all(grid) or not any(grid):
        verdict = 'PASS' if all(grid) else 'FAIL'
        return ComboResult(assign, verdict, margin=_worst_margin([m for _, _, m, _ in points], verdict), env=env, steps=steps)
    slices, thresholds = [], []
    for v in (second.lo, (second.lo + second.hi) / 2, second.hi):
        thr, ints = _sweep(setup, assign, {second.name: point(v)}, first.name, first.lo, first.hi)
        slices.append((second.name, v, thr, ints))
        thresholds += thr
    return ComboResult(assign, 'DEPENDS', first.name, sorted(set(thresholds)), slices[0][3], slices, margin, env, steps)


def _intervals_text(dom: Dom, var: str, intervals, unit) -> str:
    parts = []
    for a, b in intervals:
        if a <= dom.lo and b >= dom.hi:
            parts.append(f'any {var}')
        elif a <= dom.lo:
            parts.append(f'{var} <= {_fmt(b / dom.factor, unit)}')
        elif b >= dom.hi:
            parts.append(f'{var} >= {_fmt(a / dom.factor, unit)}')
        else:
            parts.append(f'{_fmt(a / dom.factor, unit)} <= {var} <= {_fmt(b / dom.factor, unit)}')
    return ' or '.join(parts) or f'no {var} in its range'


def _slices_text(setup: Setup, r: ComboResult) -> str:
    first = setup.doms[r.var]
    name = _varname(setup, first)
    parts = []
    for second, value, _, intervals in r.slices:
        text = _intervals_text(first, name, intervals, first.fact.unit)
        if second:
            sd = setup.doms[second]
            parts.append(f'with {_varname(setup, sd)} = {_fmt(value / sd.factor, sd.fact.unit)}: {text}')
        else:
            parts.append(text)
    return '; '.join(parts)


def _varname(setup: Setup, dom: Dom) -> str:
    """The rule's own name for an input (x), falling back to the fact name."""
    return next((v for v, d in setup.inputs.items() if d is dom), dom.name)


def _render(text: str, env: dict) -> str:
    return re.sub(r'[A-Za-z_]\w*', lambda m: str(env[m.group()]) if m.group() in env else m.group(), text)


def _input_for(ship: Ship, dom: Dom) -> Input:
    ev = ship.evidence_for(dom.name, dom.fact)
    unit = dom.fact.unit
    if dom.kind == 'missing':
        return Input(name=dom.name, value=None, unit=unit, status='MISSING', source=ev)
    if dom.kind == 'range':
        lo, hi = dom.fact.range
        return Input(name=dom.name, value=f'{lo:g}..{hi:g} {unit or ""}'.strip(), unit=unit, status='RANGE',
                     range=(float(lo), float(hi)), source=ev, note=dom.fact.note)
    if dom.kind == 'set':
        return Input(name=dom.name, value='|'.join(map(str, dom.fact.candidates)), unit=unit, status='RANGE',
                     candidates=tuple(str(c) for c in dom.fact.candidates), source=ev, note=dom.fact.note)
    value = dom.fact.value
    return Input(name=dom.name, value=float(value) if isinstance(value, (int, float)) else value, unit=unit,
                 status=dom.status, source=ev, note=dom.fact.note)


def _assumed_text(i: Input) -> str:
    """One line per assumed input; ranges and candidate sets are always shown."""
    if i.status == 'RANGE':
        return f'{i.name}: {i.value} ({"assumed candidates" if i.candidates else "assumed range"})'
    value = f'{i.value:g}' if isinstance(i.value, float) else str(i.value)
    return f'{i.name} = {value}{" " + i.unit if i.unit and not isinstance(i.value, str) else ""} (assumed)'


def check(rule: Rule, ship: Ship, overrides: dict | None = None, mode: Mode | None = None) -> EngineResult:
    overrides = dict(overrides or {})
    mode = mode or ship.mode
    setup = _setup(rule, ship, overrides)
    doms = [setup.doms[n] for n in setup.order if setup.doms[n].kind != 'computed']
    inputs = tuple(_input_for(ship, d) for d in doms)
    evidence = tuple({e.model_dump_json(): e for e in (i.source for i in inputs)}.values())
    common = dict(rule_id=rule.id, clause=rule.clause, rule_edition=rule.edition,
                  rule_source=','.join(rule.source_ids), source_grade=rule.source_grade, mode=mode,
                  inputs=inputs, evidence=evidence, confidence=min(e.confidence for e in evidence),
                  applicability_reason=rule.applicability, unit=rule.unit,
                  assumptions=tuple(f'{i.name}: {i.note or "assumed"}' for i in inputs if i.status == 'ASSUMED'))
    missing = tuple(i.name for i in inputs if i.status == 'MISSING')
    unsettled = tuple(i.name for i in inputs if i.status != 'CONFIRMED')       # ASSUMED, RANGE or MISSING
    settle = tuple(dict.fromkeys(
        f'{i.name}: {setup.doms[i.name].fact.settled_by or f"a document stating {i.name}"}' for i in inputs if i.status != 'CONFIRMED'))
    common['assumptions'] = tuple(f'{i.name}: {i.note or "assumed"}' for i in inputs if i.status in ('ASSUMED', 'RANGE'))
    common['settle_with'] = settle
    if missing:
        return EngineResult(rule.id, 'NOT_EVALUABLE', Finding(
            **common, verdict='NOT_EVALUABLE', missing_inputs=unsettled, limit='Not computed',
            arithmetic=f'Not evaluated: {", ".join(missing)} {"is" if len(missing) == 1 else "are"} unknown with no range.'))

    discrete = [d for d in setup.doms.values() if d.kind == 'set']
    combos = [dict(zip((d.name for d in discrete), vals)) for vals in itertools.product(*(d.values for d in discrete))] or [{}]
    results = [_classify(setup, a) for a in combos]
    states = {r.state for r in results}
    first = results[0]
    scale = [f'{d.name}: {d.fact.value:g} {d.fact.unit} = {_fmt(d.lo, "m")} (x {d.factor})'
             for d in doms if d.kind == 'fixed' and d.fact.unit in LENGTH_TO_M and d.fact.unit != 'm'
             and not isinstance(d.fact.value, str)]
    steps = tuple(scale) + tuple(first.steps)
    measured = None
    if rule.measured and len(results) == 1:
        value = evaluate(parse(rule.measured), first.env)
        measured = float(value.lo) if value.is_point else None
    limit = _render(rule.check, first.env)
    if states in ({'PASS'}, {'FAIL'}):
        verdict = states.pop()
        margins = [r.margin for r in results if r.margin is not None]
        margin = (min(m.lo for m in margins) if verdict == 'PASS' else max(m.hi for m in margins)) if margins else None
        warnings = ()
        if verdict == 'PASS' and rule.warn and margin is not None:
            env = dict(first.env, margin=Interval(margin, margin))
            if evaluate(parse(rule.warn.when), env) is True:
                warnings = (rule.warn.text,)
        figures = dict(measured_value=measured, margin=float(margin) if margin is not None else None, limit=limit,
                       arithmetic_steps=steps, warnings=warnings,
                       drawing_location=next((i.source for i in inputs if i.source.bbox), None))
        if unsettled:
            assumed = tuple(_assumed_text(i) for i in inputs if i.status in ('ASSUMED', 'RANGE'))
            return EngineResult(f'{rule.id}', f'PROVISIONAL_{verdict}', Finding(
                **common, verdict='NOT_EVALUABLE', missing_inputs=unsettled, provisional=Provisional(outcome=verdict, assumed=assumed),
                arithmetic=f'{limit} -> provisional {verdict} (holds for every value of: {"; ".join(assumed)})', **figures))
        return EngineResult(rule.id, verdict, Finding(**common, verdict=verdict, arithmetic=f'{limit} -> {verdict}', **figures))

    # DEPENDS_ON: find what the result hinges on.
    hinge = None
    for d in discrete:
        by_value = {}
        for r in results:
            by_value.setdefault(r.assign[d.name], set()).add(r.state)
        if len({frozenset(s) for s in by_value.values()}) > 1:
            hinge = (d, by_value)
            break
    detail = tuple(f'{", ".join(f"{k}={v}" for k, v in r.assign.items()) or "all"}: {r.state}'
                   + (f' ({_slices_text(setup, r)})' if r.var else '') for r in results)
    if hinge:
        d, by_value = hinge
        ok = [str(v) for v, s in by_value.items() if 'FAIL' not in s or 'PASS' in s or 'DEPENDS' in s]
        pass_when = f'passes only if {d.name} is {" or ".join(ok)}' if ok else f'fails for every {d.name}'
        variable, unit, thresholds = d.name, None, ()
        for r in results:
            if r.var and str(r.assign.get(d.name)) in ok:
                thresholds = tuple(_native(setup.doms[r.var], t) for t in r.thresholds)
    else:
        r = next(r for r in results if r.state == 'DEPENDS')
        dom = setup.doms[r.var]
        pass_when = f'passes only if {_slices_text(setup, r)}'
        variable, unit = dom.name, dom.fact.unit
        thresholds = tuple(_native(dom, t) for t in r.thresholds)
    varying = tuple(i.name for i in inputs if i.status == 'RANGE')
    return EngineResult(rule.id, 'DEPENDS_ON', Finding(
        **common, verdict='NOT_EVALUABLE', measured_value=measured, missing_inputs=unsettled,
        limit=limit, arithmetic=f'{limit} depends on {", ".join(varying)}: {pass_when}',
        arithmetic_steps=steps,
        conditional=Conditional(variable=variable, unit=unit, pass_when=pass_when, thresholds=thresholds, detail=detail),
    ), thresholds=thresholds, pass_when=pass_when)


def scan(rule: Rule, ship: Ship, frames, overrides: dict | None = None, mode: Mode | None = None) -> list[EngineResult]:
    """Check the rule once per candidate value of its scan input (e.g. every frame)."""
    if not rule.scan_input:
        raise EngineError(f'{rule.id} declares no scan_input')
    out = []
    for f in frames:
        r = check(rule, ship, {**(overrides or {}), rule.scan_input: f}, mode)
        r.frame = f
        out.append(r)
    return out


def describe(rule: Rule, ship: Ship, overrides: dict | None = None) -> dict:
    """JSON-serialisable view of the resolved facts, for front ends that re-evaluate the rule's own expressions.
    Lengths are in metres; `unit` and `factor` give the ship file's native unit for display."""
    setup = _setup(rule, ship, dict(overrides or {}))
    facts = {}
    for name, d in setup.doms.items():
        base = {'unit': d.fact.unit, 'factor': float(d.factor), 'source': d.fact.source, 'settled_by': d.fact.settled_by,
                'basis': 'ASSUMED' if d.fact.assumed or d.kind in ('range', 'set') or d.status in ('ASSUMED', 'RANGE') else 'VERIFIED'}
        if d.kind == 'computed':
            facts[name] = {**base, 'kind': 'computed', 'expr': d.fact.expr, 'deps': list(d.deps)}
        elif d.kind == 'fixed' and name == 'frame_zero':
            facts[name] = {**base, 'kind': 'zero', 'values': list(d.values)}
        elif d.kind == 'set' and name == 'frame_zero':
            facts[name] = {**base, 'kind': 'zero', 'values': list(d.values)}
        elif d.kind == 'fixed':
            facts[name] = {**base, 'kind': 'fixed', 'value': float(d.lo), 'assumed': d.fact.assumed}
        elif d.kind == 'range':
            facts[name] = {**base, 'kind': 'range', 'lo': float(d.lo), 'hi': float(d.hi)}
        elif d.kind == 'missing':
            facts[name] = {**base, 'kind': 'missing'}
        else:
            raise EngineError(f'{name}: only ranges and frame_zero candidates are supported by front ends')
    for f in facts.values():
        if f['kind'] == 'computed' and any(facts[d]['basis'] == 'ASSUMED' for d in f['deps']):
            f['basis'] = 'ASSUMED'
    return facts
