import api from './index'

export const adminApi = {
  getDashboard() {
    return api.get('/admin/dashboard')
  },
  
  getDepartments() {
    return api.get('/admin/departments')
  },
  
  createDepartment(data) {
    return api.post('/admin/departments', data)
  },
  
  updateDepartment(id, data) {
    return api.put(`/admin/departments/${id}`, data)
  },
  
  deleteDepartment(id) {
    return api.delete(`/admin/departments/${id}`)
  },
  
  getApprovalFlows() {
    return api.get('/admin/approval-flows')
  },
  
  updateApprovalFlow(id, data) {
    return api.put(`/admin/approval-flows/${id}`, data)
  },
  
  getRequestStatistics() {
    return api.get('/admin/request-statistics')
  },

  getSupplierProductRequests(params) {
    return api.get('/admin/supplier-product-requests', { params })
  },

  approveSupplierProductRequest(id, data) {
    return api.post(`/admin/supplier-product-requests/${id}/approve`, data)
  },

  rejectSupplierProductRequest(id, data) {
    return api.post(`/admin/supplier-product-requests/${id}/reject`, data)
  },

  getSupplyFeedback(params) {
    return api.get('/admin/supply-feedback', { params })
  },

  listAuditLogs(params) {
    return api.get('/admin/audit-logs', { params })
  }
}
