import api from './index'

export const procurementApi = {
  getRequests(params) {
    return api.get('/procurement/requests', { params })
  },
  
  getDetail(id) {
    return api.get(`/procurement/requests/${id}`)
  },
  
  create(data) {
    return api.post('/procurement/requests', data)
  },
  
  approve(id, data) {
    return api.post(`/procurement/requests/${id}/approve`, data)
  },
  
  reject(id, data) {
    return api.post(`/procurement/requests/${id}/reject`, data)
  },
  
  cancel(id) {
    return api.post(`/procurement/requests/${id}/cancel`)
  },
  
  getApprovalFlow() {
    return api.get('/procurement/approval-flow')
  },

  registerShipment(requestId, data) {
    return api.post(`/procurement/requests/${requestId}/shipments`, data)
  },

  submitReceipt(requestId, data) {
    return api.post(`/procurement/requests/${requestId}/receipt`, data)
  },

  issueToDepartment(requestId) {
    return api.post(`/procurement/requests/${requestId}/issue-to-department`, {})
  },

  trackShipment(trackingNo) {
    return api.get('/procurement/track-shipment', { params: { tracking_no: trackingNo } })
  },

  fulfillFromStock(requestId) {
    return api.post(`/procurement/requests/${requestId}/fulfill-from-stock`, {})
  }
}
