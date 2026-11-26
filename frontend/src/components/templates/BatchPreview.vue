<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { request, downloadFile } from '../../lib/http'
const props = defineProps({ work: Object })
const emit = defineEmits(['close', 'result', 'submitted'])
const history = ref([]), reviewed = ref(false)
const quote = ref(null), batch = ref(null), error = ref(''), busy = ref(false)
let timer, command, key
const labels = { queued: '排队中', running: '处理中', succeeded: '已完成', failed: '失败', cancelled: '已取消', needs_check: '待核对', waiting_provider: '等待模型' }
async function preview() {
  batch.value = null; quote.value = null; reviewed.value = false
  busy.value = true; error.value = ''
  try {
    const d = props.work.data.document, kind = props.work.data.kind
    if (!props.work.data.card_revision_id) throw new Error('请先选择商品资料卡并保存')
    if (!['image', 'layout'].includes(kind)) throw new Error('配色变体适用于商品图片和设计物料')
    command = { work_id: props.work.work_id, base_revision_id: props.work.id, card_revision_id: props.work.data.card_revision_id,
      variants: [['暖白', '#f3eee7'], ['冷灰', '#e9eaf0'], ['浅沙', '#eee5d8']].map(([name, color], index) => {
        const doc = JSON.parse(JSON.stringify(d))
        if (kind === 'image') { doc.canvas.color = color; (doc.text_layers || []).forEach(t => { t.color = ['#343746', '#53567a', '#795c4c'][index] }) }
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
async function choose(id) { clearTimeout(timer); reviewed.value = false; if (!id) return preview(); batch.value = history.value.find(b => b.id === id); poll() }
async function exportBatch() {
  busy.value = true; error.value = ''
  try {
    const hashes = {}
    for (const i of batch.value.items.filter(i => i.status === 'succeeded')) {
      const r = await request(`/works/revisions/${i.result.proposed_revision_id}`); hashes[i.id] = r.content_hash
    }
    await downloadFile(`/batches/${batch.value.id}/export`, 'batch-content.zip', { method: 'POST', body: { content_hashes: hashes } })
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
onMounted(async () => { try { history.value = await request(`/batches?work_id=${props.work.work_id}`); if (history.value.length) { batch.value = history.value[0]; poll() } else preview() } catch (e) { error.value = e.message } })
</script>
<template><div class="modal-backdrop" @click.self="emit('close')"><section class="modal" role="dialog" aria-modal="true" aria-label="配色变体"><span class="eyebrow">CREATIVE VARIATIONS</span><h2>同一商品，三种配色。</h2><p class="text-secondary">独立生成暖白、冷灰与浅沙版本。每项都可以继续编辑。</p><select v-if="history.length" class="input" :value="batch?.id || ''" @change="choose($event.target.value)"><option value="">创建新的配色变体</option><option v-for="(b, i) in history" :key="b.id" :value="b.id">批次 {{ history.length - i }} · {{ b.items.length }} 项</option></select><p v-if="error" class="form-error">{{ error }}</p><template v-if="quote && !batch"><dl class="quote-details"><dt>变体数量</dt><dd>3 项</dd><dt>模型请求</dt><dd>{{ quote.requests }} 次</dd><dt>预留额度</dt><dd>{{ quote.estimated_credits }} Credits</dd></dl><p class="small muted">{{ quote.basis }}</p></template><div v-if="batch" class="batch-items"><div v-for="i in batch.items" :key="i.id"><span>{{ i.name }}</span><span>{{ labels[i.status] || i.status }}</span><button v-if="i.result?.proposed_revision_id" class="text-button" @click="emit('result', i)">查看版本</button><small v-if="i.error" class="form-error">{{ i.error }}</small></div></div><label v-if="batch?.items.some(i => i.status === 'succeeded')" class="review-checkbox"><input type="checkbox" v-model="reviewed"/>我已核实要交付的已完成项目。</label><div class="button-row"><button v-if="batch?.items.some(i => i.status === 'succeeded')" class="button primary" :disabled="!reviewed || busy" @click="exportBatch">导出已完成项目</button><button class="button" @click="emit('close')">关闭</button><button v-if="quote && !batch" class="button primary" :disabled="busy" @click="start">生成三个版本</button><button v-if="batch?.items.some(i => ['failed', 'cancelled'].includes(i.status))" class="button" @click="retry">只补做失败项</button></div></section></div></template>
