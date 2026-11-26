<script setup>
import { ref } from 'vue'
import ShotGenerator from './ShotGenerator.vue'
import TimelineEditor from './TimelineEditor.vue'
defineProps({ modelValue: Object, assetIds: Array })
const emit = defineEmits(['update:modelValue', 'run', 'asset-added'])
const tab = ref('timeline')
</script>
<template><div class="video-editor"><div class="video-subnav"><button :class="{ active: tab === 'timeline' }" @click="tab = 'timeline'">时间线成片</button><button :class="{ active: tab === 'generate' }" @click="tab = 'generate'">图生镜头</button></div><TimelineEditor v-if="tab === 'timeline'" :model-value="modelValue" :asset-ids="assetIds" @update:model-value="emit('update:modelValue', $event)" @run="emit('run', $event)"/><ShotGenerator v-else :model-value="modelValue" :asset-ids="assetIds" @run="emit('run', $event)" @asset-added="emit('asset-added', $event)"/></div></template>
