import { createRouter, createWebHistory } from 'vue-router'
import CreatePage from '../pages/CreatePage.vue'
import WorksPage from '../pages/WorksPage.vue'
import TemplatesPage from '../pages/TemplatesPage.vue'
import SettingsPage from '../pages/SettingsPage.vue'
export const router = createRouter({ history: createWebHistory(), routes: [
  { path: '/', redirect: '/create' }, { path: '/create', component: CreatePage },
  { path: '/templates', component: TemplatesPage }, { path: '/works', component: WorksPage },
  { path: '/settings', component: SettingsPage }, { path: '/:pathMatch(.*)*', redirect: '/create' },
] })
