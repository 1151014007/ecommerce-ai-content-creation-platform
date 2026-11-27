<script setup>
import { onMounted, onUnmounted, ref, watch } from 'vue'
import { jobs, statusName } from '../../features/jobs/api'
import { subscribeJob } from '../../features/jobs/subscription'
import { request } from '../../lib/http'
import Icon from '../Icon.vue'
const operationNames = { 'copy.generate': '商品文案与脚本', 'copy.rewrite': '局部改写', 'vision.extract': '识图提取资料', 'image.cutout': '商品抠图', 'image.compose': '商品图合成', 'image.generate': '场景背景生成', 'image.edit': '参考图片修改', 'layout.render': '设计物料排版', 'audio.tts': '语音配音', 'audio.asr': '转写字幕', 'audio.adjust': '本地语速调整', 'video.generate': '图生视频镜头', 'video.render': '视频成片', 'adapt.translate': '内容翻译', 'adapt.resize': '比例适配' }
const props = defineProps({ open: Boolean, workId: String, refreshKey: Number })
const emit = defineEmits(['close', 'completed', 'open-result'])
const items = ref([]), error = ref(''), selected = ref(null), details = ref(null), note = ref(''), outcome = ref('unknown'), noCharge = ref(false), credits = ref('')
let controller = new AbortController(), generation = 0
async function refresh() {
  const token = ++generation; controller.abort(); controller = new AbortController(); const signal = controller.signal
  try {
    const list = await jobs.list(props.workId); if (token !== generation) return; items.value = list
    for (const job of list.filter(j => ['queued', 'running', 'waiting_provider', 'cancel_requested'].includes(j.status))) {
      subscribeJob(job.id, { signal, onSnapshot: s => { if (token !== generation) return; const i = items.value.findIndex(j => j.id === s.id); if (i >= 0) items.value[i] = s; if (s.status === 'succeeded') emit('completed', s) }, onError: e => { error.value = e.message } })
    }
  } catch (e) { if (token === generation) error.value = e.message }
}
async function inspect(j) { selected.value = j.id; try { details.value = await request(`/jobs/${j.id}`) } catch (e) { error.value = e.message } }
async function cancel(j) { try { await jobs.cancel(j.id); await refresh() } catch (e) { error.value = e.message } }
async function resumeProvider() { try { await request(`/jobs/${selected.value}/resume-provider`, { method: 'POST' }); selected.value = null; await refresh() } catch (e) { error.value = e.message } }
async function recoverOutput() { try { await request(`/jobs/${selected.value}/recover-output`, { method: 'POST' }); selected.value = null; await refresh() } catch (e) { error.value = e.message } }
async function reconcile() { try { await request(`/jobs/${selected.value}/reconcile`, { method: 'POST', body: { outcome: outcome.value, note: note.value, no_charge: noCharge.value, credits: credits.value || null } }); await refresh(); selected.value = null } catch (e) { error.value = e.message } }
onMounted(refresh); watch(() => [props.workId, props.refreshKey], refresh); onUnmounted(() => { generation++; controller.abort() })
</script>
<template><aside v-if="open" class="task-drawer"><header><div><span class="eyebrow">ACTIVITY</span><h2>创作任务</h2></div><button class="icon-button" title="关闭任务抽屉" @click="emit('close')"><Icon name="close"/></button></header><p class="small muted">关闭页面后任务继续运行，重新打开即可查看。</p><p v-if="error" class="form-error">{{ error }}</p><div v-if="!items.length" class="drawer-empty">还没有任务<br/><span class="small muted">预览并确认一次创作后，进度会显示在这里。</span></div><article v-for="j in items" :key="j.id" class="job-item"><div class="job-title"><span class="status-dot" :class="j.status"/><strong>{{ operationNames[j.operation] || '创作任务' }}</strong><span class="job-status">{{ statusName[j.status] }}</span></div><p v-if="j.error" class="small job-error">{{ j.error }}</p><div class="job-actions"><span class="small muted">{{ new Date(j.created_at).toLocaleString('zh-CN') }}</span><button class="text-button" @click="inspect(j)">详情</button><button v-if="j.result?.proposed_revision_id" class="text-button" @click="emit('open-result', j)">查看结果</button><button v-if="['queued', 'running', 'waiting_provider'].includes(j.status)" class="text-button" @click="cancel(j)">停止</button></div><div v-if="selected === j.id && details" class="job-detail"><p class="small">预留 {{ details.usage?.reserved }} {{ details.usage?.unit }} · {{ details.usage?.status === 'held' ? '实际用量待核对' : '已记账' }}</p><div v-if="details.external_reference" class="small muted">供应商任务：{{ details.external_reference.task_id }}<br/>请求追踪：{{ details.external_reference.request_id }}</div><button v-if="details.can_resume_provider" class="button small" @click="resumeProvider">继续查询已有任务</button><button v-if="details.can_recover_output" class="button small" @click="recoverOutput">恢复已返回产物 · 不重新生成</button><form v-if="['needs_check', 'succeeded', 'failed', 'cancelled'].includes(j.status) && details.usage?.status === 'held'" class="reconcile-form" @submit.prevent="reconcile"><select class="input" v-model="outcome"><option value="unknown">结果仍未知</option><option value="not_executed">确认未执行且未收费</option><option value="executed_lost">已执行，记录用量 / 产物不可恢复</option></select><input class="input" v-model="credits" inputmode="decimal" placeholder="控制台实耗 Credits（可选）"/><input class="input" v-model="note" placeholder="核对依据" required/><label class="small"><input type="checkbox" v-model="noCharge"/>确认未收费</label><button class="button small">保存核对记录</button></form></div></article></aside></template>
