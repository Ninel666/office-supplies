import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { authApi } from '../api/auth'

export const useUserStore = defineStore('user', () => {
  // Use sessionStorage so each browser tab/window can stay logged in independently.
  // localStorage is shared across tabs and will cause "account switching" after refresh.
  const storage = sessionStorage
  const token = ref(storage.getItem('token') || '')
  const refreshToken = ref(storage.getItem('refresh_token') || '')
  const user = ref(JSON.parse(storage.getItem('user') || 'null'))

  const isLoggedIn = computed(() => !!token.value)

  const isAdmin = computed(() =>
    user.value?.role === 'admin' || user.value?.role === 'super_admin'
  )
  const isSuperAdmin = computed(() => user.value?.role === 'super_admin')
  const isDeptManager = computed(() =>
    user.value?.role === 'dept_manager' || isAdmin.value
  )
  const isWarehouse = computed(() =>
    user.value?.role === 'warehouse' || isAdmin.value
  )
  const isPurchaser = computed(() =>
    user.value?.role === 'purchaser' || isAdmin.value
  )
  const isSupplier = computed(() =>
    user.value?.role === 'supplier' || isAdmin.value
  )

  // Human-readable role label shown in the UI
  const roleLabel = computed(() => {
    const map = {
      employee: 'Employee',
      dept_manager: 'Dept Manager',
      warehouse: 'Warehouse Staff',
      purchaser: 'Purchaser',
      supplier: 'Supplier',
      admin: 'Admin',
      super_admin: 'Super Admin'
    }
    return map[user.value?.role] || user.value?.role || ''
  })

  async function login(credentials) {
    const res = await authApi.login(credentials)
    if (res.code === 200) {
      token.value = res.data.access_token
      refreshToken.value = res.data.refresh_token
      user.value = res.data.user
      storage.setItem('token', res.data.access_token)
      storage.setItem('refresh_token', res.data.refresh_token)
      storage.setItem('user', JSON.stringify(res.data.user))
    }
    return res
  }

  function logout() {
    token.value = ''
    refreshToken.value = ''
    user.value = null
    storage.removeItem('token')
    storage.removeItem('refresh_token')
    storage.removeItem('user')
  }

  async function fetchProfile() {
    const res = await authApi.getProfile()
    if (res.code === 200) {
      user.value = res.data
      storage.setItem('user', JSON.stringify(res.data))
    }
    return res
  }

  return {
    token, refreshToken, user,
    isLoggedIn, isAdmin, isSuperAdmin,
    isDeptManager, isWarehouse, isPurchaser, isSupplier,
    roleLabel,
    login, logout, fetchProfile
  }
})