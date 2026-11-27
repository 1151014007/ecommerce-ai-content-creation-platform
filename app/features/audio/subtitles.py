from uuid import uuid4

from app.contracts import DomainError
from app.features.audio.schemas import SubtitleCue


def validate_cues(cues, duration_ms):
    previous = 0
    for cue in cues:
        if cue.end_ms > duration_ms or cue.start_ms < previous:
            raise DomainError(422, 'subtitle_timing', '字幕超出音频时长或时间相互重叠')
        previous = cue.end_ms
    if len({c.id for c in cues}) != len(cues):
        raise DomainError(422, 'subtitle_id', '字幕 ID 不能重复')
    return cues


def timestamp(ms):
    hours, rem = divmod(ms, 3600000)
    minutes, rem = divmod(rem, 60000)
    seconds, millis = divmod(rem, 1000)
    return f'{hours:02}:{minutes:02}:{seconds:02},{millis:03}'


def to_srt(cues):
    return '\n\n'.join(f'{i + 1}\n{timestamp(c.start_ms)} --> {timestamp(c.end_ms)}\n{c.text.replace(chr(13), "")}'
                        for i, c in enumerate(cues)) + '\n'


def retime(cues, old_duration, new_duration):
    ratio = new_duration / old_duration
    return [c.model_copy(update={'start_ms': round(c.start_ms * ratio), 'end_ms': round(c.end_ms * ratio),
                                'timing_source': 'retimed'}) for c in cues]


def asr_cues(response, start_ms, end_ms):
    output = response.get('output') or {}
    sentence = output.get('sentence') or {}
    if isinstance(sentence, list):
        valid = all(isinstance(s.get('begin_time'), (int, float)) and isinstance(s.get('end_time'), (int, float))
                    and 0 <= s['begin_time'] < s['end_time'] <= end_ms - start_ms for s in sentence)
        if valid:
            return [SubtitleCue(id=uuid4().hex, start_ms=start_ms + round(s['begin_time']), end_ms=start_ms + round(s['end_time']),
                text=s['text'], timing_source='segment') for s in sentence if s.get('text', '').strip()]
        if sentence and all(s.get('words') for s in sentence):
            return asr_cues({'output': {'sentence': {'words': [w for s in sentence for w in s['words']]}}}, start_ms, end_ms)
        text = ''.join(s.get('text', '') or ''.join(w.get('text', '') for w in s.get('words', [])) for s in sentence)
        return [SubtitleCue(id=uuid4().hex, start_ms=start_ms, end_ms=end_ms, text=text, timing_source='segment')] if text.strip() else []
    words = sentence.get('words') or []
    valid = [w for w in words if isinstance(w.get('begin_time'), (int, float)) and isinstance(w.get('end_time'), (int, float))
             and 0 <= w['begin_time'] < w['end_time'] <= end_ms - start_ms and w.get('text')]
    if words and len(valid) == len(words):
        groups, group = [], []
        for w in valid:
            group.append(w)
            if len(''.join(x['text'] for x in group)) >= 22 or w['text'].endswith(('。', '！', '？', '.', '?', '!')):
                groups.append(group)
                group = []
        if group:
            groups.append(group)
        return [SubtitleCue(id=uuid4().hex, start_ms=start_ms + round(g[0]['begin_time']),
            end_ms=start_ms + round(g[-1]['end_time']), text=''.join(w['text'] for w in g), timing_source='word') for g in groups]
    text = (output.get('text') or sentence.get('text') or '').strip()
    return [SubtitleCue(id=uuid4().hex, start_ms=start_ms, end_ms=end_ms, text=text, timing_source='segment')] if text else []


def deduplicate(cues):
    result = []
    for cue in sorted(cues, key=lambda c: c.start_ms):
        if result and cue.text.strip() == result[-1].text.strip() and cue.start_ms < result[-1].end_ms:
            continue
        if result and cue.start_ms < result[-1].end_ms:
            cue = cue.model_copy(update={'start_ms': result[-1].end_ms})
        if cue.end_ms > cue.start_ms:
            result.append(cue)
    return result
