<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import LoginPage from './pages/LoginPage.vue'
import Icon from './components/Icon.vue'
import { auth } from './lib/http'
const user = ref(null), ready = ref(false), error = ref('')
function expired() { user.value = null }
onMounted(async () => { window.addEventListener('auth:expired', expired); try { user.value = await auth.me() } catch {} finally { ready.value = true } })
onUnmounted(() => window.removeEventListener('auth:expired', expired))
async function logout() { try { await auth.logout(); user.value = null } catch (e) { error.value = e.message } }
</script>
<template><div v-if="!ready" class="app-loading">正在打开创作空间…</div><LoginPage v-else-if="!user" @signed-in="user = $event"/><div v-else class="app-shell"><aside class="app-rail"><RouterLink class="rail-brand" to="/create"><span class="brand-mark">c<span/></span><span>Commerce<span class="brand-sub">STUDIO</span></span></RouterLink><div class="rail-space"><span class="space-avatar">C</span><div><strong>我的创作空间</strong><span>Private workspace</span></div><Icon name="chevron" :size="12"/></div><nav class="main-nav"><RouterLink to="/create"><Icon name="layers"/>创作</RouterLink><RouterLink to="/templates"><Icon name="grid"/>模板</RouterLink><RouterLink to="/works"><Icon name="folder"/>作品</RouterLink><RouterLink to="/settings"><Icon name="settings"/>设置</RouterLink></nav><div class="rail-bottom"><div class="rail-note"><span class="tiny-line"/><span>为每一件好商品<br/>创造更好的表达。</span></div><div class="rail-user"><span class="user-avatar">{{ user.username.slice(0, 1).toUpperCase() }}</span><div><strong>{{ user.username }}</strong><span>本地账号</span></div><button title="退出登录" class="icon-button" @click="logout"><Icon name="arrow" :size="16"/></button></div><p v-if="error" class="small form-error">{{ error }}</p></div></aside><div class="app-content"><RouterView/></div></div></template>
