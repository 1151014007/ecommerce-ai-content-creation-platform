<script setup>
import { ref } from 'vue'
import { request, downloadFile } from '../../lib/http'
const props = defineProps({ work: Object })
const emit = defineEmits(['close'])
const checked = ref(false), busy = ref(false), error = ref(''), result = ref(null)
const selection = ref({ text: true, images: true, video: true, audio: true, srt: true, editable: true })
const labels = { text: '文案与脚本', images: '图片', video: '视频成片', audio: '配音', srt: '字幕 SRT', editable: '编辑源文件与素材' }
const key = crypto.randomUUID()
async function run() {
  busy.value = true; error.value = ''
  try {
    if (!result.value) {
      await request(`/works/revisions/${props.work.id}/confirm`, { method: 'POST', body: { content_hash: props.work.content_hash } })
      result.value = await request('/exports', { method: 'POST', body: { revision_id: props.work.id, selection: selection.value }, headers: { 'Idempotency-Key': key } })
    }
    await downloadFile(`/exports/${result.value.id}/download`, `content-v${props.work.revision}.zip`)
  } catch (e) { error.value = e.message } finally { busy.value = false }
}
</script>
<template><div class="modal-backdrop" @click.self="emit('close')"><section class="modal" role="dialog" aria-modal="true" aria-label="检查并导出"><span class="eyebrow">READY TO DELIVER</span><h2>检查，然后交付。</h2><p class="text-secondary">{{ work.data.title }} · v{{ work.revision }}<br/>一个内容包对应一个确定的版本。</p><div class="export-options"><label v-for="(name, field) in labels" :key="field"><input type="checkbox" v-model="selection[field]" :disabled="!!result"/>{{ name }}</label></div><label class="review-checkbox"><input type="checkbox" v-model="checked"/>我已核对这一版本的商品参数、价格、素材使用权和宣传表述。</label><p class="small muted">下载前将再次检查商品资料有效期和文件校验和。编辑源文件使用稳定素材 ID，ZIP 中附文件与来源清单。</p><p v-if="error" class="form-error">{{ error }}</p><p v-if="result" class="small">已建立版本内容包 · {{ result.manifest.files.length }} 个文件</p><div class="button-row"><button class="button" @click="emit('close')">返回</button><button class="button primary" :disabled="!checked || busy" @click="run">{{ busy ? '正在校验与打包…' : result ? '下载内容包' : '确认并下载 ZIP' }}</button></div></section></div></template>
