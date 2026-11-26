<script setup>
import { ref } from 'vue'
import { auth } from '../lib/http'
import Icon from '../components/Icon.vue'
const emit = defineEmits(['signed-in'])
const username = ref(''), password = ref(''), error = ref(''), loading = ref(false)
async function submit() {
  if (loading.value) return
  loading.value = true; error.value = ''
  try { emit('signed-in', await auth.login(username.value, password.value)) }
  catch (e) { error.value = e.message || '连接未完成，请检查服务后重试' }
  finally { loading.value = false }
}
</script>
<template>
  <main class="login-page">
    <section class="login-story">
      <a class="brand" href="/" aria-label="Commerce Studio"><span class="brand-mark">c<span/></span><span>Commerce<span class="brand-light"> Studio</span></span></a>
      <div class="login-statement"><span class="eyebrow">YOUR PRODUCT. YOUR STORY.</span><h1>从一件商品，<br>到一整套内容。</h1><p>图片、文案与视频，在一个创作空间里完成。</p></div>
      <div class="still-life" aria-hidden="true">
        <svg viewBox="0 0 580 330"><ellipse cx="294" cy="279" rx="223" ry="22" fill="#d9dbd0"/>
          <path d="M88 122 195 90l69 36-108 34z" fill="#d4c5aa"/><path d="m88 122 68 38v117l-68-37z" fill="#b7a68b"/><path d="m156 160 108-34v115l-108 36z" fill="#e1d5bf"/>
          <path d="m193 93 27 14-106 35-26-17z" fill="#eee6d7"/><rect x="179" y="191" width="55" height="33" rx="2" fill="#f4efe5"/><path d="M188 200h32m-32 7h24" stroke="#b2a68f" stroke-width="2"/>
          <rect x="291" y="83" width="89" height="193" rx="31" fill="#87947b"/><path d="M307 88v170" stroke="#a8b39f" stroke-width="5" opacity=".6"/><rect x="309" y="59" width="53" height="37" rx="10" fill="#545f4d"/><path d="M318 69h35" stroke="#718069" stroke-width="3"/><rect x="309" y="167" width="52" height="33" rx="1" fill="#ecede2"/><path d="M320 179h30m-25 8h20" stroke="#8a947c" stroke-width="2"/>
          <path d="M406 173h75l-7 101h-59z" fill="#e9e7dd"/><ellipse cx="444" cy="173" rx="38" ry="11" fill="#c7cabd"/><ellipse cx="444" cy="173" rx="31" ry="7" fill="#b1b9a7"/><path d="M480 188c40-4 37 49-3 45" fill="none" stroke="#d8dbd0" stroke-width="10"/>
          <path d="M56 303h469" stroke="#afb5a3" stroke-width="1"/>
        </svg>
        <div class="still-label"><span>01 / PRODUCT CONTENT</span><span>原始素材 → 创作 → 成品</span></div>
      </div>
      <footer class="login-foot">为商品运营而设计<span>CREATED WITH INTENTION</span></footer>
    </section>
    <section class="login-form-area"><div class="login-form-wrap"><span class="eyebrow muted">WELCOME TO YOUR WORKSPACE</span><h2>登录创作空间</h2><p class="text-secondary">继续制作你的下一份商品内容。</p>
      <form @submit.prevent="submit"><label for="username">账号</label><input id="username" v-model="username" name="username" autocomplete="username" placeholder="输入账号" required maxlength="80"/><label for="password">密码</label><input id="password" v-model="password" name="password" type="password" autocomplete="current-password" placeholder="输入密码" required/><p v-if="error" role="alert" class="form-error">{{ error }}</p><button type="submit" class="button primary login-submit" :disabled="loading"><span>{{ loading ? '正在登录…' : '进入工作台' }}</span><Icon name="arrow"/></button></form>
      <p class="login-hint">账号由本地初始化工具创建。<br>首次登录信息保存在项目的本地配置中。</p>
    </div><span class="login-copyright">Commerce Studio · 内容创作工作台</span></section>
  </main>
</template>
