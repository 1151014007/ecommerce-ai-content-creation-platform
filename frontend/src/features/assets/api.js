import { request } from '../../lib/http'
export const assets = {
  list: () => request('/assets'),
  upload: async (file, source = 'user_upload') => { const body = new FormData(); body.append('file', file); body.append('source', source); const a = await request('/assets', { method: 'POST', body }); window.dispatchEvent(new Event('assets:changed')); return a },
  url: id => `/api/v1/assets/${id}/content`,
}
