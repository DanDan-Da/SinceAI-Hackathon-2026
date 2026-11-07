"""Historical SOLAS II-1/12.1 arithmetic only; no LLM compliance decisions."""
import math
from decimal import Decimal

from src.engine.model import Evidence, Finding, Input, StrictModel
from src.extract.dana_v import DanaDrawing

RULE_SOURCE = 'SOLAS-R1'
RULE_EDITION = 'SOLAS II-1/12.1, MSC.216(82) (2006), UK TS 51/2025 reproduction'
ASSUMPTIONS = (
    'BENCHMARK ONLY: the historical SOLAS II-1/12.1 window is assumed applicable; vessel statutory applicability is unverified.',
    'A1: frame 0 is AP and FP is LPP metres forward of frame 0.',
    'A2: statutory L is approximated by the drawing LPP; this is not a verified statutory length.',
    'A3: the forwardmost profile WT marker is treated as the collision bulkhead; structural watertightness is not checked.',
    'A4: no forward bow-reference correction is applied; historical 12.2 needs separate confirmation.',
)


class CollisionWindow(StrictModel):
    lower_m: float
    upper_m: float
    min_frame: float
    max_frame: float


def window(length_m: float, fp_m: float, spacing_m: float) -> CollisionWindow:
    if not all(math.isfinite(v) and v > 0 for v in (length_m, fp_m, spacing_m)):
        raise ValueError('Length, FP position and frame spacing must be finite and positive')
    length, fp, spacing = map(lambda v: Decimal(str(v)), (length_m, fp_m, spacing_m))
    lower = min(Decimal('.05') * length, Decimal('10'))
    upper = max(Decimal('.08') * length, Decimal('.05') * length + 3)
    return CollisionWindow(lower_m=float(lower), upper_m=float(upper),
                           min_frame=float((fp - upper) / spacing),
                           max_frame=float((fp - lower) / spacing))


def _inputs(drawing: DanaDrawing) -> tuple[Input, ...]:
    """R1's inputs with provenance. Basis items are ASSUMED (a stated value, not a sourced fact)."""
    lpp, spacing = drawing.lpp_m, drawing.frame_spacing_m
    mark = max(drawing.bulkheads, key=lambda b: b.frame) if drawing.bulkheads else None
    def fact(name, f, note=None, status='CONFIRMED'):
        if f is None:
            return Input(name=name, value=None, unit='m', status='MISSING')
        return Input(name=name, value=f.value, unit='m', status=status, source=f.evidence, note=note)
    return (
        fact('frame_spacing', spacing),
        fact('statutory_length', lpp, status='ASSUMED',
             note='L per SOLAS II-1/2 is the Load Line length; approximated here by drawing LPP (A2).'),
        Input(name='collision_bulkhead_frame', value=mark.frame, unit='frame', status='CONFIRMED',
              source=mark.evidence) if mark else
        Input(name='collision_bulkhead_frame', value=None, unit='frame', status='MISSING'),
        Input(name='fp_position', value='FP = LPP forward of frame 0 (AP)', status='ASSUMED', note='A1'),
        Input(name='collision_bulkhead_identity', value='forwardmost profile WT marker', status='ASSUMED', note='A3'),
        Input(name='bow_reference', value='no bulbous-bow/forward-reference adjustment', status='ASSUMED', note='A4'),
        Input(name='applicability', value='historical II-1/12.1 assumed applicable', status='ASSUMED',
              note='Ship type, length, keel date and Administration not established.'),
    )


