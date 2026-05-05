<template>
  <div class="page">
    <div class="page-header">
      <h1>Warehouse Inbound Orders</h1>
      <div class="subtitle">Orders shipped by suppliers (waiting for stock-in).</div>
    </div>

    <el-tabs v-model="tab" @tab-change="load">
      <el-tab-pane label="Inbound (shipped)" name="shipped" />
      <el-tab-pane label="Received (stocked in)" name="stocked_in" />
    </el-tabs>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="order_no" label="PO No" width="160" />
        <el-table-column prop="supplier_name" label="Supplier" width="160" />
        <el-table-column prop="tracking_no" label="Tracking" width="180" />
        <el-table-column prop="status_name" label="Status" width="160" />
        <el-table-column label="Items" min-width="260">
          <template #default="{ row }">
            <div v-for="it in row.items || []" :key="it.id">{{ it.supply_name }} × {{ it.quantity }}</div>
          </template>
        </el-table-column>
        <el-table-column label="Actions" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openDetail(row)">View</el-button>
            <el-button
              v-if="tab === 'shipped'"
              size="small"
              type="primary"
              :loading="row._submitting"
              @click="stockIn(row)"
            >Receive & stock-in</el-button>

            <el-button
              v-else
              size="small"
              @click="openFeedback(row)"
            >Feedback</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-drawer v-model="detailVisible" title="PO Detail" size="520px">
      <template v-if="detail">
        <el-steps :active="stepActive(detail)" finish-status="success" align-center style="margin-bottom: 14px">
          <el-step title="Submitted" />
          <el-step title="Pay proof" />
          <el-step title="Confirmed" />
          <el-step title="Shipped" />
          <el-step title="Stocked-in" />
        </el-steps>

        <el-descriptions :column="2" border>
          <el-descriptions-item label="PO No">{{ detail.order_no }}</el-descriptions-item>
          <el-descriptions-item label="Status">{{ detail.status_name }}</el-descriptions-item>
          <el-descriptions-item label="Supplier">{{ detail.supplier_name }}</el-descriptions-item>
          <el-descriptions-item label="Tracking">{{ detail.tracking_no || 'N/A' }}</el-descriptions-item>
        </el-descriptions>

        <el-divider>Items</el-divider>
        <el-table :data="detail.items || []" size="small" stripe>
          <el-table-column prop="supply_name" label="Supply" />
          <el-table-column prop="quantity" label="Qty" width="80" />
          <el-table-column prop="received_quantity" label="Received" width="90" />
        </el-table>

        <el-divider>Timeline</el-divider>
        <el-timeline>
          <el-timeline-item :timestamp="fmt(detail.created_at)" type="info">Order submitted</el-timeline-item>
          <el-timeline-item :timestamp="fmt(detail.shipped_at)" type="warning" v-if="detail.shipped_at">Shipped</el-timeline-item>
          <el-timeline-item :timestamp="fmt(detail.stocked_in_at)" type="success" v-if="detail.stocked_in_at">Stocked-in</el-timeline-item>
        </el-timeline>
      </template>
    </el-drawer>

    <el-dialog v-model="feedbackVisible" :title="feedbackOrder ? `Feedback — ${feedbackOrder.order_no}` : 'Feedback'" width="640px" destroy-on-close>
      <template v-if="feedbackOrder">
        <el-form label-position="top">
          <el-form-item label="Item" required>
            <el-select v-model="feedbackForm.supply_id" placeholder="Select supply" style="width: 100%">
              <el-option
                v-for="it in (feedbackOrder.items || [])"
                :key="it.id"
                :label="`${it.supply_name} × ${it.quantity}`"
                :value="it.supply_id"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="Rating (optional)">
            <el-rate v-model="feedbackForm.rating" clearable :max="5" />
          </el-form-item>
          <el-form-item label="Comment" required>
            <el-input v-model="feedbackForm.comment" type="textarea" :rows="4" />
          </el-form-item>
        </el-form>
        <el-button type="primary" :loading="feedbackSubmitting" @click="submitFeedback">Submit</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { purchaseApi } from '../api/purchase'
import { supplyApi } from '../api/supply'

const route = useRoute()
const loading = ref(false)
const rows = ref([])
const tab = ref('shipped')

const detailVisible = ref(false)
const detail = ref(null)

const feedbackVisible = ref(false)
const feedbackOrder = ref(null)
const feedbackSubmitting = ref(false)
const feedbackForm = reactive({ supply_id: null, rating: undefined, comment: '' })

function fmt(s) {
  return s ? new Date(s).toLocaleString() : ''
}

function stepActive(o) {
  const map = {
    submitted: 0,
    pay_proof_uploaded: 1,
    payment_confirmed: 2,
    shipped: 3,
    received: 4,
    stocked_in: 4,
    cancelled: 0
  }
  return map[o?.status] ?? 0
}

function openDetail(row) {
  detail.value = row
  detailVisible.value = true
}

async function load() {
  loading.value = true
  try {
    const res = tab.value === 'shipped'
      ? await purchaseApi.warehouseInboundOrders()
      : await purchaseApi.warehouseListOrders({ status: 'stocked_in' })
    if (res.code === 200) {
      rows.value = (res.data || []).map(r => ({ ...r, _submitting: false }))
    }
  } finally {
    loading.value = false
  }
}

async function stockIn(row) {
  try {
    await ElMessageBox.confirm('Receive this order and stock-in all quantities?', 'Confirm')
    row._submitting = true
    const res = await purchaseApi.warehouseReceiveAndStockIn(row.id, {})
    if (res.code === 200) {
      ElMessage.success('Stocked in')
      // Optional: open feedback immediately
      openFeedback(res.data)
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } finally {
    row._submitting = false
  }
}

function openFeedback(order) {
  feedbackOrder.value = order
  const first = (order?.items || [])[0]
  feedbackForm.supply_id = first ? first.supply_id : null
  feedbackForm.rating = undefined
  feedbackForm.comment = ''
  feedbackVisible.value = true
}

async function submitFeedback() {
  const supplyId = Number(feedbackForm.supply_id)
  const c = (feedbackForm.comment || '').trim()
  if (!supplyId) return ElMessage.warning('Please select an item')
  if (c.length < 3) return ElMessage.warning('Please enter at least 3 characters')
  feedbackSubmitting.value = true
  try {
    const body = {
      comment: `[PO ${feedbackOrder.value?.order_no}] ${c}`,
      supplier_id: feedbackOrder.value?.supplier_id,
      purchase_order_id: feedbackOrder.value?.id
    }
    if (feedbackForm.rating != null && feedbackForm.rating > 0) body.rating = feedbackForm.rating
    const res = await supplyApi.createSupplyFeedback(supplyId, body)
    if (res.code === 200) {
      ElMessage.success(res.message || 'Submitted')
      feedbackVisible.value = false
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || 'Failed')
  } finally {
    feedbackSubmitting.value = false
  }
}

async function tryOpenFromQuery() {
  const want = route.query.openOrder
  if (want == null || want === '') return
  const idStr = String(want)
  for (const t of ['shipped', 'stocked_in']) {
    tab.value = t
    await load()
    const row = rows.value.find(r => String(r.id) === idStr)
    if (row) {
      openDetail(row)
      return
    }
  }
}

onMounted(async () => {
  await load()
  await tryOpenFromQuery()
})
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
.subtitle { color: #666; font-size: 12px; margin-top: 6px; }
</style>

