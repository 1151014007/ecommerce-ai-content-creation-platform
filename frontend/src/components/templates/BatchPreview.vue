<script setup>
import { ref, onUnmounted } from 'vue'
import { request } from '../../lib/http'
const props = defineProps({ work: Object })
const emit = defineEmits(['close', 'result', 'submitted'])
const quote = ref(null), batch = ref(null), error = ref(''), busy = ref(false)
let timer, command, key
const labels = { queued: '排队中', running: '处理中', succeeded: '已完成', failed: '失败', cancelled: '已取消', needs_check: '待核对', waiting_provider: '等待模型' }
async function preview() {
  busy.value = true; error.value = ''
  try {
    const d = props.work.data.document, kind = props.work.data.kind
    if (!props.work.data.card_revision_id) throw new Error('请先选择商品资料卡并保存')
    if (!['image', 'layout'].includes(kind)) throw new Error('配色变体适用于商品图片和设计物料')
    command = { work_id: props.work.work_id, base_revision_id: props.work.id, card_revision_id: props.work.data.card_revision_id,
      variants: [['暖白', '#f3eee7'], ['冷灰', '#e9eaf0'], ['浅沙', '#eee5d8']].map(([name, color]) => {
        const doc = JSON.parse(JSON.stringify(d))
        if (kind === 'image') doc.canvas.color = color
        else (doc.modules || []).forEach(m => { m.color = color })
        return { name, operation: kind === 'image' ? 'image.compose' : 'layout.render', params: { layout: doc } }
      }) }
    quote.value = await request('/batches/preview', { method: 'POST', body: command }); key = crypto.randomUUID()
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
async function poll() { try { batch.value = await request(`/batches/${batch.value.id}`); if (batch.value.status === 'running') timer = setTimeout(poll, 1500) } catch (e) { error.value = e.message } }
async function start() { busy.value = true; try { batch.value = await request('/batches', { method: 'POST', body: { command, quote_id: quote.value.id }, headers: { 'Idempotency-Key': key } }); emit('submitted'); poll() } catch (e) { error.value = e.message } finally { busy.value = false } }
async function retry() { try { batch.value = await request(`/batches/${batch.value.id}/retry`, { method: 'POST', body: { item_ids: batch.value.items.filter(i => ['failed', 'cancelled'].includes(i.status)).map(i => i.id) } }); emit('submitted'); poll() } catch (e) { error.value = e.message } }
onUnmounted(() => clearTimeout(timer))
preview()
</script>
<template><div class="modal-backdrop" @click.self="emit('close')"><section class="modal" role="dialog" aria-modal="true" aria-label="配色变体"><span class="eyebrow">CREATIVE VARIATIONS</span><h2>同一商品，三种配色。</h2><p class="text-secondary">独立生成暖白、冷灰与浅沙版本。每项都可以继续编辑。</p><p v-if="error" class="form-error">{{ error }}</p><template v-if="quote && !batch"><dl class="quote-details"><dt>变体数量</dt><dd>3 项</dd><dt>模型请求</dt><dd>{{ quote.requests }} 次</dd><dt>预留额度</dt><dd>{{ quote.estimated_credits }} Credits</dd></dl><p class="small muted">{{ quote.basis }}</p></template><div v-if="batch" class="batch-items"><div v-for="i in batch.items" :key="i.id"><span>{{ i.name }}</span><span>{{ labels[i.status] || i.status }}</span><button v-if="i.result?.proposed_revision_id" class="text-button" @click="emit('result', i)">查看版本</button><small v-if="i.error" class="form-error">{{ i.error }}</small></div></div><div class="button-row"><button class="button" @click="emit('close')">关闭</button><button v-if="quote && !batch" class="button primary" :disabled="busy" @click="start">生成三个版本</button><button v-if="batch?.items.some(i => ['failed', 'cancelled'].includes(i.status))" class="button" @click="retry">只补做失败项</button></div></section></div></template>
