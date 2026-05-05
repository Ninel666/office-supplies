import api from './index'

export const authApi = {
  login(data) {
    return api.post('/auth/login', data)
  },

  refresh() {
    return api.post('/auth/refresh', {})
  },
  
  register(data) {
    return api.post('/auth/register', data)
  },
  
  getProfile() {
    return api.get('/auth/profile')
  },
  
  changePassword(data) {
    return api.put('/auth/password', data)
  },

  forgotPassword(data) {
    return api.post('/auth/forgot-password', data)
  },

  resetPassword(data) {
    return api.post('/auth/reset-password', data)
  },

  getDepartments() {
    return api.get('/auth/departments')
  },

  getPublicSuppliers() {
    return api.get('/auth/suppliers')
  }
}