def evaluate(drawing: DanaDrawing, *, assume_demo_basis: bool = False,
             what_if_frame: float | None = None, applicable: bool | None = None) -> Finding:
    if what_if_frame is not None and (not math.isfinite(what_if_frame) or what_if_frame < 0):
        raise ValueError('Hypothetical frame must be finite and nonnegative')
    evidence = [drawing.calibration.evidence]
    for fact in (drawing.lpp_m, drawing.frame_spacing_m):
        if fact is not None:
            evidence.append(fact.evidence)
    mark = max(drawing.bulkheads, key=lambda b: b.frame) if drawing.bulkheads else None
    if mark:
        evidence.append(mark.evidence)
    mode = 'BENCHMARK' if assume_demo_basis else 'ASSESSMENT'
    inputs = _inputs(drawing)
    blocked = ('ASSUMED', 'MISSING') if mode == 'ASSESSMENT' else ('MISSING',)
    blocking = [i.name for i in inputs if i.required and i.status in blocked]
    common = dict(rule_id='R1', clause='SOLAS II-1/12.1', rule_edition=RULE_EDITION,
                  rule_source=RULE_SOURCE, source_grade='primary', unit='m', mode=mode, inputs=inputs,
                  drawing_location=mark.evidence if mark else None,
                  evidence=tuple(evidence), confidence=min(e.confidence for e in evidence))
    if applicable is False:
        return Finding(**common, verdict='NOT_APPLICABLE', limit='Historical 12.1 window',
                       arithmetic='Not evaluated: caller explicitly marked the rule inapplicable.',
                       applicability_reason='Explicit non-applicability input; no vessel-wide inference.')
    if not assume_demo_basis:
        return Finding(**common, verdict='NOT_EVALUABLE', limit='Historical 12.1 window',
                       missing_inputs=tuple(blocking),
                       arithmetic='Not evaluated: L, FP datum, bow correction and statutory applicability are unconfirmed.',
                       applicability_reason='Use an explicit benchmark basis to demonstrate the arithmetic, not certify the ship.')
    problems = list(drawing.issues)
    if drawing.calibration.max_residual_frames > .05:
        problems.append('Frame calibration residual exceeds 0.05 frame')
    if blocking or problems:
        labels = {'statutory_length': 'LPP is missing', 'frame_spacing': 'Frame spacing is missing',
                  'collision_bulkhead_frame': 'Collision-bulkhead marker is missing'}
        return Finding(**common, verdict='NOT_EVALUABLE', limit='Cannot compute reliable window',
                       missing_inputs=tuple(blocking + problems),
                       arithmetic='; '.join([labels.get(n, n) for n in blocking] + problems),
                       applicability_reason=ASSUMPTIONS[0], assumptions=ASSUMPTIONS)
    length = drawing.lpp_m.value
    spacing = drawing.frame_spacing_m.value
    frame = mark.frame if what_if_frame is None else what_if_frame
    bounds = window(length, length, spacing)
    # Nanometre rounding only removes binary-float noise from frame inputs at an exact boundary.
    # Display rounding (2 decimals) is never used for the verdict.
    distance = (Decimal(str(length)) - Decimal(str(frame)) * Decimal(str(spacing))).quantize(Decimal('.000000001'))
    lower, upper = Decimal(str(bounds.lower_m)), Decimal(str(bounds.upper_m))
    margin = min(distance - lower, upper - distance)
    verdict = 'PASS' if lower <= distance <= upper else 'FAIL'
    assumptions = list(ASSUMPTIONS)
    location = mark.evidence
    if what_if_frame is not None:
        assumptions.append(f'HYPOTHETICAL: collision bulkhead moved from frame {mark.frame:g} to {frame:g}; source drawing unchanged.')
        original = mark.evidence.bbox
        x = drawing.calibration.point_at(frame)
        location = Evidence(document=drawing.document, sha256=drawing.sha256, page=drawing.page,
                            bbox=(x-2, original[1], x+2, original[3]), frame=frame,
                            method='user_input', confidence=1)
        evidence.append(location)
        inputs = tuple(i.model_copy(update={'value': frame, 'status': 'ASSUMED', 'source': location,
                                            'note': 'HYPOTHETICAL what-if position'})
                       if i.name == 'collision_bulkhead_frame' else i for i in inputs)
    steps = (f'L = {length:.2f} m (LPP, assumed), FP at {length:.2f} m from frame 0',
             f'lower = min(0.05 * {length:.2f}, 10) = {bounds.lower_m:.2f} m',
             f'upper = max(0.08 * {length:.2f}, 0.05 * {length:.2f} + 3) = {bounds.upper_m:.2f} m',
             f'd = {length:.2f} - {frame:g} * {spacing:.2f} = {distance:.2f} m',
             f'{bounds.lower_m:.2f} <= {distance:.2f} <= {bounds.upper_m:.2f} -> {verdict}, margin {margin:.2f} m')
    warnings = ('Low margin: less than half a frame spacing.',) if verdict == 'PASS' and margin < Decimal(str(spacing)) / 2 else ()
    return Finding(**(common | {'evidence': tuple(evidence), 'inputs': inputs, 'drawing_location': location}),
                   verdict=verdict, measured_value=float(distance), margin=float(margin),
                   limit=f'{bounds.lower_m:.2f} <= d <= {bounds.upper_m:.2f} m (inclusive)',
                   arithmetic=f'{length:.2f} - {frame:g} * {spacing:.2f} = {distance:.9f} m; '
                              f'window [{bounds.lower_m:.2f}, {bounds.upper_m:.2f}] m',
                   arithmetic_steps=steps,
                   applicability_reason=ASSUMPTIONS[0], assumptions=tuple(assumptions), warnings=warnings)
