import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '../router'

const api = axios.create({
  baseURL: '/api',
  timeout: 10000
})

let lastSessionExpiredNotifyAt = 0
const SESSION_EXPIRED_NOTIFY_GAP_MS = 5000

let isRefreshing = false
let refreshWaiters = []

function _queueRefreshWaiter(cb) {
  refreshWaiters.push(cb)
}

function _flushRefreshWaiters(newToken) {
  refreshWaiters.forEach(cb => cb(newToken))
  refreshWaiters = []
}

// Request interceptor - add token
api.interceptors.request.use(
  config => {
    const token = sessionStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  error => Promise.reject(error)
)

// Response interceptor - handle errors
api.interceptors.response.use(
  response => response.data,
  async error => {
    if (error.response) {
      const status = error.response.status
      const url = error.config?.url || ''
      const backendMsg = error.response.data?.message || error.response.data?.error
      const finalMsg = backendMsg || error.response.statusText || 'Request failed'
      const isLoginRequest = url.includes('/auth/login')
      const isRefreshRequest = url.includes('/auth/refresh')
      const hasToken = !!sessionStorage.getItem('token')
      switch (error.response.status) {
        case 401:
          if (isLoginRequest) break
          if (isRefreshRequest) break
          if (!hasToken) break

          // Try refresh once, then retry original request.
          const refreshToken = sessionStorage.getItem('refresh_token')
          if (!refreshToken) break

          // Avoid infinite loop
          if (error.config && error.config._retry) break
          error.config._retry = true

          if (isRefreshing) {
            return await new Promise((resolve, reject) => {
              _queueRefreshWaiter((newToken) => {
                if (!newToken) return reject(error)
                error.config.headers.Authorization = `Bearer ${newToken}`
                resolve(api.request(error.config))
              })
            })
          }

          isRefreshing = true
          try {
            const refreshRes = await api.post('/auth/refresh', {}, {
              headers: { Authorization: `Bearer ${refreshToken}` }
            })
            if (refreshRes.code === 200 && refreshRes.data?.access_token) {
              const newToken = refreshRes.data.access_token
              sessionStorage.setItem('token', newToken)
              _flushRefreshWaiters(newToken)
              error.config.headers.Authorization = `Bearer ${newToken}`
              return api.request(error.config)
            }
            _flushRefreshWaiters(null)
          } catch (e) {
            _flushRefreshWaiters(null)
          } finally {
            isRefreshing = false
          }

          sessionStorage.removeItem('token')
          sessionStorage.removeItem('refresh_token')
          sessionStorage.removeItem('user')

          if (router.currentRoute.value.path !== '/login') {
            router.push('/login')
          }

          const now = Date.now()
          if (now - lastSessionExpiredNotifyAt > SESSION_EXPIRED_NOTIFY_GAP_MS) {
            lastSessionExpiredNotifyAt = now
            ElMessage.error('Session expired. Please log in again.')
          }
          break
        case 403:
          if (isLoginRequest) break
          ElMessage.error(backendMsg || `Access denied (${status})`)
          break
        case 404:
          ElMessage.error(`Resource not found (${status})`)
          break
        default:
          // Do not append request URL — paths like /auth/password look like stray slashes to users.
          ElMessage.error(finalMsg)
      }
    } else {
      ElMessage.error('Network error')
    }
    return Promise.reject(error)
  }
)

export default api
