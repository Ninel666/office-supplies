import api from './index'

export const userApi = {
  getList(params) {
    return api.get('/user/list', { params })
  },
  
  getDetail(id) {
    return api.get(`/user/${id}`)
  },
  
  update(id, data) {
    return api.put(`/user/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/user/${id}`)
  },
  
  resetPassword(id, data) {
    return api.post(`/user/${id}/reset-password`, data)
  }
}
