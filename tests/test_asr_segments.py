from io import BytesIO
import wave


def wav(silent=False):
    import numpy as np
    out = BytesIO()
    data = np.zeros(16000 * 3, dtype=np.int16)
    if not silent:
        signal = (np.sin(np.arange(8000) * 2 * np.pi * 440 / 16000) * 12000).astype(np.int16)
        data[8000:16000] = signal
        data[32000:40000] = signal
    with wave.open(out, 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes(data.tobytes())
    return out.getvalue()


def test_real_pcm_silence_detection_and_absolute_segments(tmp_path):
    from app.features.audio.segmentation import speech_segments
    p = tmp_path / 'speech.wav'
    p.write_bytes(wav())
    segments = speech_segments(p)
    assert len(segments) == 2
    assert 350 <= segments[0].start_ms <= 550
    assert 1850 <= segments[1].start_ms <= 2050
    p.write_bytes(wav(silent=True))
    assert speech_segments(p) == []


def test_text_only_asr_uses_true_segment_offsets_and_deduplicates_overlap():
    from app.features.audio.subtitles import asr_cues, deduplicate
    a = asr_cues({'output': {'text': '带上好心情'}}, 2000, 3400)
    assert a[0].start_ms == 2000 and a[0].end_ms == 3400 and a[0].timing_source == 'segment'
    assert not asr_cues({'output': {'text': ''}}, 0, 1000)
    duplicate = a[0].model_copy(update={'id': 'other', 'start_ms': 2300})
    assert len(deduplicate([*a, duplicate])) == 1


def test_only_real_word_timestamps_are_marked_word_level():
    from app.features.audio.subtitles import asr_cues
    r = {'output': {'sentence': {'text': '你好', 'words': [
        {'text': '你', 'begin_time': 100, 'end_time': 220}, {'text': '好', 'begin_time': 230, 'end_time': 450}]}}}
    cues = asr_cues(r, 1000, 2000)
    assert cues[0].start_ms == 1100 and cues[0].end_ms == 1450
    assert cues[0].timing_source == 'word'
