"""Shared finding contract for the drawing and document rule streams."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Verdict = Literal['PASS', 'FAIL', 'WARN', 'NOT_APPLICABLE', 'NOT_EVALUABLE']
Nonempty = Annotated[str, Field(min_length=1)]
BBox = tuple[float, float, float, float]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, allow_inf_nan=False)


class Evidence(StrictModel):
    document: Nonempty
    sha256: Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]
    page: Annotated[int, Field(ge=1)]
    bbox: BBox | None = None
    frame: float | None = None
    method: Literal['text', 'vector', 'table', 'ocr', 'llm_quote', 'user_input']
    quote: str | None = None
    confidence: Annotated[float, Field(ge=0, le=1)] = 1.0

    @model_validator(mode='after')
    def require_grounding(self):
        if self.bbox is None and self.frame is None:
            raise ValueError('Evidence needs a drawing bbox or frame')
        if self.bbox is not None:
            x0, y0, x1, y1 = self.bbox
            if x1 <= x0 or y1 <= y0:
                raise ValueError('Evidence bbox must have positive area')
        if self.method in ('text', 'table', 'ocr', 'llm_quote') and not self.quote:
            raise ValueError('Text evidence requires a verbatim quote')
        return self


class Finding(StrictModel):
    rule_id: Nonempty
    verdict: Verdict
    clause: Nonempty
    rule_edition: Nonempty
    rule_source: Nonempty
    source_grade: Literal['primary', 'secondary', 'unverified']
    measured_value: float | None = None
    unit: str | None = None
    limit: Nonempty
    margin: float | None = None
    arithmetic: Nonempty
    applicability_reason: Nonempty
    assumptions: tuple[str, ...] = ()
    evidence: Annotated[tuple[Evidence, ...], Field(min_length=1)]
    confidence: Annotated[float, Field(ge=0, le=1)]
    warnings: tuple[str, ...] = ()
