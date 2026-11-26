import { it, expect } from 'vitest'
import { updateTimeline, durationMs } from './timeline'
it('shortening a shot recalculates duration and marks clipped cues as manual', () => {
  const doc = { shots: [{ id: 'a', duration_ms: 5000 }, { id: 'b', duration_ms: 5000 }],
    subtitles: [{ id: 'cue', start_ms: 5000, end_ms: 10000, text: '字幕', timing_source: 'word' }], video_asset_id: 'old' }
  const result = updateTimeline(doc, d => { d.shots[1].duration_ms = 1000 })
  expect(durationMs(result)).toBe(6000)
  expect(result.subtitles[0].end_ms).toBe(6000)
  expect(result.subtitles[0].timing_source).toBe('manual')
  expect(result.video_asset_id).toBe(null)
  expect(doc.shots[1].duration_ms).toBe(5000)
})
