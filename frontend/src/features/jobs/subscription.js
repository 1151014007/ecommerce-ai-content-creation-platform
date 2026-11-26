import { request as apiRequest } from '../../lib/http'
const terminal = new Set(['succeeded', 'partial_failed', 'failed', 'cancelled', 'needs_check'])
const pause = (ms, signal) => new Promise(resolve => {
  const finish = () => { clearTimeout(timer); signal?.removeEventListener('abort', finish); resolve() }
  const timer = setTimeout(finish, ms); signal?.addEventListener('abort', finish, { once: true })
})
// Incremental persisted events plus authoritative snapshots also recover a prematurely closed SSE connection.
export async function subscribeJob(jobId, { afterSeq = 0, onEvent = () => {}, onSnapshot = () => {}, signal,
  request = apiRequest, delay = pause, onError = () => {} } = {}) {
  let seq = afterSeq, backoff = 1000
  while (!signal?.aborted) {
    try {
      const events = await request(`/jobs/${jobId}/events?after_seq=${seq}`, { signal })
      if (signal?.aborted) return
      for (const e of events) { if (e.job_id === jobId && e.seq > seq) { seq = e.seq; onEvent(e) } }
      const snapshot = await request(`/jobs/${jobId}`, { signal })
      if (signal?.aborted) return
      onSnapshot(snapshot)
      if (terminal.has(snapshot.status)) return snapshot
      backoff = 1000
    } catch (e) { if (signal?.aborted || e.status === 401 || e.status === 404) return; onError(e); backoff = Math.min(backoff * 2, 10000) }
    await delay(backoff, signal)
  }
}
