import api from './index'

export const stocktakeApi = {
  getList(params) {
    return api.get('/stocktake', { params })
  },
  getDetail(id) {
    return api.get(`/stocktake/${id}`)
  },
  create(data) {
    return api.post('/stocktake', data)
  },
  updateItems(id, data) {
    return api.put(`/stocktake/${id}/items`, data)
  },
  complete(id) {
    return api.post(`/stocktake/${id}/complete`)
  }
}