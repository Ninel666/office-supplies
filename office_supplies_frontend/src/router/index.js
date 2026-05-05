import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '../stores/user'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Login.vue'),
    meta: { guest: true }
  },
  {
    path: '/register',
    name: 'Register',
    component: () => import('../views/Register.vue'),
    meta: { guest: true }
  },
  {
    path: '/forgot-password',
    name: 'ForgotPassword',
    component: () => import('../views/ForgotPassword.vue'),
    meta: { guest: true }
  },
  {
    path: '/reset-password',
    name: 'ResetPassword',
    component: () => import('../views/ResetPassword.vue'),
    meta: { guest: true }
  },
  {
    path: '/',
    component: () => import('../views/Layout.vue'),
    meta: { requiresAuth: true },
    children: [
      { path: '', name: 'Dashboard', component: () => import('../views/Dashboard.vue') },

      // Supplies
      { path: 'supplies', name: 'Supplies', component: () => import('../views/Supplies.vue') },
      { path: 'categories', name: 'Categories', component: () => import('../views/Categories.vue') },
      { path: 'suppliers', name: 'Suppliers', component: () => import('../views/Suppliers.vue') },

      // Procurement requests (all roles)
      { path: 'requests', name: 'Requests', component: () => import('../views/Requests.vue') },
      { path: 'requests/new', name: 'NewRequest', component: () => import('../views/NewRequest.vue') },
      { path: 'requests/:id', name: 'RequestDetail', component: () => import('../views/RequestDetail.vue') },
      { path: 'track-shipment', name: 'TrackShipment', component: () => import('../views/TrackShipment.vue') },
      {
        path: 'procurement-queue',
        name: 'ProcurementQueue',
        component: () => import('../views/ProcurementQueue.vue'),
        meta: { requiresPurchaser: true }
      },
      {
        path: 'receiving-queue',
        name: 'ReceivingQueue',
        component: () => import('../views/ReceivingQueue.vue'),
        meta: { requiresWarehouse: true }
      },

      // Approvals (dept_manager and above)
      {
        path: 'approvals',
        name: 'Approvals',
        component: () => import('../views/Approvals.vue'),
        meta: { requiresManager: true }
      },

      // Inventory (warehouse and above)
      {
        path: 'inventory',
        name: 'Inventory',
        component: () => import('../views/Inventory.vue'),
        meta: { requiresWarehouse: true }
      },
      {
        path: 'inbound-orders',
        name: 'InboundOrders',
        component: () => import('../views/InboundOrders.vue'),
        meta: { requiresWarehouse: true }
      },
      {
        path: 'restock-requests',
        name: 'RestockRequests',
        component: () => import('../views/RestockRequests.vue'),
        meta: { requiresWarehouse: true }
      },
      {
        path: 'restock-approvals',
        name: 'RestockApprovals',
        component: () => import('../views/RestockApprovals.vue'),
        meta: { requiresAdmin: true }
      },
      {
        path: 'restock-queue',
        name: 'RestockQueue',
        component: () => import('../views/RestockQueue.vue'),
        meta: { requiresPurchaser: true }
      },
      {
        path: 'stocktake',
        name: 'Stocktake',
        component: () => import('../views/Stocktake.vue'),
        meta: { requiresWarehouse: true }
      },
      { path: 'alerts', name: 'Alerts', component: () => import('../views/Alerts.vue') },

      // Procurement plans (purchaser and above)
      {
        path: 'plans',
        name: 'ProcurementPlans',
        component: () => import('../views/ProcurementPlans.vue'),
        meta: { requiresPurchaser: true }
      },
      {
        path: 'purchase-orders',
        name: 'PurchaseOrders',
        component: () => import('../views/PurchaseOrders.vue'),
        meta: { requiresPurchaser: true }
      },

      // Reports (purchaser / warehouse / admin)
      {
        path: 'reports',
        name: 'Reports',
        component: () => import('../views/Reports.vue'),
        meta: { requiresWarehouseOrPurchaser: true }
      },

      // Admin only
      {
        path: 'users',
        name: 'Users',
        component: () => import('../views/Users.vue'),
        meta: { requiresAdmin: true }
      },
      {
        path: 'departments',
        name: 'Departments',
        component: () => import('../views/Departments.vue'),
        meta: { requiresAdmin: true }
      },
      {
        path: 'supplier-product-requests',
        name: 'SupplierProductRequests',
        component: () => import('../views/AdminSupplierProductRequests.vue'),
        meta: { requiresAdmin: true }
      },
      {
        path: 'supply-feedback',
        name: 'AdminSupplyFeedback',
        component: () => import('../views/AdminSupplyFeedback.vue'),
        meta: { requiresAdmin: true }
      },
      {
        path: 'supplier-categories',
        name: 'AdminSupplierCategories',
        component: () => import('../views/AdminSupplierCategories.vue'),
        meta: { requiresAdmin: true }
      },
      {
        path: 'audit-logs',
        name: 'AdminAuditLogs',
        component: () => import('../views/AdminAuditLogs.vue'),
        meta: { requiresAdmin: true }
      },

      { path: 'profile', name: 'Profile', component: () => import('../views/Profile.vue') }
      ,
      { path: 'supplier-portal', name: 'SupplierPortal', component: () => import('../views/SupplierPortal.vue') }
      ,
      { path: 'supplier-orders', name: 'SupplierOrders', component: () => import('../views/SupplierOrders.vue') }
      ,
      { path: 'supplier-feedback', name: 'SupplierFeedback', component: () => import('../views/SupplierFeedback.vue') }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  const userStore = useUserStore()

  if (to.meta.requiresAuth && !userStore.isLoggedIn) return next('/login')
  if (to.meta.guest && userStore.isLoggedIn) return next('/')
  if (to.meta.requiresAdmin && !userStore.isAdmin) return next('/')
  if (to.meta.requiresManager && !userStore.isDeptManager) return next('/')
  if (to.meta.requiresWarehouse && !userStore.isWarehouse) return next('/')
  if (to.meta.requiresPurchaser && !userStore.isPurchaser) return next('/')
  if (to.meta.requiresWarehouseOrPurchaser && !userStore.isWarehouse && !userStore.isPurchaser) return next('/')

  next()
})

export default router