"""Historical SOLAS II-1/12.1 arithmetic only; no LLM compliance decisions."""
import math
from decimal import Decimal

from src.engine.model import Evidence, Finding, StrictModel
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


def evaluate(drawing: DanaDrawing, *, assume_demo_basis: bool = False,
             what_if_frame: float | None = None, applicable: bool | None = None) -> Finding:
    if what_if_frame is not None and (not math.isfinite(what_if_frame) or what_if_frame < 0):
        raise ValueError('Hypothetical frame must be finite and nonnegative')
    evidence = [drawing.calibration.evidence]
    for fact in (drawing.lpp_m, drawing.frame_spacing_m):
        if fact is not None:
            evidence.append(fact.evidence)
    if drawing.bulkheads:
        evidence.append(max(drawing.bulkheads, key=lambda b: b.frame).evidence)
    common = dict(rule_id='R1', clause='SOLAS II-1/12.1', rule_edition=RULE_EDITION,
                  rule_source=RULE_SOURCE, source_grade='primary', unit='m',
                  evidence=tuple(evidence), confidence=min(e.confidence for e in evidence))
    if applicable is False:
        return Finding(**common, verdict='NOT_APPLICABLE', limit='Historical 12.1 window',
                       arithmetic='Not evaluated: caller explicitly marked the rule inapplicable.',
                       applicability_reason='Explicit non-applicability input; no vessel-wide inference.')
    if not assume_demo_basis:
        return Finding(**common, verdict='NOT_EVALUABLE', limit='Historical 12.1 window',
                       arithmetic='Not evaluated: L, FP datum, bow correction and statutory applicability are unconfirmed.',
                       applicability_reason='Use an explicit benchmark basis to demonstrate the arithmetic, not certify the ship.')
    missing = list(drawing.issues)
    if drawing.lpp_m is None:
        missing.append('LPP is missing')
    if drawing.frame_spacing_m is None:
        missing.append('Frame spacing is missing')
    if not drawing.bulkheads:
        missing.append('Collision-bulkhead marker is missing')
    if drawing.calibration.max_residual_frames > .05:
        missing.append('Frame calibration residual exceeds 0.05 frame')
    if missing:
        return Finding(**common, verdict='NOT_EVALUABLE', limit='Cannot compute reliable window',
                       arithmetic='; '.join(missing), applicability_reason=ASSUMPTIONS[0],
                       assumptions=ASSUMPTIONS)
    length = drawing.lpp_m.value
    spacing = drawing.frame_spacing_m.value
    mark = max(drawing.bulkheads, key=lambda b: b.frame)
    frame = mark.frame if what_if_frame is None else what_if_frame
    bounds = window(length, length, spacing)
    # Nanometre rounding only removes binary-float noise from frame inputs at an exact boundary.
    # Display rounding (2 decimals) is never used for the verdict.
    distance = (Decimal(str(length)) - Decimal(str(frame)) * Decimal(str(spacing))).quantize(Decimal('.000000001'))
    lower, upper = Decimal(str(bounds.lower_m)), Decimal(str(bounds.upper_m))
    margin = min(distance - lower, upper - distance)
    verdict = 'PASS' if lower <= distance <= upper else 'FAIL'
    assumptions = list(ASSUMPTIONS)
    if what_if_frame is not None:
        assumptions.append(f'HYPOTHETICAL: collision bulkhead moved from frame {mark.frame:g} to {frame:g}; source drawing unchanged.')
        original = mark.evidence.bbox
        x = drawing.calibration.point_at(frame)
        evidence.append(Evidence(document=drawing.document, sha256=drawing.sha256, page=drawing.page,
                                 bbox=(x-2, original[1], x+2, original[3]), frame=frame,
                                 method='user_input', confidence=1))
    warnings = ('Low margin: less than half a frame spacing.',) if verdict == 'PASS' and margin < Decimal(str(spacing)) / 2 else ()
    return Finding(**(common | {'evidence': tuple(evidence)}), verdict=verdict,
                   measured_value=float(distance), margin=float(margin),
                   limit=f'{bounds.lower_m:.2f} <= d <= {bounds.upper_m:.2f} m (inclusive)',
                   arithmetic=f'{length:.2f} - {frame:g} * {spacing:.2f} = {distance:.9f} m; '
                              f'window [{bounds.lower_m:.2f}, {bounds.upper_m:.2f}] m',
                   applicability_reason=ASSUMPTIONS[0], assumptions=tuple(assumptions), warnings=warnings)
