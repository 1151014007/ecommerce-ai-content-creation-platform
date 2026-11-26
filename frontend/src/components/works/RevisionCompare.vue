<script setup>
import { ref, onMounted, computed } from 'vue'
import { works } from '../../features/works/api'
const props = defineProps({ work: Object })
const emit = defineEmits(['close', 'adopted'])
const items = ref([]), selected = ref(null), error = ref(''), busy = ref(false)
const currentText = computed(() => JSON.stringify(props.work.data.document, null, 2))
onMounted(async () => { try { items.value = await works.revisions(props.work.work_id); selected.value = items.value[0] } catch (e) { error.value = e.message } })
async function adopt() { busy.value = true; try { const latest = await works.get(props.work.work_id); const r = await works.restore(props.work.work_id, selected.value.id, latest.head_revision); emit('adopted', r) } catch (e) { error.value = e.message } finally { busy.value = false } }
</script>
<template><div class="modal-backdrop" @click.self="emit('close')"><section class="modal history-modal" role="dialog" aria-modal="true" aria-label="版本历史"><span class="eyebrow">VERSION HISTORY</span><h2>每一步，都有迹可循。</h2><p class="text-secondary">采用历史或候选版本会保存为新版本，原有编辑仍保留。</p><p v-if="error" class="form-error">{{ error }}</p><div class="history-body"><aside><button v-for="r in items" :key="r.id" :class="{ selected: selected?.id === r.id }" @click="selected = r"><b>v{{ r.revision }} <span v-if="r.candidate">候选</span></b><time>{{ new Date(r.created_at).toLocaleString('zh-CN') }}</time></button></aside><div class="revision-diff"><div><span>当前打开 · v{{ work.revision }}</span><pre>{{ currentText }}</pre></div><div><span>所选版本 · v{{ selected?.revision }}</span><pre>{{ JSON.stringify(selected?.data.document, null, 2) }}</pre></div></div></div><div class="button-row"><button class="button" @click="emit('close')">关闭</button><button class="button primary" :disabled="!selected || busy" @click="adopt">采用所选版本</button></div></section></div></template>
