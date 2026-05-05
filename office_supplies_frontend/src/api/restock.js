import api from './index'

export const restockApi = {
  list(params) {
    return api.get('/restock/requests', { params })
  },
  detail(id) {
    return api.get(`/restock/requests/${id}`)
  },
  create(data) {
    return api.post('/restock/requests', data)
  },
  approve(id, data) {
    return api.post(`/restock/requests/${id}/approve`, data)
  },
  reject(id, data) {
    return api.post(`/restock/requests/${id}/reject`, data)
  },
  toPlan(id, data) {
    return api.post(`/restock/requests/${id}/to-plan`, data)
  }
}

