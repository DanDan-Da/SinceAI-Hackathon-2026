"""Read-only adapter for the Dana V vector-PDF layout, not a universal GA parser."""
import hashlib
import re
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Annotated

import pymupdf
from pydantic import Field

from src.engine.model import BBox, Evidence, StrictModel


class ExtractionError(ValueError):
    pass


class NumberFact(StrictModel):
    value: Annotated[float, Field(gt=0)]
    evidence: Evidence


class FrameCalibration(StrictModel):
    frames_per_point: Annotated[float, Field(gt=0)]
    intercept: float
    max_residual_frames: Annotated[float, Field(ge=0)]
    row_bbox: BBox
    evidence: Evidence

    def frame_at(self, x: float) -> float:
        return self.frames_per_point * x + self.intercept

    def point_at(self, frame: float) -> float:
        return (frame - self.intercept) / self.frames_per_point


class BulkheadMark(StrictModel):
    frame: float
    raw_frame: float
    evidence: Evidence


class DanaDrawing(StrictModel):
    document: str
    sha256: str
    page: int = 1
    page_size: tuple[float, float]
    layer_count: int
    profile_bbox: BBox
    calibration: FrameCalibration
    lpp_m: NumberFact | None
    frame_spacing_m: NumberFact | None
    bulkheads: tuple[BulkheadMark, ...]
    issues: tuple[str, ...] = ()


def fit_frame_row(points: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Least-squares x→frame, rejecting an unreliable scale rather than guessing."""
    if len(points) < 3:
        raise ExtractionError('Need at least three frame labels')
    xs, frames = zip(*points)
    mx, mf = statistics.mean(xs), statistics.mean(frames)
    variance = sum((x - mx) ** 2 for x in xs)
    if variance == 0:
        raise ExtractionError('Degenerate frame row')
    slope = sum((x - mx) * (f - mf) for x, f in points) / variance
    intercept = mf - slope * mx
    residual = max(abs(slope * x + intercept - f) for x, f in points)
    if slope <= 0 or residual > .05:
        raise ExtractionError(f'Unreliable frame scale: residual={residual:.4f} frame')
    return slope, intercept, residual


def extract_dana_v(path: Path) -> DanaDrawing:
    path = Path(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    with pymupdf.open(path) as document:
        if len(document) != 1:
            raise ExtractionError('Dana V adapter expects a single-page general arrangement')
        page = document[0]
        words = page.get_text('words')
        if not any(w[4] == 'PROFILE' and w[1] < page.rect.height / 4 for w in words):
            raise ExtractionError('No Dana V PROFILE view found')
        rows = defaultdict(list)
        all_rows = defaultdict(list)
        for w in words:
            all_rows[round(w[1])].append(w)
            if re.fullmatch(r'-?\d{1,3}', w[4]) and w[1] < page.rect.height / 4:
                rows[round(w[1])].append(w)
        candidates = sorted(rows.values(), key=len, reverse=True)
        if not candidates or len(candidates[0]) < 10:
            raise ExtractionError('No reliable profile frame row')
        if len(candidates) > 1 and len(candidates[0]) == len(candidates[1]):
            raise ExtractionError('Ambiguous profile frame rows')
        row = sorted(candidates[0], key=lambda w: w[0])
        slope, intercept, residual = fit_frame_row([
            ((w[0] + w[2]) / 2, float(w[4])) for w in row
        ])
        row_y = statistics.mean(w[1] for w in row)

        def evidence(word, frame=None):
            # The quote is taken directly from the source word; no LLM or reformatted quote.
            return Evidence(document=path.name, sha256=digest, page=1,
                            bbox=tuple(word[:4]), method='text', quote=word[4], frame=frame,
                            confidence=.95)

        first = row[0]
        calibration = FrameCalibration(frames_per_point=slope, intercept=intercept,
                                      max_residual_frames=residual,
                                      row_bbox=(row[0][0], min(w[1] for w in row),
                                                row[-1][2], max(w[3] for w in row)),
                                      evidence=evidence(first, float(first[4])))

        def particular(label: str) -> NumberFact | None:
            matches = []
            for line in all_rows.values():
                line = sorted(line, key=lambda w: w[0])
                text = ' '.join(w[4] for w in line)
                if label not in text:
                    continue
                for w in line:
                    if re.fullmatch(r'\d+[,.]\d+', w[4]):
                        matches.append(w)
            if len(matches) != 1:
                return None
            word = matches[0]
            return NumberFact(value=float(word[4].replace(',', '.')), evidence=evidence(word))

        marks = []
        for w in words:
            if w[4] not in ('WT', 'W.T.') or not row_y + 3 < w[1] < row_y + 30:
                continue
            raw_frame = calibration.frame_at((w[0] + w[2]) / 2)
            frame = round(raw_frame)
            if abs(raw_frame - frame) > .1:
                raise ExtractionError('WT marker is not aligned with a frame within 0.1 frame')
            marks.append(BulkheadMark(frame=frame, raw_frame=raw_frame,
                                      evidence=evidence(w, frame)))
        marks.sort(key=lambda m: m.frame)
        if len({m.frame for m in marks}) != len(marks):
            raise ExtractionError('Duplicate WT markers in profile')
        lpp, spacing = particular('LENGTH BETWEEN P.P.'), particular('FRAME SPACING')
        issues = []
        if lpp is None:
            issues.append('LPP not found uniquely in the particulars')
        if spacing is None:
            issues.append('Frame spacing not found uniquely in the particulars')
        if not marks:
            issues.append('No WT marks found under profile')
        return DanaDrawing(document=path.name, sha256=digest,
                           page_size=(page.rect.width, page.rect.height),
                           layer_count=len(document.get_ocgs()),
                           profile_bbox=(max(0, row[0][0] - 20), max(0, row_y - 710),
                                         min(page.rect.width, row[-1][2] + 85), row_y + 45),
                           calibration=calibration, lpp_m=lpp, frame_spacing_m=spacing,
                           bulkheads=tuple(marks), issues=tuple(issues))
