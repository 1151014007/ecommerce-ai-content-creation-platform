import { request } from '../../lib/http'
export const assets = {
  list: () => request('/assets'),
  upload: (file, source = 'user_upload') => { const body = new FormData(); body.append('file', file); body.append('source', source); return request('/assets', { method: 'POST', body }) },
  url: id => `/api/v1/assets/${id}/content`,
}
