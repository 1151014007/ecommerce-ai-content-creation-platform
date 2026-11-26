import { request } from '../../lib/http'
export const cards = {
  list: () => request('/cards'),
  create: data => request('/cards', { method: 'POST', body: data }),
  update: (id, data, expected_revision) => request(`/cards/${id}`, { method: 'PUT', body: { data, expected_revision } }),
}
