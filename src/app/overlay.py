"""Interactive drawing overlay: a self-contained HTML page that draws a rule's legal window onto a rendered drawing.

The page evaluates the rule's own YAML expressions (see static/overlay.js); it contains no ship values or clause logic.
"""
import base64
import json
from pathlib import Path

import pymupdf

from src.engine.engine import _assumed_text, check, describe, scan
from src.engine.loader import Rule
from src.engine.model import Mode
from src.engine.ship import Ship

STATIC = Path(__file__).parent / 'static'
MAX_WIDTH_PX = 2600


def render_png(pdf: Path, page: int, clip: tuple[float, float, float, float] | None) -> bytes:
    with pymupdf.open(pdf) as doc:
        p = doc[page - 1]
        rect = pymupdf.Rect(clip) if clip else p.rect
        scale = min(3.0, MAX_WIDTH_PX / rect.width)
        return p.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=rect).tobytes('png')


def build_payload(rule: Rule, ship: Ship, frames: list[int], overrides: dict | None = None,
                  mode: Mode | None = None) -> dict:
    facts = describe(rule, ship, overrides)
    rows = scan(rule, ship, frames, overrides, mode) if rule.scan_input else []
    base = check(rule, ship, overrides, mode).finding          # the ship file's own assumptions, not the scanned frame
    return {
        'ship': ship.name, 'status': ship.status, 'mode': mode or ship.mode, 'frames': list(frames),
        'rule': {'id': rule.id, 'title': rule.title, 'clause': rule.clause, 'edition': rule.edition,
                 'applicability': rule.applicability, 'notes': list(rule.notes), 'source_ids': list(rule.source_ids),
                 'inputs': [i.model_dump() for i in rule.inputs], 'derived': dict(rule.derived), 'check': rule.check,
                 'margin': rule.margin, 'overlay': rule.overlay.model_dump() if rule.overlay else None,
                 'scan_input': rule.scan_input},
        'facts': facts,
        'assumed': [_assumed_text(i) for i in base.inputs if i.status in ('ASSUMED', 'RANGE')],
        'settle_with': list(base.settle_with),
        'missing': [n for n, f in facts.items() if f['kind'] == 'missing' and n != rule.scan_input],
        'scan': [{'frame': r.frame, 'outcome': r.outcome, 'pass_when': r.pass_when, 'margin': r.finding.margin,
                  'missing_inputs': list(r.finding.missing_inputs)} for r in rows],
    }


def render_html(payload: dict, png: bytes) -> str:
    template = (STATIC / 'overlay.html').read_text(encoding='utf-8')
    data = json.dumps(payload).replace('</', '<\\/')
    return (template.replace('/*__JS__*/', (STATIC / 'overlay.js').read_text(encoding='utf-8'))
            .replace('__PAYLOAD__', data)
            .replace('__IMAGE__', 'data:image/png;base64,' + base64.b64encode(png).decode('ascii')))
