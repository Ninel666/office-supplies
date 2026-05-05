import api from './index'

export const notificationApi = {
  getList(params) {
    return api.get('/notifications', { params })
  },
  getUnreadCount() {
    return api.get('/notifications/unread-count')
  },
  markRead(id) {
    return api.post(`/notifications/${id}/read`)
  },
  markAllRead() {
    return api.post('/notifications/read-all')
  }
}