"""Ship files: facts about one ship. Every fact carries a source; "unknown" is a valid value."""
import hashlib
from decimal import Decimal
from pathlib import Path
from typing import Literal

import yaml
from pydantic import field_validator, model_validator

from src.engine.expr import parse
from src.engine.model import Evidence, Mode, Nonempty, StrictModel

LENGTH_TO_M = {'m': Decimal(1), 'ft': Decimal('0.3048'), 'in': Decimal('0.0254')}


class ShipError(ValueError):
    pass


class Fact(StrictModel):
    value: int | float | str | None = None
    unit: str | None = None
    range: tuple[float, float] | None = None
    candidates: tuple[int | float | str, ...] | None = None
    source: Nonempty
    evidence: Evidence | None = None
    assumed: bool = False
    note: str | None = None
    settled_by: str | None = None    # the document that would verify this fact (shown as "what would settle it")
    expr: str | None = None      # computed fact: an expression over other facts (metres), e.g. bulb tip minus FP offset

    @field_validator('value', mode='before')
    @classmethod
    def unknown_is_none(cls, v):
        return None if isinstance(v, str) and v.strip().lower() == 'unknown' else v

    @model_validator(mode='after')
    def consistent(self):
        if self.expr is not None:
            if self.value is not None or self.range or self.candidates:
                raise ValueError('A computed fact (expr) cannot also carry a value, range or candidates')
            parse(self.expr)
        if self.value is not None and (self.range or self.candidates):
            raise ValueError('A fact with a known value cannot also carry a range or candidates')
        if self.range and self.range[0] > self.range[1]:
            raise ValueError('range must be [low, high]')
        if self.candidates is not None and len(self.candidates) < 2:
            raise ValueError('candidates needs at least two alternatives')
        if self.unit and self.unit not in LENGTH_TO_M and self.unit not in ('frame', 'persons', 'count'):
            raise ValueError(f'unsupported unit {self.unit!r}')
        return self


class Settings(StrictModel):
    frame_zero: Fact
    frame_spacing: Fact
    ap_to_fp: Fact | None = None      # frame 0 = AP: distance AP to FP
    fp_offset: Fact | None = None     # frame 0 = forward datum: how far the FP lies forward of Frame 0 (0 = Frame 0 is the FP)


class Ship(StrictModel):
    name: Nonempty
    status: str = ''
    mode: Mode = 'ASSESSMENT'
    settings: Settings
    facts: dict[str, Fact] = {}
    document: str
    sha256: str

    def get(self, name: str) -> Fact | None:
        if name in ('frame_zero', 'frame_spacing', 'ap_to_fp', 'fp_offset'):
            return getattr(self.settings, name)
        return self.facts.get(name)

    def evidence_for(self, name: str, fact: Fact) -> Evidence:
        """The fact's own evidence (drawing/text pointer) or a noted ship-file citation."""
        return fact.evidence or Evidence(document=self.document, sha256=self.sha256, page=1,
                                         method='user_input', quote=f'{name}: {fact.source}', confidence=.8)


def load_ship(path: Path) -> Ship:
    path = Path(path)
    raw = path.read_bytes()
    data = yaml.safe_load(raw.decode('utf-8'))
    if not isinstance(data, dict) or 'ship' not in data or 'settings' not in data:
        raise ShipError(f'{path.name}: a ship file needs `ship:` and `settings:`')
    data = dict(data)
    data['name'] = data.pop('ship')
    return Ship.model_validate(data | {'document': path.name, 'sha256': hashlib.sha256(raw).hexdigest()})
