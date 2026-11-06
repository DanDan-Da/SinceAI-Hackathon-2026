"""Golden values are independently read from the drawing, not extractor output."""
import hashlib
import importlib
import json
from pathlib import Path

import pytest

SAMPLE = Path(__file__).parents[1] / 'data/samples/dana-v.pdf'
GOLDEN = json.loads((Path(__file__).parent / 'golden/dana-v.json').read_text(encoding='utf-8'))


def extractor():
    assert importlib.util.find_spec('src.extract.dana_v') is not None, 'Dana V extraction is missing'
    return importlib.import_module('src.extract.dana_v')


def read_drawing():
    return extractor().extract_dana_v(SAMPLE)


def test_real_dana_v_matches_independent_golden():
    drawing = read_drawing()
    assert drawing.sha256 == GOLDEN['sha256']
    assert [b.frame for b in drawing.bulkheads] == GOLDEN['watertight_frames']
    assert drawing.lpp_m.value == GOLDEN['lpp_m']
    assert drawing.frame_spacing_m.value == GOLDEN['frame_spacing_m']
    assert 1 / drawing.calibration.frames_per_point == pytest.approx(11.339, abs=.002)
    assert drawing.calibration.max_residual_frames < .01
    assert drawing.layer_count == 93


def test_extraction_records_exact_quotes_and_real_locations():
    drawing = read_drawing()
    assert drawing.lpp_m.evidence.quote == '67,40'
    assert drawing.frame_spacing_m.evidence.quote == '0,60'
    assert drawing.bulkheads[-1].evidence.quote == 'WT'
    assert drawing.bulkheads[-1].evidence.bbox[0] == pytest.approx(1710.63, abs=.02)
    assert drawing.bulkheads[-1].evidence.page == 1
    assert drawing.bulkheads[-1].evidence.sha256 == GOLDEN['sha256']
    assert drawing.calibration.frame_at(1715.76) == pytest.approx(102, abs=.02)


def test_extraction_round_trip_preserves_missing_facts():
    drawing = read_drawing()
    cls = type(drawing)
    data = drawing.model_dump(mode='json')
    data['lpp_m'] = None
    restored = cls.model_validate_json(json.dumps(data))
    assert restored.lpp_m is None


def test_reader_leaves_sample_byte_identical():
    drawing = read_drawing()
    assert hashlib.sha256(SAMPLE.read_bytes()).hexdigest() == GOLDEN['sha256']


def test_unknown_drawing_is_rejected_instead_of_using_dana_defaults(tmp_path):
    m = extractor()
    import pymupdf
    p = tmp_path / 'unrelated.pdf'
    with pymupdf.open() as d:
        d.new_page().insert_text((50, 50), 'no frame scale or WT labels')
        d.save(p)
    with pytest.raises(m.ExtractionError, match='profile|PROFILE|frame'):
        m.extract_dana_v(p)


def test_nonlinear_frame_row_is_not_accepted_as_a_scale():
    m = extractor()
    # Wrong middle label would move the bulkhead and must not be silently rounded.
    with pytest.raises(m.ExtractionError, match='residual'):
        m.fit_frame_row([(0., 0.), (10., 5.), (20., 30.)])
