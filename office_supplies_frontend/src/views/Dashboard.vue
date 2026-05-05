<template>
  <div class="dashboard">
    <div class="page-header">
      <h1>Dashboard</h1>
      <el-tag size="large" :type="roleTagType">{{ userStore.roleLabel }}</el-tag>
    </div>

    <div v-if="loading" class="loading-wrap">
      <el-skeleton :rows="6" animated />
    </div>

    <template v-else>
      <!-- ══════════════ EMPLOYEE ══════════════ -->
      <template v-if="role === 'employee'">
        <el-row :gutter="20" class="stats-row">
          <el-col :span="6" v-for="card in employeeCards" :key="card.label">
            <el-card class="stat-card" shadow="hover">
              <div class="stat-icon" :style="{ background: card.color }">
                <el-icon size="28"><component :is="card.icon" /></el-icon>
              </div>
              <div class="stat-content">
                <div class="stat-value">{{ card.value }}</div>
                <div class="stat-label">{{ card.label }}</div>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <p v-if="(data.unread_notifications ?? 0) > 0" class="unread-hint">
          Unread notifications: {{ data.unread_notifications }}
        </p>

        <el-row :gutter="20">
          <el-col :span="16">
            <el-card>
              <template #header><span>Recent Requests</span></template>
              <el-table :data="data.recent_requests" stripe size="small" empty-text="No requests yet">
                <el-table-column prop="request_no" label="Request No" width="150" />
                <el-table-column prop="purpose" label="Purpose" show-overflow-tooltip />
                <el-table-column prop="status_name" label="Status" width="130">
                  <template #default="{ row }">
                    <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="total_amount" label="Amount" width="110">
                  <template #default="{ row }">¥{{ row.total_amount?.toFixed(2) }}</template>
                </el-table-column>
              </el-table>
            </el-card>
          </el-col>
          <el-col :span="8">
            <el-card>
              <template #header><span>Quick Actions</span></template>
              <div class="quick-actions">
                <el-button type="primary" @click="$router.push('/requests/new')" style="width:100%">
                  <el-icon><Plus /></el-icon> New Request
                </el-button>
                <el-button @click="$router.push('/requests')" style="width:100%;margin-left:0;margin-top:10px">
                  <el-icon><Document /></el-icon> My Requests
                </el-button>
                <el-button @click="$router.push('/track-shipment')" style="width:100%;margin-left:0;margin-top:10px">
                  Track shipment
                </el-button>
                <el-button @click="$router.push('/supplies')" style="width:100%;margin-left:0;margin-top:10px">
                  <el-icon><Search /></el-icon> Browse Supplies
                </el-button>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </template>

      <!-- ══════════════ DEPT MANAGER ══════════════ -->
      <template v-else-if="role === 'dept_manager'">
        <el-row :gutter="20" class="stats-row">
          <el-col :span="8" v-for="card in managerCards" :key="card.label">
            <el-card class="stat-card" shadow="hover">
              <div class="stat-icon" :style="{ background: card.color }">
                <el-icon size="28"><component :is="card.icon" /></el-icon>
              </div>
              <div class="stat-content">
                <div class="stat-value">{{ card.value }}</div>
                <div class="stat-label">{{ card.label }}</div>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="16">
            <el-card>
              <template #header><span>Department Requests</span></template>
              <el-table :data="data.recent_requests" stripe size="small" empty-text="No requests">
                <el-table-column prop="request_no" label="Request No" width="150" />
                <el-table-column prop="requester_name" label="Requester" width="120" />
                <el-table-column prop="purpose" label="Purpose" show-overflow-tooltip />
                <el-table-column prop="status_name" label="Status" width="130">
                  <template #default="{ row }">
                    <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="Action" width="90">
                  <template #default="{ row }">
                    <el-button size="small" @click="$router.push(`/requests/${row.id}`)">View</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-card>
          </el-col>
          <el-col :span="8">
            <el-card>
              <template #header><span>Quick Actions</span></template>
              <div class="quick-actions">
                <el-button type="warning" @click="$router.push('/approvals')" style="width:100%">
                  <el-icon><Check /></el-icon> Review Approvals
                </el-button>
                <el-button @click="$router.push('/requests')" style="width:100%;margin-left:0;margin-top:10px">
                  <el-icon><Document /></el-icon> All Dept Requests
                </el-button>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </template>

      <!-- ══════════════ WAREHOUSE ══════════════ -->
      <template v-else-if="role === 'warehouse'">
        <el-row :gutter="20" class="stats-row">
          <el-col :xs="12" :sm="12" :md="8" :lg="6" v-for="card in warehouseCards" :key="card.label">
            <el-card class="stat-card" shadow="hover">
              <div class="stat-icon" :style="{ background: card.color }">
                <el-icon size="28"><component :is="card.icon" /></el-icon>
              </div>
              <div class="stat-content">
                <div class="stat-value">{{ card.value }}</div>
                <div class="stat-label">{{ card.label }}</div>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="14">
            <el-card>
              <template #header><span>Recent Transactions</span></template>
              <el-table :data="data.recent_transactions" stripe size="small">
                <el-table-column prop="supply_name" label="Supply" show-overflow-tooltip />
                <el-table-column prop="type_name" label="Type" width="90">
                  <template #default="{ row }">
                    <el-tag :type="row.transaction_type === 'in' ? 'success' : 'danger'" size="small">
                      {{ row.type_name }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="quantity" label="Qty" width="70" />
                <el-table-column prop="after_quantity" label="After" width="70" />
                <el-table-column prop="operator_name" label="Operator" width="100" />
              </el-table>
            </el-card>
          </el-col>
          <el-col :span="10">
            <el-card>
              <template #header><span>Low Stock Items</span></template>
              <el-table :data="data.low_stock_list" stripe size="small" empty-text="No items at or below minimum">
                <el-table-column prop="name" label="Supply" show-overflow-tooltip />
                <el-table-column prop="stock_quantity" label="Stock" width="70">
                  <template #default="{ row }">
                    <span style="color:#F56C6C;font-weight:bold">{{ row.stock_quantity }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="min_stock_level" label="Min" width="60" />
              </el-table>
              <div style="margin-top:12px;display:flex;flex-wrap:wrap;gap:8px">
                <el-button type="primary" size="small" @click="$router.push('/inventory')">Stock In</el-button>
                <el-button type="warning" size="small" @click="$router.push('/receiving-queue')">Receiving & issue</el-button>
                <el-button size="small" @click="$router.push('/stocktake')">Stocktake</el-button>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <el-row :gutter="20" style="margin-top:20px">
          <el-col :span="24">
            <el-card>
              <template #header><span>Today Overview</span></template>
              <div ref="warehouseChartRef" style="width:100%;height:300px" />
            </el-card>
          </el-col>
        </el-row>
      </template>

      <!-- ══════════════ PURCHASER ══════════════ -->
      <template v-else-if="role === 'purchaser'">
        <el-row :gutter="20" class="stats-row">
          <el-col :xs="12" :sm="12" :md="8" :lg="6" v-for="card in purchaserCards" :key="card.label">
            <el-card class="stat-card" shadow="hover">
              <div class="stat-icon" :style="{ background: card.color }">
                <el-icon size="28"><component :is="card.icon" /></el-icon>
              </div>
              <div class="stat-content">
                <div class="stat-value">{{ card.value }}</div>
                <div class="stat-label">{{ card.label }}</div>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="14">
            <el-card>
              <template #header><span>Recent Procurement Plans</span></template>
              <el-table :data="data.recent_plans" stripe size="small" empty-text="No plans yet">
                <el-table-column prop="plan_no" label="Plan No" width="150" />
                <el-table-column prop="title" label="Title" show-overflow-tooltip />
                <el-table-column prop="status_name" label="Status" width="130">
                  <template #default="{ row }">
                    <el-tag :type="planStatusType(row.status)" size="small">{{ row.status_name }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="total_amount" label="Amount" width="110">
                  <template #default="{ row }">¥{{ row.total_amount?.toFixed(2) }}</template>
                </el-table-column>
              </el-table>
            </el-card>
          </el-col>
          <el-col :span="10">
            <el-card>
              <template #header><span>Low Stock — Action Required</span></template>
              <el-table :data="data.low_stock_list" stripe size="small" empty-text="No items at or below minimum">
                <el-table-column prop="name" label="Supply" show-overflow-tooltip />
                <el-table-column prop="stock_quantity" label="Stock" width="70">
                  <template #default="{ row }">
                    <span style="color:#F56C6C;font-weight:bold">{{ row.stock_quantity }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="min_stock_level" label="Min" width="60" />
              </el-table>
              <div style="margin-top:12px;display:flex;flex-wrap:wrap;gap:8px">
                <el-button type="primary" size="small" @click="$router.push('/plans')">
                  Create Plan
                </el-button>
                <el-button size="small" @click="$router.push('/alerts')">Stock alerts</el-button>
                <el-button size="small" @click="$router.push('/procurement-queue')">Legacy in-transit PRs</el-button>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <el-row :gutter="20" style="margin-top:20px">
          <el-col :span="24">
            <el-card>
              <template #header><span>Plan Status Overview</span></template>
              <div ref="purchaserChartRef" style="width:100%;height:300px" />
            </el-card>
          </el-col>
        </el-row>
      </template>

      <!-- ══════════════ ADMIN / SUPER ADMIN ══════════════ -->
      <template v-else>
        <el-row :gutter="20" class="stats-row">
          <el-col :xs="12" :sm="12" :md="8" :lg="6" v-for="card in adminCards" :key="card.label">
            <el-card class="stat-card" shadow="hover">
              <div class="stat-icon" :style="{ background: card.color }">
                <el-icon size="28"><component :is="card.icon" /></el-icon>
              </div>
              <div class="stat-content">
                <div class="stat-value">{{ card.value }}</div>
                <div class="stat-label">{{ card.label }}</div>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <el-row :gutter="20">
          <el-col :span="14">
            <el-card class="admin-low-stock-card">
              <template #header>
                <span>Low Stock Items</span>
                <span class="card-hint">
                  Shown when current stock ≤ minimum stock level (editable per item under Supplies).
                </span>
              </template>
              <el-table :data="data.low_stock_list" stripe size="small" empty-text="No items at or below minimum">
                <el-table-column prop="name" label="Supply" show-overflow-tooltip />
                <el-table-column prop="stock_quantity" label="Stock" width="90">
                  <template #default="{ row }">
                    <span style="color:#F56C6C;font-weight:bold">{{ row.stock_quantity }}</span>
                  </template>
                </el-table-column>
                <el-table-column prop="min_stock_level" label="Min level" width="100" />
              </el-table>
              <div style="margin-top:12px;display:flex;gap:8px">
                <el-button type="primary" size="small" @click="$router.push('/supplies')">Manage Supplies</el-button>
                <el-button size="small" @click="$router.push('/alerts')">View Alerts</el-button>
              </div>
            </el-card>
          </el-col>
          <el-col :span="10">
            <el-card>
              <template #header><span>Recent Activity</span></template>
              <el-timeline>
                <el-timeline-item
                  v-for="n in (data.recent_notifications || [])"
                  :key="n.id"
                  :timestamp="formatDate(n.created_at)"
                  :type="n.type === 'stock_alert' ? 'danger' : (n.type === 'approval' ? 'success' : 'info')"
                >
                  <div style="font-weight:600">{{ n.title }}</div>
                  <div style="color:#666">{{ n.content }}</div>
                </el-timeline-item>
              </el-timeline>
              <el-empty
                v-if="!(data.recent_notifications || []).length"
                description="No recent activity"
              />
            </el-card>
          </el-col>
        </el-row>

        <el-row :gutter="20" style="margin-top:20px">
          <el-col :span="12">
            <el-card>
              <template #header><span>Recent Requests</span></template>
              <el-table :data="data.recent_requests" stripe size="small" empty-text="No requests yet">
                <el-table-column prop="request_no" label="Request No" width="150" />
                <el-table-column prop="requester_name" label="Requester" width="120" />
                <el-table-column prop="status_name" label="Status" width="130">
                  <template #default="{ row }">
                    <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="total_amount" label="Amount" width="110">
                  <template #default="{ row }">¥{{ Number(row.total_amount ?? 0).toFixed(2) }}</template>
                </el-table-column>
                <el-table-column label="Action" width="90">
                  <template #default="{ row }">
                    <el-button size="small" @click="$router.push(`/requests/${row.id}`)">View</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-card>
          </el-col>
          <el-col :span="12">
            <el-card>
              <template #header><span>Recent Stock Transactions</span></template>
              <el-table :data="data.recent_transactions" stripe size="small" empty-text="No transactions yet">
                <el-table-column prop="supply_name" label="Supply" show-overflow-tooltip />
                <el-table-column prop="type_name" label="Type" width="90">
                  <template #default="{ row }">
                    <el-tag :type="row.transaction_type === 'in' ? 'success' : 'danger'" size="small">{{ row.type_name }}</el-tag>
                  </template>
                </el-table-column>
                <el-table-column prop="quantity" label="Qty" width="70" />
                <el-table-column prop="after_quantity" label="After" width="80" />
                <el-table-column prop="created_at" label="Time" width="160">
                  <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
                </el-table-column>
              </el-table>
            </el-card>
          </el-col>
        </el-row>

        <el-row :gutter="20" style="margin-top:20px">
          <el-col :span="12">
            <el-card>
              <template #header><span>Role Distribution</span></template>
              <el-table :data="data.users?.distribution" stripe size="small">
                <el-table-column prop="role" label="Role" />
                <el-table-column prop="count" label="Count" width="80" />
              </el-table>
            </el-card>
          </el-col>
          <el-col :span="12">
            <el-card>
              <template #header><span>Quick Actions</span></template>
              <div class="quick-actions">
                <el-button @click="$router.push('/users')" style="width:100%">Manage Users</el-button>
                <el-button @click="$router.push('/departments')" style="width:100%;margin-left:0;margin-top:10px">
                  Manage Departments
                </el-button>
                <el-button type="primary" @click="$router.push('/reports')" style="width:100%;margin-left:0;margin-top:10px">
                  View Reports
                </el-button>
              </div>
            </el-card>
          </el-col>
        </el-row>
      </template>
    </template>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick, onBeforeUnmount } from 'vue'
import { adminApi } from '../api/admin'
import { useUserStore } from '../stores/user'
import {
  Box, Warning, Document, Bell, Plus, Search, Check,
  User, Operation, Tickets, TrendCharts, Setting
} from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const userStore = useUserStore()
const loading = ref(true)
const data = ref({})
const role = computed(() => userStore.user?.role)

const purchaserChartRef = ref(null)
const warehouseChartRef = ref(null)
let purchaserChart
let warehouseChart

// ── Role-specific stat cards ───────────────────────────────
const employeeCards = computed(() => [
  { label: 'Total Requests', value: data.value.my_requests?.total ?? 0, color: '#409EFF', icon: Document },
  { label: 'Pending approval', value: data.value.my_requests?.pending ?? 0, color: '#E6A23C', icon: Warning },
  { label: 'In fulfillment', value: data.value.my_requests?.in_fulfillment ?? 0, color: '#409EFF', icon: Tickets },
  { label: 'Delivered', value: data.value.my_requests?.delivered ?? 0, color: '#67C23A', icon: Check }
])

const managerCards = computed(() => [
  { label: 'Dept Total Requests', value: data.value.dept_requests?.total ?? 0, color: '#409EFF', icon: Document },
  { label: 'Pending My Approval', value: data.value.dept_requests?.pending_my_approval ?? 0, color: '#F56C6C', icon: Warning },
  { label: 'Completed', value: data.value.dept_requests?.completed ?? 0, color: '#67C23A', icon: Check }
])

const warehouseCards = computed(() => [
  { label: 'Total Supplies', value: data.value.inventory?.total_supplies ?? 0, color: '#409EFF', icon: Box },
  { label: 'Low Stock', value: data.value.inventory?.low_stock ?? 0, color: '#E6A23C', icon: Warning },
  { label: 'Out of Stock', value: data.value.inventory?.out_of_stock ?? 0, color: '#F56C6C', icon: Bell },
  { label: "Today's Stock-In", value: data.value.today_transactions?.in ?? 0, color: '#67C23A', icon: Operation },
  { label: 'Awaiting stock issue', value: data.value.awaiting_warehouse_issue ?? 0, color: '#409EFF', icon: Document },
  {
    label: 'Legacy PR (receive/issue)',
    value: (data.value.pending_goods_receipt ?? 0) + (data.value.pending_issue_to_dept ?? 0),
    color: '#909399',
    icon: Document
  }
])

const purchaserCards = computed(() => [
  { label: 'Draft Plans', value: data.value.plans?.draft ?? 0, color: '#909399', icon: Tickets },
  { label: 'Ordered', value: data.value.plans?.ordered ?? 0, color: '#409EFF', icon: Document },
  { label: 'Low Stock Items', value: data.value.low_stock_count ?? 0, color: '#E6A23C', icon: Warning },
  { label: 'Awaiting approval', value: data.value.pending_approval_requests ?? 0, color: '#F56C6C', icon: Check },
  { label: 'Legacy in-transit PRs', value: data.value.awaiting_procurement ?? 0, color: '#909399', icon: Operation }
])

const adminCards = computed(() => [
  { label: 'Total Users', value: data.value.users?.total ?? 0, color: '#409EFF', icon: User },
  { label: 'Total Supplies', value: data.value.supplies?.total ?? 0, color: '#67C23A', icon: Box },
  { label: 'Pending approval', value: data.value.requests?.pending ?? 0, color: '#E6A23C', icon: Document },
  { label: 'In fulfillment', value: data.value.requests?.in_fulfillment ?? 0, color: '#909399', icon: Operation },
  { label: 'Closed PRs', value: data.value.requests?.completed ?? 0, color: '#67C23A', icon: Check },
  { label: 'Unresolved Alerts', value: data.value.alerts?.unresolved ?? 0, color: '#F56C6C', icon: Bell }
])

// ── Helpers ────────────────────────────────────────────────
const roleTagType = computed(() => {
  const map = { employee: 'info', dept_manager: 'warning', warehouse: 'success', purchaser: '', admin: 'danger', super_admin: 'danger' }
  return map[role.value] || 'info'
})

function statusTagType(status) {
  if (status === -1) return 'danger'
  if (status === 0) return 'info'
  if (status === 30 || status === 90) return 'success'
  if (status === 40) return 'primary'
  if (status === 50) return 'warning'
  if (status === 70) return 'success'
  return 'warning'
}

function planStatusType(status) {
  const map = { draft: 'info', ordered: 'warning', partial: '', completed: 'success', cancelled: 'danger' }
  return map[status] || 'info'
}

function formatDate(dateStr) {
  return dateStr ? new Date(dateStr).toLocaleString() : ''
}

function renderPurchaserChart() {
  if (!purchaserChartRef.value) return
  if (!purchaserChart) purchaserChart = echarts.init(purchaserChartRef.value)
  const p = data.value.plans || {}
  const series = [
    { name: 'Draft', v: Number(p.draft ?? 0) },
    { name: 'Ordered', v: Number(p.ordered ?? 0) },
    { name: 'Partial', v: Number(p.partial ?? 0) },
    { name: 'Completed', v: Number(p.completed ?? 0) },
    { name: 'Cancelled', v: Number(p.cancelled ?? 0) }
  ]
  purchaserChart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 20, top: 30, bottom: 30 },
    xAxis: { type: 'category', data: series.map(x => x.name) },
    yAxis: { type: 'value' },
    series: [{ type: 'bar', data: series.map(x => x.v), itemStyle: { color: '#409EFF' } }]
  })
}

