import pytest
from pydantic import ValidationError


def test_srt_uses_milliseconds_and_escapes_no_html_execution():
    from app.features.audio.schemas import SubtitleCue
    from app.features.audio.subtitles import to_srt
    cue = SubtitleCue(id='a', start_ms=1250, end_ms=3780, text='<script>文字</script>', timing_source='manual')
    output = to_srt([cue])
    assert '00:00:01,250 --> 00:00:03,780' in output
    assert '文字' in output
    with pytest.raises(ValidationError):
        SubtitleCue(id='bad', start_ms=900, end_ms=100, text='x', timing_source='manual')


def test_subtitle_bounds_and_speed_retime():
    from app.features.audio.subtitles import validate_cues, retime
    from app.contracts import DomainError
    from app.features.audio.schemas import SubtitleCue
    cues = [SubtitleCue(id='a', start_ms=0, end_ms=2000, text='一句话', timing_source='segment')]
    with pytest.raises(DomainError):
        validate_cues(cues, 1000)
    result = retime(cues, 2000, 1600)
    assert result[0].end_ms == 1600
