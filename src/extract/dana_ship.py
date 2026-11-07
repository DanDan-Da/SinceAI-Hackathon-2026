"""Turn the reviewed Dana V extraction into a ship file (ships/dana-v.yaml), keeping every evidence pointer.

Regenerate with:  python -m src.extract.dana_ship
"""
import json
from pathlib import Path

import yaml

from src.extract.dana_v import DanaDrawing

ROOT = Path(__file__).parents[2]
HEADER = ('# Dana V ship file, generated from data/extracted/dana-v.json by src/extract/dana_ship.py.\n'
          '# Do not edit by hand; edit the extractor and regenerate. Values marked assumed are benchmark\n'
          '# assumptions A1-A4 from docs/R1.md, not established facts.\n')


def dana_ship_dict(drawing: DanaDrawing) -> dict:
    def ev(e):
        return e.model_dump(mode='json', exclude_none=True)
    mark = max(drawing.bulkheads, key=lambda b: b.frame)
    return {
        'ship': 'DANA-V',
        'status': 'Public DTU Dana V general arrangement (page 1); facts read from the drawing',
        'mode': 'ASSESSMENT',
        'settings': {
            'frame_zero': {'value': 'AP', 'assumed': True,
                           'source': 'A1: frame 0 taken as the aft perpendicular (aft-peak WT marker at frame 4; markers ascend forward)',
                           'evidence': ev(drawing.calibration.evidence)},
            'frame_spacing': {'value': drawing.frame_spacing_m.value, 'unit': 'm',
                              'source': 'title block: FRAME SPACING', 'evidence': ev(drawing.frame_spacing_m.evidence)},
            'ap_to_fp': {'value': drawing.lpp_m.value, 'unit': 'm', 'assumed': True,
                         'source': 'A1: FP taken LPP forward of frame 0', 'evidence': ev(drawing.lpp_m.evidence)},
        },
        'facts': {
            'statutory_length': {'value': drawing.lpp_m.value, 'unit': 'm', 'assumed': True,
                                 'source': 'A2: statutory length L (SOLAS II-1/2.5, Load Line length) approximated by drawing LPP',
                                 'evidence': ev(drawing.lpp_m.evidence)},
            'collision_bulkhead_frame': {'value': mark.frame, 'unit': 'frame', 'assumed': True,
                                         'source': 'A3: forwardmost profile WT marker treated as the collision bulkhead',
                                         'evidence': ev(mark.evidence)},
            'bulb_projection': {'value': 'unknown', 'unit': 'm', 'range': [0, 4],
                                'source': 'Not stated on the GA. The 0-4 m range is a sensitivity assumption, not a measurement; confirm from the lines plan',
                                'note': 'sensitivity range, not measured'},
        },
    }


def dana_ship_text(drawing: DanaDrawing) -> str:
    return HEADER + yaml.safe_dump(dana_ship_dict(drawing), sort_keys=False, allow_unicode=True, width=120)


if __name__ == '__main__':
    drawing = DanaDrawing.model_validate(json.loads((ROOT / 'data/extracted/dana-v.json').read_text(encoding='utf-8')))
    (ROOT / 'ships/dana-v.yaml').write_text(dana_ship_text(drawing), encoding='utf-8')
    print('wrote ships/dana-v.yaml')
