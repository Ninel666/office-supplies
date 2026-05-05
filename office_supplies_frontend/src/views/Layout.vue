<template>
  <el-container class="layout-container">
    <!-- Sidebar -->
    <el-aside width="220px" class="sidebar">
      <div class="logo">
        <h2>📦 OSMS</h2>
      </div>

      <el-menu
        :default-active="activeMenu"
        router
        background-color="#304156"
        text-color="#bfcbd9"
        active-text-color="#409EFF"
      >
        <!-- Dashboard - internal roles -->
        <el-menu-item v-if="userStore.user?.role !== 'supplier'" index="/">
          <el-icon><DataBoard /></el-icon>
          <span>Dashboard</span>
        </el-menu-item>

        <!-- Supplies -->
        <el-sub-menu v-if="(userStore.isWarehouse || userStore.isPurchaser || userStore.isAdmin) && userStore.user?.role !== 'supplier'" index="supplies">
          <template #title>
            <el-icon><Box /></el-icon>
            <span>Supplies</span>
          </template>
          <el-menu-item index="/supplies">Supply List</el-menu-item>
          <!-- Admin maintains master data -->
          <el-menu-item v-if="userStore.isAdmin" index="/categories">Categories</el-menu-item>
          <el-menu-item v-if="userStore.isAdmin" index="/suppliers">Suppliers</el-menu-item>
        </el-sub-menu>

        <!-- Employee / manager procurement requests -->
        <el-sub-menu v-if="(userStore.user?.role === 'employee' || userStore.isDeptManager) && userStore.user?.role !== 'supplier'" index="procurement">
          <template #title>
            <el-icon><Document /></el-icon>
            <span>Procurement</span>
          </template>
          <el-menu-item index="/requests">{{ requestsListLabel }}</el-menu-item>
          <el-menu-item index="/requests/new">New Request</el-menu-item>
          <el-menu-item v-if="userStore.isDeptManager" index="/approvals">
            Pending Approvals
          </el-menu-item>
        </el-sub-menu>

        <!-- Purchaser -->
        <el-sub-menu v-if="userStore.isPurchaser && userStore.user?.role !== 'supplier'" index="purchasing">
          <template #title>
            <el-icon><Tickets /></el-icon>
            <span>Purchasing</span>
          </template>
          <el-menu-item index="/restock-queue">Restock Queue</el-menu-item>
          <el-menu-item index="/plans">Procurement Plans</el-menu-item>
          <el-menu-item index="/purchase-orders">Purchase Orders</el-menu-item>
          <el-menu-item index="/suppliers">Suppliers</el-menu-item>
        </el-sub-menu>

        <!-- Procurement plans - legacy single items (kept for compatibility) -->
        <el-menu-item v-if="false" index="/plans">
          <el-icon><Tickets /></el-icon>
          <span>Procurement Plans</span>
        </el-menu-item>

        <!-- Inventory - warehouse and above -->
        <el-sub-menu v-if="userStore.isWarehouse && userStore.user?.role !== 'supplier'" index="inventory">
          <template #title>
            <el-icon><Operation /></el-icon>
            <span>Inventory</span>
          </template>
          <el-menu-item index="/inventory">Stock In / Out</el-menu-item>
          <el-menu-item index="/receiving-queue">Employee requests (warehouse)</el-menu-item>
          <el-menu-item index="/restock-requests">Restock Requests (warehouse)</el-menu-item>
          <el-menu-item index="/inbound-orders">Inbound Orders</el-menu-item>
          <el-menu-item index="/stocktake">Stocktake</el-menu-item>
          <el-menu-item index="/alerts">Stock Alerts</el-menu-item>
        </el-sub-menu>

        <!-- Alerts for purchaser/admin (not for employee/dept_manager) -->
        <el-menu-item
          v-if="!userStore.isWarehouse && (userStore.isPurchaser || userStore.isAdmin)"
          index="/alerts"
        >
          <el-icon><Bell /></el-icon>
          <span>Stock Alerts</span>
        </el-menu-item>

        <!-- Reports - warehouse, purchaser, admin -->
        <el-menu-item
          v-if="(userStore.isWarehouse || userStore.isPurchaser || userStore.isAdmin) && userStore.user?.role !== 'supplier'"
          index="/reports"
        >
          <el-icon><TrendCharts /></el-icon>
          <span>Reports</span>
        </el-menu-item>

        <!-- Admin section -->
        <el-sub-menu v-if="userStore.isAdmin" index="admin">
          <template #title>
            <el-icon><Setting /></el-icon>
            <span>Admin</span>
          </template>
          <el-menu-item index="/users">Users</el-menu-item>
          <el-menu-item index="/departments">Departments</el-menu-item>
          <el-menu-item index="/supplier-product-requests">Supplier Requests</el-menu-item>
          <el-menu-item index="/restock-approvals">Restock Approvals</el-menu-item>
          <el-menu-item index="/supplier-categories">Supplier Categories</el-menu-item>
          <el-menu-item index="/supply-feedback">Product Feedback</el-menu-item>
          <el-menu-item index="/audit-logs">Audit Logs</el-menu-item>
          <el-menu-item index="/reports">Reports</el-menu-item>
        </el-sub-menu>

        <!-- Supplier section -->
        <el-sub-menu v-if="userStore.user?.role === 'supplier'" index="supplier">
          <template #title>
            <el-icon><Setting /></el-icon>
            <span>Supplier</span>
          </template>
          <el-menu-item index="/supplier-portal">Supplier Portal</el-menu-item>
          <el-menu-item index="/supplier-orders">Orders</el-menu-item>
          <el-menu-item index="/supplier-feedback">Product Feedback</el-menu-item>
        </el-sub-menu>
      </el-menu>
    </el-aside>

    <!-- Main Content -->
    <el-container>
      <!-- Header -->
      <el-header class="header">
        <div class="header-left">
          <el-breadcrumb separator="/">
            <el-breadcrumb-item :to="{ path: '/' }">Home</el-breadcrumb-item>
            <el-breadcrumb-item>{{ currentPageTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
        </div>

        <div class="header-right">
          <!-- Notification bell with badge -->
          <el-popover
            placement="bottom-end"
            :width="360"
            trigger="click"
            @show="loadNotifications"
          >
            <template #reference>
              <el-badge :value="unreadCount" :hidden="unreadCount === 0" class="notif-badge">
                <el-button circle text>
                  <el-icon size="20"><Bell /></el-icon>
                </el-button>
              </el-badge>
            </template>

            <!-- Notification dropdown panel -->
            <div class="notif-panel">
              <div class="notif-header">
                <span class="notif-title">Notifications</span>
                <el-button text size="small" @click="markAllRead">Mark all read</el-button>
              </div>
              <el-scrollbar max-height="320px">
                <div v-if="notifications.length === 0" class="notif-empty">
                  No new notifications
                </div>
                <div
                  v-for="n in notifications"
                  :key="n.id"
                  class="notif-item"
                  :class="{ unread: !n.is_read }"
                  @click="readNotification(n)"
                >
                  <el-tag size="small" :type="notifTagType(n.type)" class="notif-tag">
                    {{ n.type_name }}
                  </el-tag>
                  <div class="notif-body">
                    <div class="notif-item-title">{{ n.title }}</div>
                    <div class="notif-item-content">{{ n.content }}</div>
                    <div class="notif-time">{{ formatTime(n.created_at) }}</div>
                  </div>
                </div>
              </el-scrollbar>
            </div>
          </el-popover>

          <!-- User dropdown -->
          <el-dropdown @command="handleCommand" class="user-dropdown">
            <span class="user-info">
              <el-avatar :size="32" icon="User" />
              <span class="username">{{ userStore.user?.real_name }}</span>
              <el-tag size="small" type="info" class="role-tag">
                {{ userStore.roleLabel }}
              </el-tag>
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item command="profile">Profile</el-dropdown-item>
                <el-dropdown-item divided command="logout">Logout</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>

      <!-- Content -->
      <el-main class="main-content">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useUserStore } from '../stores/user'
import { notificationApi } from '../api/notification'
import {
  DataBoard, Box, Document, Operation, Setting,
  ArrowDown, Bell, Tickets, TrendCharts
} from '@element-plus/icons-vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const requestsListLabel = computed(() =>
  userStore.user?.role === 'employee' ? 'My Requests' : 'Requests'
)

