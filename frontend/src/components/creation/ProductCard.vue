<script setup>
import { onMounted, reactive, ref } from 'vue'
import { cards } from '../../features/cards/api'
import Icon from '../Icon.vue'
const props = defineProps({ modelValue: Object, suggestions: Object, canExtract: Boolean })
const emit = defineEmits(['update:modelValue', 'extract'])
const items = ref([]), current = ref(null), editing = ref(false), busy = ref(false), error = ref('')
const form = reactive({ product_name: '', sku: '', brand: '', facts: [], asset_ids: [], price_valid_until: null })
async function refresh() { try { items.value = await cards.list() } catch (e) { error.value = e.message } }
onMounted(refresh)
function select(event) { const card = items.value.find(x => x.id === event.target.value); current.value = card; emit('update:modelValue', card || null) }
function edit(fresh = false) { current.value = fresh ? null : props.modelValue; Object.assign(form, current.value ? JSON.parse(JSON.stringify(current.value.data)) : { product_name: '', sku: '', brand: '', facts: [], asset_ids: [], price_valid_until: null }); editing.value = true; error.value = '' }
function addFact() { form.facts.push({ id: crypto.randomUUID(), name: '', value: '', confirmed: true, source: '作者录入' }) }
async function save() { busy.value = true; error.value = ''; try { const r = current.value ? await cards.update(current.value.card_id, form, current.value.revision) : await cards.create(form); emit('update:modelValue', r); current.value = r; editing.value = false; await refresh() } catch (e) { error.value = e.message } finally { busy.value = false } }

function useSuggestions() {
  if (!props.suggestions || props.suggestions.card_revision_id !== (props.modelValue?.id || null)) return
  edit(!props.modelValue)
  if (!form.product_name) form.product_name = props.suggestions.product_name
  const known = new Set(form.facts.map(f => f.id))
  form.facts.push(...props.suggestions.facts.filter(f => !known.has(f.id)).map(f => ({ ...f, confirmed: false })))
  form.asset_ids = [...new Set([...form.asset_ids, props.suggestions.asset_id])]
}
</script>
<template><section class="product-card"><div class="panel-label"><span>商品资料</span><button class="text-button" @click="edit(true)"><Icon name="plus" :size="14"/>新建</button></div><select class="input" :value="modelValue?.id || ''" @change="select"><option value="">选择商品资料卡</option><option v-for="item in items" :key="item.id" :value="item.id">{{ item.data.product_name }}{{ item.data.sku ? ` · ${item.data.sku}` : '' }}</option></select><button class="text-button vision-action" :disabled="!canExtract" @click="emit('extract')">从所选图片识别资料 →</button><div v-if="suggestions && suggestions.card_revision_id === (modelValue?.id || null)" class="vision-suggestions"><p>识别到 {{ suggestions.facts.length }} 条待核实资料。</p><button class="text-button" @click="useSuggestions">查看并核实资料</button></div><template v-if="modelValue && !editing"><div class="card-summary"><strong>{{ modelValue.data.product_name }}</strong><span class="muted small">{{ modelValue.data.brand }} · v{{ modelValue.revision }}</span><dl><template v-for="fact in modelValue.data.facts" :key="fact.id"><dt>{{ fact.name }}<span v-if="!fact.confirmed"> · 待确认</span></dt><dd>{{ fact.value }}</dd></template></dl><button class="text-button" @click="edit()">编辑资料</button></div></template><form v-if="editing" class="card-edit" @submit.prevent="save"><label>商品名称<input class="input" v-model="form.product_name" required maxlength="180"/></label><label>品牌<input class="input" v-model="form.brand"/></label><label>SKU 标签<input class="input" v-model="form.sku" placeholder="颜色 / 容量 / 款式"/></label><label>价格有效至（可选）<input class="input" type="datetime-local" :value="form.price_valid_until ? new Date(new Date(form.price_valid_until).getTime() - new Date(form.price_valid_until).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : ''" @change="form.price_valid_until = $event.target.value ? new Date($event.target.value).toISOString() : null"/></label><div v-for="(f, i) in form.facts" :key="f.id" class="fact-edit"><input class="input" v-model="f.name" placeholder="参数名称" required/><input class="input" v-model="f.value" placeholder="参数值" required/><input class="input" v-model="f.source" placeholder="来源：规格表、包装信息或作者记录" maxlength="1000"/><label class="small"><input type="checkbox" v-model="f.confirmed"/> 已核实</label><button type="button" class="text-button" @click="form.facts.splice(i, 1)">移除</button></div><button type="button" class="text-button" @click="addFact">＋ 添加参数或卖点</button><p v-if="error" class="form-error">{{ error }}</p><div class="button-row"><button class="button primary" :disabled="busy">保存资料</button><button class="button" type="button" @click="editing = false">取消</button></div></form></section></template>
