import { createApp } from 'vue'
import App from './App.vue'
import { router } from './router'
import './style.css'
import './workspace.css'
import './media.css'
import './adapt.css'
import './theme.css'

createApp(App).use(router).mount('#app')
