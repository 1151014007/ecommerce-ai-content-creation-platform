<script setup>
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import Icon from '../components/Icon.vue'
import ProductCard from '../components/creation/ProductCard.vue'
import AssetPicker from '../components/creation/AssetPicker.vue'
import CopyEditor from '../components/creation/CopyEditor.vue'
import ImageEditor from '../components/images/ImageEditor.vue'
import LayoutEditor from '../components/layouts/LayoutEditor.vue'
import AudioEditor from '../components/audio/AudioEditor.vue'
import TaskDrawer from '../components/creation/TaskDrawer.vue'
import { works } from '../features/works/api'
import { jobs } from '../features/jobs/api'
import { request } from '../lib/http'
import { useCreationSession } from '../features/creation/session'
const route = useRoute(), router = useRouter(), session = useCreationSession()
const card = ref(null), assetIds = ref([]), title = ref('未命名创作'), work = ref(null), document = ref({ blocks: [] })
const kind = ref(route.query.kind || 'selling_points'), language = ref('zh-CN'), channel = ref('通用电商'), instruction = ref(''), dirty = ref(false)
const error = ref(''), notice = ref(''), busy = ref(false), quote = ref(null), pendingCommand = ref(null), idempotencyKey = ref(''), drawer = ref(false), refreshKey = ref(0)
const modes = [{ id: 'copy', label: '文案与脚本', icon: 'copy' }, { id: 'image', label: '商品图片', icon: 'image' }, { id: 'layout', label: '详情与物料', icon: 'layers' }, { id: 'audio', label: '配音与字幕', icon: 'audio' }]
const mode = ref('copy'), capabilities = ref([])
const kinds = { title: '商品标题', selling_points: '卖点文案', detail: '详情文案', social: '社交种草', video_script: '视频脚本', live_script: '直播话术' }
const wordCount = computed(() => (document.value.blocks || []).reduce((n, b) => n + b.text.length, 0))
function startWriting() { edit({ kind: kind.value, language: language.value, blocks: [{ id: crypto.randomUUID(), type: 'heading', text: '', fact_refs: [] }] }) }
function edit(value) { document.value = value; dirty.value = true }
function adopt(r, force = true) { work.value = r; title.value = r.data.title; mode.value = r.data.kind; session.switchTo(r.work_id); if (force) { document.value = JSON.parse(JSON.stringify(r.data.document)); assetIds.value = r.data.asset_ids || []; dirty.value = false; if (r.data.document.kind in kinds) kind.value = r.data.document.kind; language.value = r.data.document.language || 'zh-CN' } }
async function switchMode(id) { if (mode.value === id) return; try { if (dirty.value) await save(); await fresh(); mode.value = id } catch (e) { error.value = e.message } }
async function load(id) { busy.value = true; error.value = ''; try { const r = await works.get(id); adopt(r); if (r.data.card_revision_id) card.value = await request(`/cards/revisions/${r.data.card_revision_id}`) } catch (e) { error.value = e.message } finally { busy.value = false } }
watch(() => route.query.work, id => { if (id && id !== work.value?.work_id) load(id) })
onMounted(async () => { if (route.query.work) await load(route.query.work); try { capabilities.value = await request('/capabilities') } catch {} window.addEventListener('keydown', shortcut) })
onUnmounted(() => window.removeEventListener('keydown', shortcut))
function shortcut(e) { if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); save() } }
async function save() {
  busy.value = true; error.value = ''
  try {
    const data = { title: title.value, kind: mode.value === 'copy' ? 'copy' : mode.value, card_revision_id: card.value?.id || null, asset_ids: assetIds.value, brand_recipe: work.value?.data.brand_recipe || {}, document: document.value }
    const r = work.value ? await works.save(work.value.work_id, data, work.value.head_revision || work.value.revision) : await works.create(data)
    adopt(r); await router.replace({ path: '/create', query: { work: r.work_id } }); notice.value = '已保存新版本'; return r
  } catch (e) { error.value = e.message; throw e } finally { busy.value = false }
}
async function prepare(operation = 'copy.generate', params = null) {
  error.value = ''; notice.value = ''
  if (!card.value && operation.startsWith('copy.')) { error.value = '请先选择或新建商品资料卡'; return }
  try {
    const r = await save()
    const command = { operation, work_id: r.work_id, base_revision_id: r.id, params: params || { kind: kind.value, language: language.value, channel: channel.value, instruction: instruction.value } }
    busy.value = true; quote.value = await jobs.preview(command); pendingCommand.value = command; idempotencyKey.value = crypto.randomUUID()
    if (!quote.value.metrics.requests) await execute()
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
async function execute() { busy.value = true; error.value = ''; try { await jobs.run(pendingCommand.value, quote.value, idempotencyKey.value); quote.value = null; drawer.value = true; refreshKey.value++ } catch (e) { error.value = e.message } finally { busy.value = false } }
async function completed(job) { if (job.work_id !== work.value?.work_id) return; try { const latest = await works.get(job.work_id); const changed = dirty.value; adopt(latest, !changed); notice.value = changed ? '生成结果已保存，当前未保存的编辑已保留' : job.result.candidate ? '结果已保存为候选版本，可在任务中查看' : '创作已完成，可以继续编辑'; } catch (e) { error.value = e.message } }
async function openResult(job) { try { const r = await works.revision(job.result.proposed_revision_id); const latest = await works.get(r.work_id); adopt({ ...r, head_revision: latest.head_revision }); drawer.value = false } catch (e) { error.value = e.message } }
async function fresh() { work.value = null; document.value = { blocks: [] }; title.value = card.value ? `${card.value.data.product_name} · 新创作` : '未命名创作'; dirty.value = false; session.switchTo(null); await router.replace('/create') }
function rewrite(params) { prepare('copy.rewrite', { kind: kind.value, language: language.value, channel: channel.value, ...params }) }
function download(format) { if (work.value && !dirty.value) window.location.assign(`/api/v1/copy/${work.value.id}/download?format=${format}`); else error.value = '请先保存当前编辑，再下载文件' }
</script>
<template><div class="creation-page"><header class="workspace-bar"><div class="breadcrumb"><span>创作空间</span><Icon name="chevron" :size="12"/><input v-model="title" aria-label="作品名称" @input="dirty = true"/><span v-if="work" class="revision-tag">v{{ work.revision }}</span><span v-if="dirty" class="unsaved-dot" title="有未保存的编辑"/></div><div class="button-row"><button class="button ghost small" @click="fresh"><Icon name="plus" :size="15"/>新创作</button><button class="button small" :disabled="busy" @click="save().catch(() => {})">保存<span class="shortcut">Ctrl S</span></button><button class="button small" @click="drawer = !drawer"><Icon name="history" :size="15"/>任务</button></div></header><div class="creation-body"><aside class="brief-sidebar"><div class="sidebar-heading"><span class="eyebrow">CREATIVE BRIEF</span><h2>这次，创作什么？</h2></div><ProductCard v-model="card"/><div class="sidebar-divider"/><AssetPicker v-model="assetIds"/><div class="sidebar-divider"/><div v-if="mode === 'copy'" class="brief-fields"><label>内容类型<select v-model="kind" class="input"><option v-for="(label, id) in kinds" :key="id" :value="id">{{ label }}</option></select></label><div class="two-fields"><label>发布渠道<select v-model="channel" class="input"><option>通用电商</option><option>淘宝 / 天猫</option><option>抖音</option><option>小红书</option><option>Amazon</option></select></label><label>内容语言<select class="input" v-model="language"><option value="zh-CN">简体中文</option><option value="en">English</option></select></label></div><label>补充要求<textarea v-model="instruction" rows="4" placeholder="例如：为通勤人群介绍这款随行杯，语气自然，突出轻便，避免夸大宣传。"/></label></div><div v-if="mode === 'copy'" class="brief-submit"><button class="button primary" :disabled="busy" @click="prepare()"><span>{{ busy ? '正在准备…' : '预览创作任务' }}</span><Icon name="arrow" :size="16"/></button><p>先看任务与用量，再决定是否生成。</p></div></aside><main class="creation-canvas"><div class="canvas-tabs"><button v-for="item in modes" :key="item.id" :class="{ active: mode === item.id }" @click="switchMode(item.id)"><Icon :name="item.icon" :size="16"/>{{ item.label }}</button><span class="canvas-tabs-spacer"/><span class="canvas-meta">{{ wordCount }} 字</span></div><div v-if="error" role="alert" class="workspace-notice error">{{ error }}</div><div v-if="notice" role="status" class="workspace-notice">{{ notice }}</div><ImageEditor v-if="mode === 'image'" :model-value="document" :asset-ids="assetIds" @update:model-value="edit" @run="prepare($event.operation, $event.params)"/><LayoutEditor v-else-if="mode === 'layout'" :model-value="document" :card="card" :asset-ids="assetIds" @update:model-value="edit" @run="prepare($event.operation, $event.params)"/><AudioEditor v-else-if="mode === 'audio'" :model-value="document" :revision-id="work?.id" :dirty="dirty" @update:model-value="edit" @run="prepare($event.operation, $event.params)" @asset-added="assetIds = [...new Set([...assetIds, $event])]"/><div v-else class="document-scroll"><article class="document-paper"><div class="document-caption"><span>{{ kinds[kind] }}</span><span>{{ language === 'en' ? 'EN' : 'ZH' }} / {{ channel }}</span></div><template v-if="!document.blocks?.length"><div class="editor-empty"><div class="empty-document-icon"><Icon name="copy" :size="26"/></div><h2>好内容，从商品本身开始。</h2><p>选择商品资料，写下创作要求。<br/>生成后，你可以像编辑文档一样修改每一段。</p><div class="empty-steps"><span><b>01</b>准备商品</span><span><b>02</b>确认任务</span><span><b>03</b>编辑与交付</span></div><button class="text-button" @click="startWriting">也可以直接开始写 <Icon name="arrow" :size="14"/></button></div></template><CopyEditor v-else :model-value="document" @update:model-value="edit" @rewrite="rewrite"/><footer v-if="document.blocks?.length" class="document-footer"><span class="small muted">请在导出前核实商品参数、价格和宣传表述。</span><div class="button-row"><button class="text-button" @click="download('txt')">TXT <Icon name="download" :size="14"/></button><button class="text-button" @click="download('md')">Markdown <Icon name="download" :size="14"/></button></div></footer></article></div><footer class="canvas-status"><span><span class="status-dot succeeded"/>{{ dirty ? '有未保存的修改' : work ? '版本已保存' : '就绪' }}</span><span>{{ work ? `作品 ${work.work_id.slice(0, 8)}` : '私有创作空间' }}</span></footer></main></div><TaskDrawer :open="drawer" :work-id="work?.work_id" :refresh-key="refreshKey" @close="drawer = false" @completed="completed" @open-result="openResult"/><div v-if="quote" class="modal-backdrop" @click.self="quote = null"><section class="modal" role="dialog" aria-modal="true" aria-labelledby="quote-title"><span class="eyebrow">READY TO CREATE</span><h2 id="quote-title">确认这次创作</h2><p class="text-secondary">{{ pendingCommand.operation }} · 基于当前保存版本执行</p><dl class="quote-details"><dt>模型请求</dt><dd>{{ quote.metrics.requests }} 次</dd><dt>输出上限</dt><dd>{{ quote.metrics.max_output_tokens || '—' }} tokens</dd><dt>预留额度</dt><dd>{{ quote.estimated_credits }} Credits</dd></dl><p class="quote-basis">{{ quote.metrics.basis }}。此数值不保证等于实际套餐扣减。</p><p v-if="!quote.enabled" class="form-error">云端调用当前关闭。请在本地 .env 开启并配置任务上限后重启服务。</p><div class="button-row"><button class="button" @click="quote = null">返回编辑</button><button class="button primary" :disabled="busy || !quote.enabled" @click="execute">确认并生成<Icon name="arrow" :size="15"/></button></div></section></div></div></template>
