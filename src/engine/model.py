"""Shared finding contract for the drawing and document rule streams."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Verdict = Literal['PASS', 'FAIL', 'WARN', 'NOT_APPLICABLE', 'NOT_EVALUABLE']
Mode = Literal['ASSESSMENT', 'BENCHMARK']
InputStatus = Literal['CONFIRMED', 'ASSUMED', 'MISSING', 'RANGE']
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
        if self.method == 'user_input':
            # Hand-entered facts may cite a note ("Meyer, Sat 10:30") instead of a drawing location.
            if self.bbox is None and self.frame is None and not self.quote:
                raise ValueError('user_input evidence needs a note, bbox or frame')
        elif self.bbox is None and self.frame is None:
            raise ValueError('Evidence needs a drawing bbox or frame')
        if self.bbox is not None:
            x0, y0, x1, y1 = self.bbox
            if x1 <= x0 or y1 <= y0:
                raise ValueError('Evidence bbox must have positive area')
        if self.method in ('text', 'table', 'ocr', 'llm_quote') and not self.quote:
            raise ValueError('Text evidence requires a verbatim quote')
        return self


class Input(StrictModel):
    """One rule input with its provenance. CONFIRMED = read from a cited source;
    ASSUMED = a stated value not established by a source; MISSING = no value."""
    name: Nonempty
    value: float | str | None
    unit: str | None = None
    status: InputStatus
    required: bool = True
    source: Evidence | None = None
    note: str | None = None
    range: tuple[float, float] | None = None
    candidates: tuple[str, ...] | None = None

    @model_validator(mode='after')
    def status_matches_value(self):
        if self.status == 'RANGE':
            # Unknown but bounded: a verdict is only valid if it holds across the whole range/candidate set.
            if self.source is None or (self.range is None and not self.candidates):
                raise ValueError(f'RANGE input {self.name!r} needs a source and a range or candidates')
            return self
        if self.status == 'CONFIRMED' and (self.source is None or self.value is None):
            raise ValueError(f'CONFIRMED input {self.name!r} needs a value and a source')
        if self.status == 'ASSUMED' and self.value is None:
            raise ValueError(f'ASSUMED input {self.name!r} needs the assumed value')
        if self.status == 'MISSING' and self.value is not None:
            raise ValueError(f'MISSING input {self.name!r} cannot carry a value')
        return self


class Conditional(StrictModel):
    """A result that depends on an unknown input: where it flips, in plain words."""
    variable: Nonempty
    unit: str | None = None
    pass_when: Nonempty
    thresholds: tuple[float, ...] = ()
    detail: tuple[str, ...] = ()


class Provisional(StrictModel):
    """The result is the same for every value of the ASSUMED inputs, but it is not settled until they are verified."""
    outcome: Literal['PASS', 'FAIL']
    assumed: tuple[str, ...]


class Finding(StrictModel):
    rule_id: Nonempty
    verdict: Verdict
    mode: Mode = 'ASSESSMENT'
    inputs: tuple[Input, ...] = ()
    missing_inputs: tuple[str, ...] = ()
    arithmetic_steps: tuple[str, ...] = ()
    drawing_location: Evidence | None = None
    conditional: Conditional | None = None
    provisional: Provisional | None = None
    settle_with: tuple[str, ...] = ()      # what would settle it: the documents that would verify the unsettled inputs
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

    @model_validator(mode='after')
    def gate_on_input_status(self):
        if self.conditional is not None and self.verdict != 'NOT_EVALUABLE':
            raise ValueError('conditional outcome requires verdict NOT_EVALUABLE')
        if self.provisional is not None and (self.verdict != 'NOT_EVALUABLE' or self.conditional is not None):
            raise ValueError('provisional outcome requires verdict NOT_EVALUABLE and no conditional')
        # ASSESSMENT: only CONFIRMED required inputs may support a verdict.
        # BENCHMARK: ASSUMED is allowed (labelled), MISSING never is.
        blocked = ('ASSUMED', 'MISSING') if self.mode == 'ASSESSMENT' else ('MISSING',)
        blocking = [i.name for i in self.inputs if i.required and i.status in blocked]
        if not blocking or self.verdict == 'NOT_APPLICABLE':
            return self
        if self.verdict != 'NOT_EVALUABLE':
            raise ValueError(f'{self.mode} finding with {"/".join(blocked)} required inputs '
                             f'{blocking} must be NOT_EVALUABLE, not {self.verdict}')
        unlisted = [n for n in blocking if n not in self.missing_inputs]
        if unlisted:
            raise ValueError(f'missing_inputs must list every blocking input; absent: {unlisted}')
        return self
