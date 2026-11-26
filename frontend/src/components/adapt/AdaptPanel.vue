<script setup>
import { computed, ref, watch } from 'vue'
import Icon from '../Icon.vue'
const props = defineProps({ open: Boolean, document: Object })
const emit = defineEmits(['close', 'run'])
const language = ref('en'), ratio = ref('3:4'), selected = ref([])
watch(() => props.open, open => { if (open) selected.value = [] })
const fields = computed(() => {
  const d = props.document || {}, rows = []
  for (const [i, b] of (d.blocks || []).entries()) rows.push({ id: `copy:${b.id}`, label: `文本块 ${i + 1}`, text: b.text })
  for (const [i, t] of (d.text_layers || []).entries()) rows.push({ id: `text:${t.id}`, label: `文字层 ${i + 1}`, text: t.text })
  for (const m of d.modules || []) for (const t of m.text_layers || []) rows.push({ id: `module:${m.id}:${t.id}`, label: m.title, text: t.text })
  for (const [i, c] of (d.cues || d.subtitles || []).entries()) rows.push({ id: `cue:${c.id}`, label: `字幕 ${i + 1}`, text: c.text })
  if (!d.cues?.length && d.text) rows.push({ id: 'audio:text', label: '配音稿', text: d.text })
  return rows.filter(r => r.text?.trim())
})
function run(operation, params) { emit('close'); emit('run', { operation, params }) }
</script>
<template><div v-if="open" class="modal-backdrop" @click.self="emit('close')"><section class="modal adapt-modal" role="dialog" aria-modal="true" aria-labelledby="adapt-title"><div class="adapt-title"><div><span class="eyebrow">REPURPOSE YOUR CONTENT</span><h2 id="adapt-title">一稿，多种表达。</h2></div><button class="icon-button" title="关闭适配面板" @click="emit('close')"><Icon name="close"/></button></div><div class="adapt-section"><div class="panel-label">内容语言</div><p>容量、价格和型号保持原值。文字仍可编辑，翻译配音需重新生成并校时。</p><div class="button-row"><select class="input" v-model="language"><option value="en">English</option><option value="zh-CN">简体中文</option></select><button class="button primary" :disabled="!fields.length" @click="run('adapt.translate', { language, fields: selected })">预览翻译任务<Icon name="arrow" :size="14"/></button></div><details v-if="fields.length"><summary>选择文字范围 · 默认全部 {{ fields.length }} 处</summary><label v-for="f in fields" :key="f.id"><input type="checkbox" v-model="selected" :value="f.id"/><span><b>{{ f.label }}</b>{{ f.text.slice(0, 65) }}</span></label></details><p v-else class="small muted">当前版本没有可翻译的文字层。</p></div><div v-if="document?.canvas" class="adapt-section"><div class="panel-label">画布比例</div><p>本地重新排版并渲染，完整展示商品，生成新版本。</p><template v-if="(document.modules?.length || 0) <= 1"><div class="ratio-options"><label v-for="r in ['1:1', '3:4', '9:16']" :key="r" :class="{ active: ratio === r }"><input type="radio" v-model="ratio" :value="r"/><span class="ratio-shape" :style="{ aspectRatio: r.replace(':', ' / ') }"/><b>{{ r }}</b></label></div><button class="button" @click="run('adapt.resize', { ratio })">生成比例版本<Icon name="arrow" :size="14"/></button></template><p v-else>详情长图保留模块结构。单张海报、主图或视频可以适配上述比例。</p></div></section></div></template>
