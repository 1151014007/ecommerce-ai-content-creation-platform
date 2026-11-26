import { request } from '../../lib/http'
export const works = {
  list: () => request('/works'),
  get: id => request(`/works/${id}`),
  revision: id => request(`/works/revisions/${id}`),
  revisions: id => request(`/works/${id}/revisions`),
  create: data => request('/works', { method: 'POST', body: data }),
  save: (id, data, expected_revision) => request(`/works/${id}`, { method: 'PUT', body: { data, expected_revision } }),
  restore: (id, revision_id, expected_revision) => request(`/works/${id}/restore`, { method: 'POST', body: { revision_id, expected_revision } }),
}
