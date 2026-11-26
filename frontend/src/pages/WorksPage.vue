<script setup>
import { computed, onMounted, ref } from 'vue'
import { works } from '../features/works/api'
import { assets } from '../features/assets/api'
import Icon from '../components/Icon.vue'
const items = ref([]), error = ref(''), search = ref('')
const filtered = computed(() => items.value.filter(w => w.data.title.toLowerCase().includes(search.value.toLowerCase())))
const labels = { copy: '文案', image: '商品图', layout: '设计物料', audio: '配音字幕', video: '视频' }
onMounted(async () => { try { items.value = await works.list() } catch (e) { error.value = e.message } })
</script>
<template><div class="library-page"><header class="library-heading"><div><span class="eyebrow">YOUR COLLECTION</span><h1>作品</h1><p>从一份草稿，到可以交付的内容。</p></div><RouterLink class="button primary" to="/create"><Icon name="plus" :size="16"/>开始新创作</RouterLink></header><div class="library-toolbar"><span>{{ items.length }} 个作品</span><label class="search-input"><Icon name="search" :size="16"/><input v-model="search" placeholder="搜索作品名称" aria-label="搜索作品名称"/></label></div><p v-if="error" class="form-error">{{ error }}</p><div v-if="!filtered.length" class="large-empty"><Icon name="folder" :size="32"/><h2>{{ search ? '没有匹配的作品' : '把你的第一份创作留在这里' }}</h2><p>创作时保存的每个版本，都会成为下一次修改的起点。</p><RouterLink class="button" to="/create">进入创作空间<Icon name="arrow" :size="15"/></RouterLink></div><div v-else class="works-grid"><RouterLink v-for="w in filtered" :key="w.work_id" class="work-card" :to="{ path: '/create', query: { work: w.work_id } }"><div class="work-cover" :class="w.data.kind"><img v-if="w.data.document.preview_asset_id" :src="assets.url(w.data.document.preview_asset_id)" alt="作品预览"/><div v-else class="text-cover"><span>{{ labels[w.data.kind] }}</span><p>{{ w.data.document.blocks?.[0]?.text || w.data.title }}</p></div><span class="cover-version">v{{ w.revision }}</span></div><div class="work-info"><h3>{{ w.data.title }}</h3><div><span>{{ labels[w.data.kind] }}</span><time>{{ new Date(w.created_at).toLocaleDateString('zh-CN') }}</time></div></div></RouterLink></div></div></template>
