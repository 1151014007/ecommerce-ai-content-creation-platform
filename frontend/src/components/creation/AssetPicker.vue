<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { assets } from '../../features/assets/api'
import Icon from '../Icon.vue'
const props = defineProps({ modelValue: { type: Array, default: () => [] } })
const emit = defineEmits(['update:modelValue', 'uploaded'])
const items = ref([]), busy = ref(false), error = ref('')
async function refresh() { try { items.value = await assets.list() } catch (e) { error.value = e.message } }
onMounted(() => { refresh(); window.addEventListener('assets:changed', refresh) })
onUnmounted(() => window.removeEventListener('assets:changed', refresh))
function toggle(id) { emit('update:modelValue', props.modelValue.includes(id) ? props.modelValue.filter(x => x !== id) : [...props.modelValue, id]) }
async function upload(event) {
  const file = event.target.files?.[0]; if (!file) return
  busy.value = true; error.value = ''
  try { const a = await assets.upload(file); await refresh(); emit('update:modelValue', [...props.modelValue, a.id]); emit('uploaded', a) }
  catch (e) { error.value = e.message } finally { busy.value = false; event.target.value = '' }
}
</script>
<template><section class="asset-picker"><div class="panel-label"><span>参考素材</span><label class="text-button upload-label"><Icon name="plus" :size="14"/>{{ busy ? '上传中' : '上传' }}<input type="file" :disabled="busy" accept="image/png,image/jpeg,image/webp,audio/*,video/mp4,video/webm" @change="upload"/></label></div><p v-if="error" class="form-error">{{ error }}</p><div class="asset-thumbs"><button v-for="a in items" :key="a.id" class="asset-thumb" :class="{ selected: modelValue.includes(a.id) }" :title="a.name" @click="toggle(a.id)"><img v-if="a.mime.startsWith('image/')" :src="assets.url(a.id)" :alt="a.name"/><Icon v-else :name="a.mime.startsWith('video/') ? 'video' : 'audio'"/><span>{{ a.name }}</span></button></div><p v-if="!items.length" class="muted small">上传商品原图或已有短片，文件仅当前账号可见。</p></section></template>
