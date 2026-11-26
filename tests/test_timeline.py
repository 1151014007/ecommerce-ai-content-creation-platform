import pytest
from pydantic import ValidationError


def test_timeline_total_is_bounded_and_silent_output_is_explicit():
    from app.features.video.timeline import TimelineDocument
    from uuid import uuid4
    base = {'shots': [{'id': 'a', 'asset_id': str(uuid4()), 'duration_ms': 40000},
                      {'id': 'b', 'asset_id': str(uuid4()), 'duration_ms': 40000}], 'mute': True}
    with pytest.raises(ValidationError):
        TimelineDocument.model_validate(base)
    base['shots'][1]['duration_ms'] = 10000
    doc = TimelineDocument.model_validate(base)
    assert doc.duration_ms == 50000
    assert doc.shot_starts() == [0, 40000]


def test_shorter_timeline_flags_clipped_subtitles_instead_of_fake_word_times():
    from app.features.video.timeline import reconcile_cues
    cues, changed = reconcile_cues([{'id': 'a', 'start_ms': 1000, 'end_ms': 4500,
        'text': '真实转写', 'timing_source': 'word'}], 3000)
    assert changed and cues[0]['end_ms'] == 3000
    assert cues[0]['timing_source'] == 'manual'
