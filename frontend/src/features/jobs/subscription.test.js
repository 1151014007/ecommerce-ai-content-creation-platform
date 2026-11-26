import { it, expect, vi } from 'vitest'
import { subscribeJob } from './subscription'
it('fetches authoritative snapshots after EOF without issuing a new generation', async () => {
  const request = vi.fn().mockResolvedValueOnce([]).mockResolvedValueOnce({ id: 'j', status: 'running', seq: 2 })
    .mockResolvedValueOnce([{ job_id: 'j', seq: 3, type: 'succeeded', data: {} }])
    .mockResolvedValueOnce({ id: 'j', status: 'succeeded', seq: 3 })
  const snapshots = [], events = []
  await subscribeJob('j', { request, delay: async () => {}, onSnapshot: s => snapshots.push(s), onEvent: e => events.push(e) })
  expect(snapshots.at(-1).status).toBe('succeeded')
  expect(events).toHaveLength(1)
  expect(request.mock.calls.every(([path, options]) => !options?.method || options.method === 'GET')).toBe(true)
})