const activeMenu = computed(() => route.path)
const currentPageTitle = computed(() => route.name || 'Page')

// ── Notifications ──────────────────────────────────────────
const unreadCount = ref(0)
const notifications = ref([])
let unreadPollTimer = null

async function fetchUnreadCount() {
  try {
    const res = await notificationApi.getUnreadCount()
    if (res.code === 200) unreadCount.value = res.data.count
  } catch {}
}

async function loadNotifications() {
  try {
    const res = await notificationApi.getList({ per_page: 10 })
    if (res.code === 200) notifications.value = res.data.list
  } catch {}
}

async function readNotification(n) {
  if (!n.is_read) {
    await notificationApi.markRead(n.id)
    n.is_read = true
    unreadCount.value = Math.max(0, unreadCount.value - 1)
  }
}

async function markAllRead() {
  await notificationApi.markAllRead()
  notifications.value.forEach(n => (n.is_read = true))
  unreadCount.value = 0
}

function notifTagType(type) {
  const map = { approval: 'success', stock_alert: 'danger', procurement: 'warning', system: 'info' }
  return map[type] || 'info'
}

function formatTime(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleString('en-US', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

// Poll unread count every 60 seconds
onMounted(() => {
  fetchUnreadCount()
  unreadPollTimer = setInterval(fetchUnreadCount, 60000)
})

onBeforeUnmount(() => {
  if (unreadPollTimer) clearInterval(unreadPollTimer)
  unreadPollTimer = null
})

// ── User menu ──────────────────────────────────────────────
function handleCommand(command) {
  if (command === 'logout') {
    userStore.logout()
    router.push('/login')
  } else if (command === 'profile') {
    router.push('/profile')
  }
}
</script>

<style scoped>
.layout-container { height: 100vh; }

.sidebar {
  background-color: #304156;
  overflow-y: auto;
}

.logo {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: #263445;
}
.logo h2 { color: white; font-size: 20px; margin: 0; }

.el-menu { border-right: none; }

.header {
  background: white;
  display: flex;
  justify-content: space-between;
  align-items: center;
  box-shadow: 0 1px 4px rgba(0,0,0,0.1);
  padding: 0 20px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.notif-badge { cursor: pointer; }

.user-dropdown { cursor: pointer; }

.user-info {
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
}
.username { color: #333; }
.role-tag { margin-left: 2px; }

.main-content {
  background-color: #f5f7fa;
  padding: 20px;
}

/* Notification panel */
.notif-panel { padding: 0; }

.notif-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 10px 14px;
  border-bottom: 1px solid #eee;
}
.notif-title { font-weight: 600; font-size: 14px; }

.notif-empty {
  text-align: center;
  color: #999;
  padding: 30px 0;
  font-size: 13px;
}

.notif-item {
  display: flex;
  gap: 10px;
  padding: 10px 14px;
  border-bottom: 1px solid #f5f5f5;
  cursor: pointer;
  transition: background 0.15s;
}
.notif-item:hover { background: #f9f9f9; }
.notif-item.unread { background: #f0f7ff; }

.notif-tag { flex-shrink: 0; margin-top: 2px; }

.notif-body { flex: 1; min-width: 0; }
.notif-item-title { font-size: 13px; font-weight: 500; color: #333; }
.notif-item-content {
  font-size: 12px;
  color: #666;
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.notif-time { font-size: 11px; color: #aaa; margin-top: 4px; }
</style>