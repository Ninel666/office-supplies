import api from './index'

export const supplyApi = {
  // Supplies
  getList(params) {
    return api.get('/supply/list', { params })
  },
  
  getDetail(id) {
    return api.get(`/supply/${id}`)
  },
  
  create(data) {
    return api.post('/supply', data)
  },
  
  update(id, data) {
    return api.put(`/supply/${id}`, data)
  },
  
  delete(id) {
    return api.delete(`/supply/${id}`)
  },

  getQuotes(supplyId) {
    return api.get(`/supply/${supplyId}/quotes`)
  },
  
  // Categories
  getCategories() {
    return api.get('/supply/categories')
  },
  
  createCategory(data) {
    return api.post('/supply/categories', data)
  },
  
  // Suppliers
  getSuppliers(params) {
    return api.get('/supply/suppliers', { params })
  },
  
  createSupplier(data) {
    return api.post('/supply/suppliers', data)
  },
  
  updateSupplier(id, data) {
    return api.put(`/supply/suppliers/${id}`, data)
  },

  // Supplier categories (admin)
  listSupplierCategories() {
    return api.get('/supply/supplier-categories')
  },

  createSupplierCategory(data) {
    return api.post('/supply/supplier-categories', data)
  },

  updateSupplierCategory(id, data) {
    return api.put(`/supply/supplier-categories/${id}`, data)
  },

  supplierMyQuotes(params) {
    return api.get('/supply/supplier/my-quotes', { params })
  },

  supplierUpsertMyQuote(data) {
    return api.post('/supply/supplier/my-quotes', data)
  },

  supplierListProductRequests() {
    return api.get('/supply/supplier/product-requests')
  },

  supplierCreateProductRequest(data) {
    return api.post('/supply/supplier/product-requests', data)
  },

  supplierGetPaymentQr() {
    return api.get('/supply/supplier/payment-qr')
  },

  supplierSetPaymentQr(data) {
    return api.post('/supply/supplier/payment-qr', data)
  },

  supplierListFeedback(params) {
    return api.get('/supply/supplier/feedback', { params })
  },

  listSupplyFeedback(supplyId, params) {
    return api.get(`/supply/${supplyId}/feedback`, { params })
  },

  createSupplyFeedback(supplyId, data) {
    return api.post(`/supply/${supplyId}/feedback`, data)
  }
}
