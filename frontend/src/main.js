import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import './style.css'
import './workspace.css'
import './theme.css'
import './media.css'
import './adapt.css'

createApp(App).use(router).mount('#app')
