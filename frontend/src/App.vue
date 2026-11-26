<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import LoginPage from './pages/LoginPage.vue'
import { auth } from './lib/http'
const user = ref(null), ready = ref(false), error = ref('')
function expired() { user.value = null }
onMounted(async () => { window.addEventListener('auth:expired', expired); try { user.value = await auth.me() } catch {} finally { ready.value = true } })
onUnmounted(() => window.removeEventListener('auth:expired', expired))
async function logout() { try { await auth.logout(); user.value = null } catch (e) { error.value = e.message } }
</script>
<template><div v-if="!ready" class="app-loading">正在打开创作空间…</div><LoginPage v-else-if="!user" @signed-in="user = $event"/><main v-else class="session-home"><span class="eyebrow">COMMERCE STUDIO</span><h1>内容工作台</h1><p>已登录为 {{ user.username }}</p><p v-if="error" class="form-error">{{ error }}</p><button class="button" @click="logout">退出登录</button></main></template>
