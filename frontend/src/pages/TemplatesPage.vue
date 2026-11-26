<script setup>
import Icon from '../components/Icon.vue'
import { ref, onMounted } from 'vue'
import { request } from '../lib/http'
const saved = ref([]), error = ref('')
onMounted(async () => { try { saved.value = await request('/templates') } catch (e) { error.value = e.message } })
const recipes = [
  { kind: 'title', label: '商品标题', sub: '让商品被看见', detail: '品牌、品类与核心参数，组合成清楚的电商标题。', no: '01', color: 'sage' },
  { kind: 'selling_points', label: '商品卖点', sub: '把特点讲成价值', detail: '基于已核实参数，提炼可以直接使用的卖点文案。', no: '02', color: 'sand' },
  { kind: 'detail', label: '详情文案', sub: '讲清楚，再打动', detail: '从开篇、使用场景到参数说明，组织商品详情内容。', no: '03', color: 'stone' },
  { kind: 'social', label: '社交种草', sub: '自然地分享好物', detail: '为社交渠道撰写正文，用具体场景介绍商品。', no: '04', color: 'peach' },
  { kind: 'video_script', label: '短视频脚本', sub: '先有故事，再有镜头', detail: '用场景、画面与口播组织可以继续拍摄或制作的脚本。', no: '05', color: 'sage' },
  { kind: 'live_script', label: '直播话术', sub: '让介绍顺畅起来', detail: '整理讲品节奏、产品介绍与互动引导，不虚构优惠。', no: '06', color: 'sand' },
]
</script>
<template><div class="library-page"><header class="library-heading"><div><span class="eyebrow">A PLACE TO START</span><h1>模板</h1><p>选一个起点，把更多时间留给内容。</p></div><span class="small muted">内置文案配方 · 6 种</span></header><p v-if="error" class="form-error">{{ error }}</p><template v-if="saved.length"><div class="template-section-title">我的配方 <span>保存下来的品牌表达与排版</span></div><div class="templates-grid saved-recipes"><RouterLink v-for="t in saved" :key="t.id" class="recipe-card compact-recipe" :to="{ path: '/create', query: { template: t.id } }"><span class="eyebrow">PRIVATE RECIPE · V{{ t.revision }}</span><h3>{{ t.name }}</h3><p>{{ {copy: '文案', image: '商品图', layout: '设计物料', audio: '配音字幕', video: '视频'}[t.kind] }}</p><span class="text-button">选择商品并复用 →</span></RouterLink></div></template><div class="template-section-title">商品内容 <span>基于同一份商品资料，适配不同的表达方式</span></div><div class="templates-grid"><RouterLink v-for="r in recipes" :key="r.kind" class="recipe-card" :to="{ path: '/create', query: { kind: r.kind } }"><div class="recipe-art" :class="r.color"><span class="recipe-no">{{ r.no }} / COMMERCE</span><p>{{ r.sub }}</p><Icon name="arrow" :size="24"/></div><div class="recipe-info"><h3>{{ r.label }}</h3><p>{{ r.detail }}</p><span>使用配方 <Icon name="arrow" :size="14"/></span></div></RouterLink></div></div></template>
