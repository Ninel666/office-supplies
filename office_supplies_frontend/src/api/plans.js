import api from './index'

export const plansApi = {
  getList(params) {
    return api.get('/plans', { params })
  },
  getDetail(id) {
    return api.get(`/plans/${id}`)
  },
  create(data) {
    return api.post('/plans', data)
  },
  updateStatus(id, data) {
    return api.put(`/plans/${id}/status`, data)
  }
}