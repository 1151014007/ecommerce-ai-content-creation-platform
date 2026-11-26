import { request } from '../../lib/http'
export const jobs = {
  list: workId => request(`/jobs${workId ? `?work_id=${workId}` : ''}`),
  preview: command => request(`/capabilities/${command.operation}/preview`, { method: 'POST', body: command }),
  run: (command, quote, key) => request(`/capabilities/${command.operation}/run`, { method: 'POST', body: { command, quote_id: quote.id }, headers: { 'Idempotency-Key': key } }),
  cancel: id => request(`/jobs/${id}/cancel`, { method: 'POST' }),
}
export const statusName = { queued: '排队中', running: '处理中', waiting_provider: '镜头生成中', succeeded: '已完成', partial_failed: '部分完成', failed: '未完成', cancel_requested: '正在停止', cancelled: '已取消', needs_check: '需要核对' }
