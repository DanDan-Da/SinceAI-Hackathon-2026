"""Turn the reviewed Dana V extraction into a ship file (ships/dana-v.yaml), keeping every evidence pointer.

Regenerate with:  python -m src.extract.dana_ship
"""
import json
from pathlib import Path

import yaml

from src.extract.dana_accommodation import DanaAccommodation
from src.extract.dana_v import DanaDrawing

ROOT = Path(__file__).parents[2]
HEADER = ('# Dana V ship file, generated from data/extracted/dana-v.json by src/extract/dana_ship.py.\n'
          '# Do not edit by hand; edit the extractor and regenerate. Values marked assumed are benchmark\n'
          '# assumptions A1-A4 from docs/R1.md, not established facts.\n')


def dana_ship_dict(drawing: DanaDrawing, acc: DanaAccommodation) -> dict:
    def ev(e):
        return e.model_dump(mode='json', exclude_none=True)
    mark = max(drawing.bulkheads, key=lambda b: b.frame)
    singles = sum(1 for b in acc.berth_labels if b.capacity == 1)
    doubles = sum(1 for b in acc.berth_labels if b.capacity == 2)
    return {
        'ship': 'DANA-V',
        'status': 'Public DTU Dana V general arrangement (page 1); facts read from the drawing',
        'mode': 'ASSESSMENT',
        'settings': {
            'frame_zero': {'value': 'AP', 'assumed': True,
                           'source': 'A1: frame 0 taken as the aft perpendicular (aft-peak WT marker at frame 4; markers ascend forward)',
                           'settled_by': 'frame-line drawing or lines plan confirming frame 0 at the AP',
                           'evidence': ev(drawing.calibration.evidence)},
            'frame_spacing': {'value': drawing.frame_spacing_m.value, 'unit': 'm',
                              'source': 'title block: FRAME SPACING', 'evidence': ev(drawing.frame_spacing_m.evidence)},
            'ap_to_fp': {'value': drawing.lpp_m.value, 'unit': 'm', 'assumed': True,
                         'source': 'A1: FP taken LPP forward of frame 0',
                         'settled_by': 'drawing locating the AP and the FP (lines plan)', 'evidence': ev(drawing.lpp_m.evidence)},
        },
        'facts': {
            'statutory_length': {'value': drawing.lpp_m.value, 'unit': 'm', 'assumed': True,
                                 'source': 'A2: statutory length L (SOLAS II-1/2.5, Load Lines length) approximated by drawing LPP',
                                 'settled_by': 'approved freeboard calculation / load line certificate stating the Load Lines length',
                                 'evidence': ev(drawing.lpp_m.evidence)},
            'collision_bulkhead_frame': {'value': mark.frame, 'unit': 'frame', 'assumed': True,
                                         'source': 'A3: forwardmost profile WT marker treated as the collision bulkhead',
                                         'settled_by': 'structural drawing or class-approved subdivision plan identifying the collision bulkhead',
                                         'evidence': ev(mark.evidence)},
            'bulb_projection': {'value': 'unknown', 'unit': 'm', 'range': [0, 4],
                                'source': 'Not stated on the GA. The 0-4 m range is a sensitivity assumption, not a measurement; confirm from the lines plan',
                                'note': 'sensitivity range, not measured',
                                'settled_by': 'lines plan or bow profile giving the bulb projection forward of the FP'},
            'drawn_berths': {'value': acc.drawn_berths, 'unit': 'persons',
                             'source': f'{singles} labels "1 PERS." + {doubles} labels "2 PERS." ({len(acc.berth_labels)} cabins); evidence points at the first label',
                             'evidence': ev(acc.berth_labels[0].evidence)},
            'title_block_persons': {'value': acc.title_block_persons.value, 'unit': 'persons',
                                    'source': 'title block: ACCOMMODATION FOR N PERSONS',
                                    'evidence': ev(acc.title_block_persons.evidence)},
            'sp_suffix': {'value': acc.sp_persons.value, 'unit': 'persons',
                          'source': 'class notation SPN = total persons aboard (BV NR467 Pt A, July 2026, Ch 1 Sec 2 4.16.4, reported by the project owner)',
                          'evidence': ev(acc.sp_persons.evidence)},
            'breakdown_total': {'value': acc.breakdown_total, 'unit': 'persons',
                                'source': 'title-block cabin breakdown: ' + '; '.join(
                                    f'{g.deck.lower()} {g.count} {g.kind}' for g in acc.cabin_breakdown),
                                'evidence': ev(acc.cabin_breakdown[0].evidence)},
        },
    }


def dana_ship_text(drawing: DanaDrawing, acc: DanaAccommodation) -> str:
    return HEADER + yaml.safe_dump(dana_ship_dict(drawing, acc), sort_keys=False, allow_unicode=True, width=120)


if __name__ == '__main__':
    drawing = DanaDrawing.model_validate(json.loads((ROOT / 'data/extracted/dana-v.json').read_text(encoding='utf-8')))
    acc = DanaAccommodation.model_validate(json.loads((ROOT / 'data/extracted/dana-v-accommodation.json').read_text(encoding='utf-8')))
    (ROOT / 'ships/dana-v.yaml').write_text(dana_ship_text(drawing, acc), encoding='utf-8')
    print('wrote ships/dana-v.yaml')