function renderWarehouseChart() {
  if (!warehouseChartRef.value) return
  if (!warehouseChart) warehouseChart = echarts.init(warehouseChartRef.value)
  const t = data.value.today_transactions || {}
  const series = [
    { name: 'Stock-In', v: Number(t.in ?? 0) },
    { name: 'Stock-Out', v: Number(t.out ?? 0) },
    { name: 'Low Stock', v: Number(data.value.inventory?.low_stock ?? 0) },
    { name: 'Out of Stock', v: Number(data.value.inventory?.out_of_stock ?? 0) }
  ]
  warehouseChart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 20, top: 30, bottom: 30 },
    xAxis: { type: 'category', data: series.map(x => x.name) },
    yAxis: { type: 'value' },
    series: [{ type: 'bar', data: series.map(x => x.v), itemStyle: { color: '#67C23A' } }]
  })
}

function handleResize() {
  try {
    purchaserChart?.resize()
    warehouseChart?.resize()
  } catch {
    // ignore
  }
}

// ── Data fetch ─────────────────────────────────────────────
onMounted(async () => {
  try {
    const res = await adminApi.getDashboard()
    if (res.code === 200) data.value = res.data
  } catch (e) {
    console.error('Failed to load dashboard:', e)
  } finally {
    loading.value = false
  }

  await nextTick()
  if (role.value === 'purchaser') renderPurchaserChart()
  if (role.value === 'warehouse') renderWarehouseChart()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  try { purchaserChart?.dispose() } catch {}
  try { warehouseChart?.dispose() } catch {}
  purchaserChart = undefined
  warehouseChart = undefined
})
</script>

<style scoped>
.page-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 20px;
}
.page-header h1 { margin: 0; color: #333; }

.unread-hint { color: #606266; font-size: 13px; margin: -8px 0 16px 0; }

.stats-row { margin-bottom: 20px; }

.stat-card :deep(.el-card__body) {
  display: flex;
  align-items: center;
  padding: 16px;
}

.stat-icon {
  width: 48px;
  height: 48px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: white;
  margin-right: 12px;
  flex-shrink: 0;
}

.stat-content { flex: 1; }
.stat-value { font-size: 28px; font-weight: bold; color: #333; line-height: 1; }
.stat-label { color: #666; font-size: 13px; margin-top: 6px; line-height: 1.2; }

.quick-actions { display: flex; flex-direction: column; }

.loading-wrap { padding: 40px; }

.card-hint {
  color: #909399;
  font-size: 12px;
  margin-left: 12px;
  font-weight: normal;
}
.admin-low-stock-card { margin-bottom: 0; }
</style>