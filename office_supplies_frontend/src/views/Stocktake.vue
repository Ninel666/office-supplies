<template>
  <div class="stocktake-page">
    <div class="page-header">
      <h1>Stocktake</h1>
      <el-button type="primary" @click="createStocktake">
        <el-icon><Plus /></el-icon> New Stocktake
      </el-button>
    </div>

    <el-card>
      <el-table :data="orders" stripe v-loading="loading">
        <el-table-column prop="order_no" label="Order No" width="160" />
        <el-table-column prop="operator_name" label="Operator" width="130" />
        <el-table-column prop="status" label="Status" width="120">
          <template #default="{ row }">
            <el-tag :type="row.status === 'completed' ? 'success' : 'warning'" size="small">
              {{ row.status === 'completed' ? 'Completed' : 'In Progress' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="remarks" label="Remarks" show-overflow-tooltip />
        <el-table-column prop="created_at" label="Created" width="140">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column prop="completed_at" label="Completed" width="140">
          <template #default="{ row }">{{ row.completed_at ? formatDate(row.completed_at) : '—' }}</template>
        </el-table-column>
        <el-table-column label="Actions" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="viewOrder(row)">View</el-button>
            <el-button
              v-if="row.status === 'in_progress'"
              size="small" type="primary"
              @click="openCountDialog(row)"
            >Record Counts</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="pagination.page"
        :total="pagination.total"
        layout="total, prev, pager, next"
        @current-change="fetchOrders"
        class="pagination"
      />
    </el-card>

    <!-- Count Entry Dialog -->
    <el-dialog v-model="countDialog" title="Record Physical Counts" width="760px">
      <p style="color:#666;margin-bottom:12px">
        Enter the actual physical count for each item. Discrepancies will generate adjustment records.
      </p>
      <el-table :data="countItems" stripe size="small" max-height="400">
        <el-table-column prop="supply_name" label="Supply" show-overflow-tooltip />
        <el-table-column prop="book_quantity" label="Book Qty" width="100" />
        <el-table-column label="Actual Qty" width="130">
          <template #default="{ row }">
            <el-input-number v-model="row.actual_quantity" :min="0" size="small" style="width:110px" />
          </template>
        </el-table-column>
        <el-table-column label="Difference" width="100">
          <template #default="{ row }">
            <span v-if="row.actual_quantity !== null" :style="diffColor(row.actual_quantity - row.book_quantity)">
              {{ diffLabel(row.actual_quantity - row.book_quantity) }}
            </span>
            <span v-else style="color:#ccc">—</span>
          </template>
        </el-table-column>
        <el-table-column label="Remarks" min-width="140">
          <template #default="{ row }">
            <el-input v-model="row.remarks" size="small" placeholder="Optional" />
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <el-button @click="countDialog = false">Cancel</el-button>
        <el-button @click="saveCounts" :loading="submitting">Save Progress</el-button>
        <el-button type="primary" @click="completeCounts" :loading="submitting">Submit & Adjust Stock</el-button>
      </template>
    </el-dialog>

    <!-- View Detail Drawer -->
    <el-drawer v-model="detailDrawer" title="Stocktake Detail" size="560px">
      <template v-if="selectedOrder">
        <el-descriptions :column="2" border style="margin-bottom:16px">
          <el-descriptions-item label="Order No">{{ selectedOrder.order_no }}</el-descriptions-item>
          <el-descriptions-item label="Status">
            <el-tag :type="selectedOrder.status === 'completed' ? 'success' : 'warning'" size="small">
              {{ selectedOrder.status === 'completed' ? 'Completed' : 'In Progress' }}
            </el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="Operator">{{ selectedOrder.operator_name }}</el-descriptions-item>
          <el-descriptions-item label="Completed At">{{ selectedOrder.completed_at ? formatDate(selectedOrder.completed_at) : 'N/A' }}</el-descriptions-item>
        </el-descriptions>
        <el-table :data="selectedOrder.items" stripe size="small">
          <el-table-column prop="supply_name" label="Supply" show-overflow-tooltip />
          <el-table-column prop="book_quantity" label="Book" width="80" />
          <el-table-column prop="actual_quantity" label="Actual" width="80">
            <template #default="{ row }">{{ row.actual_quantity ?? '—' }}</template>
          </el-table-column>
          <el-table-column prop="difference" label="Diff" width="80">
            <template #default="{ row }">
              <span v-if="row.difference !== null" :style="diffColor(row.difference)">
                {{ diffLabel(row.difference) }}
              </span>
              <span v-else style="color:#ccc">—</span>
            </template>
          </el-table-column>
          <el-table-column prop="remarks" label="Remarks" show-overflow-tooltip />
        </el-table>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { stocktakeApi } from '../api/stocktake'
import { Plus } from '@element-plus/icons-vue'

const loading = ref(false)
const submitting = ref(false)
const orders = ref([])
const pagination = ref({ page: 1, per_page: 20, total: 0 })

const countDialog = ref(false)
const detailDrawer = ref(false)
const countItems = ref([])
const selectedOrder = ref(null)
const activeOrderId = ref(null)

async function fetchOrders() {
  loading.value = true
  try {
    const res = await stocktakeApi.getList({ page: pagination.value.page, per_page: pagination.value.per_page })
    if (res.code === 200) {
      orders.value = res.data.list
      pagination.value.total = res.data.total
    }
  } finally { loading.value = false }
}

async function createStocktake() {
  try {
    await ElMessageBox.confirm('Create a full stocktake for all active supplies?', 'Confirm', { type: 'warning' })
    const res = await stocktakeApi.create({})
    if (res.code === 200) {
      ElMessage.success('Stocktake created')
      fetchOrders()
    }
  } catch {}
}

async function openCountDialog(order) {
  activeOrderId.value = order.id
  const res = await stocktakeApi.getDetail(order.id)
  if (res.code === 200) {
    countItems.value = res.data.items.map(i => ({ ...i, actual_quantity: i.actual_quantity ?? null, remarks: i.remarks || '' }))
    countDialog.value = true
  }
}

async function saveCounts() {
  submitting.value = true
  try {
    const items = countItems.value.filter(i => i.actual_quantity !== null).map(i => ({
      item_id: i.id,
      actual_quantity: i.actual_quantity,
      remarks: i.remarks
    }))
    const res = await stocktakeApi.updateItems(activeOrderId.value, { items })
    if (res.code === 200) ElMessage.success('Progress saved')
  } finally { submitting.value = false }
}

async function completeCounts() {
  const incomplete = countItems.value.filter(i => i.actual_quantity === null)
  if (incomplete.length) {
    return ElMessage.warning(`${incomplete.length} items have no count entered yet`)
  }
  await saveCounts()
  submitting.value = true
  try {
    const res = await stocktakeApi.complete(activeOrderId.value)
    if (res.code === 200) {
      ElMessage.success('Stocktake completed. Stock adjusted.')
      countDialog.value = false
      fetchOrders()
    } else {
      ElMessage.error(res.message)
    }
  } finally { submitting.value = false }
}

async function viewOrder(order) {
  const res = await stocktakeApi.getDetail(order.id)
  if (res.code === 200) { selectedOrder.value = res.data; detailDrawer.value = true }
}

function diffColor(diff) {
  if (diff > 0) return { color: '#67C23A', fontWeight: 'bold' }
  if (diff < 0) return { color: '#F56C6C', fontWeight: 'bold' }
  return { color: '#999' }
}

function diffLabel(diff) {
  if (diff > 0) return `+${diff} (surplus)`
  if (diff < 0) return `${diff} (shortage)`
  return '0 (match)'
}

function formatDate(iso) { return iso ? iso.replace('T', ' ').substring(0, 16) : '' }

onMounted(fetchOrders)
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
.pagination { margin-top: 16px; justify-content: flex-end; }
</style>