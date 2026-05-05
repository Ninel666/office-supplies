import api from './index'

export const reportsApi = {
  getDepartmentCost(params) {
    return api.get('/reports/department-cost', { params })
  },
  getProcurementTrend(params) {
    return api.get('/reports/procurement-trend', { params })
  },
  getInventoryTurnover() {
    return api.get('/reports/inventory-turnover')
  },
  getCategoryDistribution() {
    return api.get('/reports/category-distribution')
  },
  getRequestStatusDistribution() {
    return api.get('/reports/request-status-distribution')
  },
  getStockFlow(params) {
    return api.get('/reports/stock-flow', { params })
  },
  getSupplierRanking(params) {
    return api.get('/reports/supplier-ranking', { params })
  }
}