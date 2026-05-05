import { createApp } from 'vue'
import { createPinia } from 'pinia'
import ElementPlus from 'element-plus'
import 'element-plus/dist/index.css'
import App from './App.vue'
import router from './router'

const app = createApp(App)

// One-time migration: older builds used localStorage (shared across tabs).
// Move credentials into sessionStorage so each tab/window can be independent.
try {
  const oldToken = localStorage.getItem('token')
  const oldRefresh = localStorage.getItem('refresh_token')
  const oldUser = localStorage.getItem('user')
  if (oldToken && !sessionStorage.getItem('token')) sessionStorage.setItem('token', oldToken)
  if (oldRefresh && !sessionStorage.getItem('refresh_token')) sessionStorage.setItem('refresh_token', oldRefresh)
  if (oldUser && !sessionStorage.getItem('user')) sessionStorage.setItem('user', oldUser)
  localStorage.removeItem('token')
  localStorage.removeItem('refresh_token')
  localStorage.removeItem('user')
} catch {
  // ignore
}

app.use(createPinia())
app.use(router)
app.use(ElementPlus)

app.mount('#app')
