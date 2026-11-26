export const durationMs = doc => (doc.shots || []).reduce((n, s) => n + Number(s.duration_ms || 0), 0)
export function updateTimeline(document, change) {
  const next = JSON.parse(JSON.stringify(document)); change(next)
  next.video_asset_id = null; next.preview_asset_id = null; next.subtitle_asset_id = null; next.render_info = null
  const total = durationMs(next)
  next.subtitles = (next.subtitles || []).filter(c => c.start_ms < total).map(c => c.end_ms > total ? { ...c, end_ms: total, timing_source: 'manual' } : c)
  return next
}
