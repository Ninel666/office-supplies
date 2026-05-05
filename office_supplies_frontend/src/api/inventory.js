import api from './index'

export const inventoryApi = {
  stockIn(data) {
    return api.post('/inventory/stock-in', data)
  },
  
  stockOut(data) {
    return api.post('/inventory/stock-out', data)
  },
  
  getTransactions(params) {
    return api.get('/inventory/transactions', { params })
  },
  
  getAlerts(params) {
    return api.get('/inventory/alerts', { params })
  },
  
  resolveAlert(id) {
    return api.post(`/inventory/alerts/${id}/resolve`)
  },
  
  getLowStock() {
    return api.get('/inventory/low-stock')
  },
  
  getStatistics() {
    return api.get('/inventory/statistics')
  }
}
