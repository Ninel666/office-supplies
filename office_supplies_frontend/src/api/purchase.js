import api from './index'

export const purchaseApi = {
  purchaserListOrders(params) {
    return api.get('/purchase/orders', { params })
  },
  purchaserGetOrder(id) {
    return api.get(`/purchase/orders/${id}`)
  },
  createOrderFromPlan(planId, data) {
    return api.post(`/purchase/orders/from-plan/${planId}`, data)
  },
  uploadPayProof(orderId, data) {
    return api.post(`/purchase/orders/${orderId}/upload-pay-proof`, data)
  },

  supplierListOrders() {
    return api.get('/purchase/supplier/orders')
  },
  supplierConfirmPayment(orderId) {
    return api.post(`/purchase/supplier/orders/${orderId}/confirm-payment`, {})
  },
  supplierShip(orderId, data) {
    return api.post(`/purchase/supplier/orders/${orderId}/ship`, data)
  },

  warehouseInboundOrders() {
    return api.get('/purchase/warehouse/inbound-orders')
  },
  warehouseListOrders(params) {
    return api.get('/purchase/warehouse/orders', { params })
  },
  warehouseReceiveAndStockIn(orderId, data) {
    return api.post(`/purchase/warehouse/orders/${orderId}/receive-and-stock-in`, data)
  }
}

