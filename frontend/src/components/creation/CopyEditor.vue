<script setup>
import { ref } from 'vue'
import Icon from '../Icon.vue'
const props = defineProps({ modelValue: { type: Object, default: () => ({ blocks: [] }) } })
const emit = defineEmits(['update:modelValue', 'rewrite'])
const selected = ref(null), instruction = ref('')
function update(index, text) { const doc = JSON.parse(JSON.stringify(props.modelValue)); doc.blocks[index].text = text; doc.review_status = 'needs_review'; emit('update:modelValue', doc) }
function remove(index) { const doc = JSON.parse(JSON.stringify(props.modelValue)); doc.blocks.splice(index, 1); emit('update:modelValue', doc) }
function add() { emit('update:modelValue', { ...props.modelValue, blocks: [...(props.modelValue.blocks || []), { id: crypto.randomUUID(), type: 'paragraph', text: '', fact_refs: [] }] }) }
</script>
<template><div class="copy-editor"><div v-if="modelValue.grounding_issues?.length" class="review-note"><strong>这些信息需要核实</strong><p v-for="issue in modelValue.grounding_issues" :key="issue">{{ issue }}</p></div><div v-for="(block, index) in modelValue.blocks" :key="block.id" class="copy-block" :class="block.type"><div class="block-gutter"><span>{{ String(index + 1).padStart(2, '0') }}</span><button class="icon-button" title="移除文本块" @click="remove(index)"><Icon name="close" :size="12"/></button></div><div class="block-body"><textarea :aria-label="`文本块 ${index + 1}`" :rows="Math.max(2, Math.ceil(block.text.length / 30))" :value="block.text" placeholder="在这里写下内容…" @input="update(index, $event.target.value)"/><div class="block-foot"><span v-if="block.fact_refs?.length" class="small muted">引用参数 · {{ block.fact_refs.join(' / ') }}</span><button class="text-button" @click="selected = selected === block.id ? null : block.id">局部改写 <Icon name="arrow" :size="13"/></button></div><form v-if="selected === block.id" class="rewrite-form" @submit.prevent="emit('rewrite', { block_id: block.id, instruction }); selected = null"><input class="input" v-model="instruction" placeholder="例如：更简洁，保留商品参数" required/><button class="button small">预览改写</button></form></div></div><button class="add-block" @click="add"><Icon name="plus" :size="15"/>添加文本块</button></div></template>
