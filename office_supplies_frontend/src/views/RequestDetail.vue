<template>
  <div class="page">
    <div class="page-header">
      <h1>Request Detail</h1>
      <el-button @click="$router.back()">Back</el-button>
    </div>

    <el-row :gutter="20" v-loading="loading">
      <el-col :span="16">
        <el-card>
          <template #header><span>Request Information</span></template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="Request No">{{ request.request_no }}</el-descriptions-item>
            <el-descriptions-item label="Status">
              <el-tag :type="getStatusType(request.status)">{{ request.status_name }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="Requester">{{ request.requester_name }}</el-descriptions-item>
            <el-descriptions-item label="Department">{{ request.department_name }}</el-descriptions-item>
            <el-descriptions-item label="Purpose" :span="2">{{ request.purpose }}</el-descriptions-item>
            <el-descriptions-item label="Priority">
              <el-tag :type="getPriorityType(request.priority)" size="small">{{ request.priority }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="Expected Date">{{ request.expected_date || 'N/A' }}</el-descriptions-item>
            <el-descriptions-item label="Total Amount">
              <span style="color: #409EFF; font-weight: bold;">¥{{ (request.total_amount || 0).toFixed(2) }}</span>
            </el-descriptions-item>
            <el-descriptions-item label="Created At">{{ formatDate(request.created_at) }}</el-descriptions-item>
            <el-descriptions-item v-if="request.status === 90 && request.partial_fulfillment" label="Note" :span="2">
              <el-tag type="warning" size="small">Partial issue from stock</el-tag>
              <span style="margin-left:8px;color:#666">Short quantities are covered by normal warehouse replenishment (min stock / alerts), not by extending this request.</span>
            </el-descriptions-item>
            <el-descriptions-item label="Remarks" :span="2">{{ request.remarks || 'N/A' }}</el-descriptions-item>
          </el-descriptions>
        </el-card>

        <el-alert
          v-if="request.status === 40"
          type="info"
          :closable="false"
          class="flow-alert"
          title="How this request is fulfilled"
        >
          <p class="flow-steps" style="margin:0;line-height:1.6">
            Warehouse issues <strong>from current stock</strong> (full amount if available, otherwise partial).
            <strong>Purchasing is not tied to this request</strong> — buyers restock the warehouse using safety stock / low-stock alerts and procurement plans.
          </p>
        </el-alert>

        <el-alert
          v-if="request.status === 50 || request.status === 70"
          type="info"
          :closable="false"
          class="flow-alert"
          title="Legacy in-transit flow"
        >
          <ol class="flow-steps">
            <li>Tracking / goods in transit (older workflow).</li>
            <li>Warehouse receives, inspects, stock-in.</li>
            <li>Warehouse issues to department — request closed.</li>
          </ol>
        </el-alert>

        <el-card v-if="userStore.isWarehouse && request.status === 40" style="margin-top: 20px">
          <template #header><span>Issue from warehouse stock</span></template>
          <p class="hint">
            One click: for each line, deduct up to <code>min(requested − already issued, available stock)</code> and deliver to
            <strong>{{ request.department_name || 'requesting department' }}</strong>. Closes this request. Stock-outs below minimum will notify purchasing automatically.
          </p>
          <el-table :data="request.items || []" size="small" border style="max-width:720px;margin-bottom:12px">
            <el-table-column prop="supply_name" label="Supply" />
            <el-table-column prop="quantity" label="Requested" width="90" />
            <el-table-column label="Issued" width="90">
              <template #default="{ row }">{{ row.quantity_issued_from_stock ?? 0 }}</template>
            </el-table-column>
            <el-table-column label="Remaining" width="100">
              <template #default="{ row }">{{ row.quantity_remaining ?? row.quantity }}</template>
            </el-table-column>
          </el-table>
          <el-button type="primary" :loading="fulfillSubmitting" @click="submitFulfillFromStock">Issue available stock & close request</el-button>
        </el-card>

        <el-card v-if="(request.shipments || []).length" style="margin-top: 20px">
          <template #header><span>Shipments & tracking</span></template>
          <el-table :data="request.shipments" size="small" stripe>
            <el-table-column prop="tracking_no" label="Tracking No" min-width="140" />
            <el-table-column prop="carrier_name" label="Carrier" width="120" />
            <el-table-column prop="registered_by_name" label="Registered by" width="120" />
            <el-table-column prop="created_at" label="When" width="170">
              <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
            </el-table-column>
            <el-table-column prop="notes" label="Notes" min-width="120" show-overflow-tooltip />
          </el-table>
        </el-card>

        <el-card v-if="userStore.isPurchaser && request.status === 50" style="margin-top: 20px">
          <template #header><span>Register tracking (legacy — in transit only)</span></template>
          <p class="hint">Employee requests are not fulfilled via purchaser tracking. Use this only for older requests already in transit.</p>
          <el-form :model="shipForm" label-width="120px" style="max-width: 520px">
            <el-form-item label="Tracking No" required>
              <el-input v-model="shipForm.tracking_no" placeholder="Carrier tracking number" />
            </el-form-item>
            <el-form-item label="Carrier">
              <el-input v-model="shipForm.carrier_name" placeholder="Optional" />
            </el-form-item>
            <el-form-item label="Notes">
              <el-input v-model="shipForm.notes" type="textarea" :rows="2" placeholder="Optional batch notes" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="shipSubmitting" @click="submitShipment">Save tracking</el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <el-card v-if="userStore.isWarehouse && request.status === 50" style="margin-top: 20px">
          <template #header><span>Warehouse receiving & inspection</span></template>
          <p class="hint">When the full order has arrived, record each line: received quantity and quality. Acceptable lines (not “fail”) are stocked in.</p>
          <el-form label-width="0">
            <el-form-item label="">
              <el-input v-model="receiptForm.overall_remarks" type="textarea" :rows="2" placeholder="Overall remarks (optional)" />
            </el-form-item>
          </el-form>
          <el-table :data="receiptLines" border size="small">
            <el-table-column prop="supply_name" label="Supply" min-width="140" />
            <el-table-column label="Ordered" width="80">
              <template #default="{ row }">{{ row.quantity_ordered }}</template>
            </el-table-column>
            <el-table-column label="Received qty" width="120">
              <template #default="{ row }">
                <el-input-number v-model="row.quantity_received" :min="0" :max="row.quantity_ordered * 10" size="small" />
              </template>
            </el-table-column>
            <el-table-column label="Quality" width="130">
              <template #default="{ row }">
                <el-select v-model="row.quality_status" size="small" style="width: 110px">
                  <el-option label="OK" value="ok" />
                  <el-option label="Partial" value="partial" />
                  <el-option label="Fail" value="fail" />
                </el-select>
              </template>
            </el-table-column>
            <el-table-column label="Discrepancy note" min-width="160">
              <template #default="{ row }">
                <el-input v-model="row.discrepancy_note" size="small" placeholder="If any" />
              </template>
            </el-table-column>
          </el-table>
          <div style="margin-top: 12px">
            <el-button type="primary" :loading="receiptSubmitting" @click="submitReceipt">Submit receiving</el-button>
          </div>
        </el-card>

        <el-card v-if="userStore.isWarehouse && request.status === 70" style="margin-top: 20px">
          <template #header><span>Issue to department</span></template>
          <p class="hint">Stock-out to <strong>{{ request.department_name || 'requesting department' }}</strong> using quantities from the receiving record.</p>
          <el-button type="success" :loading="issueSubmitting" @click="submitIssue">Confirm issue & close request</el-button>
        </el-card>

        <el-card v-if="(request.receipts || []).length" style="margin-top: 20px">
          <template #header><span>Receiving history</span></template>
          <div v-for="rec in request.receipts" :key="rec.id" class="receipt-block">
            <div class="receipt-meta">
              {{ formatDate(rec.created_at) }} — {{ rec.inspector_name || 'Inspector' }}
              <span v-if="rec.overall_remarks" style="color:#666"> — {{ rec.overall_remarks }}</span>
            </div>
            <el-table :data="rec.lines || []" size="small" stripe style="margin-top: 8px">
              <el-table-column prop="supply_name" label="Supply" />
              <el-table-column prop="quantity_ordered" label="Ordered" width="80" />
              <el-table-column prop="quantity_received" label="Received" width="90" />
              <el-table-column prop="quality_status" label="Quality" width="90" />
              <el-table-column prop="discrepancy_note" label="Note" show-overflow-tooltip />
            </el-table>
          </div>
        </el-card>

        <el-card style="margin-top: 20px">
          <template #header><span>Request Items</span></template>
          <el-table :data="request.items || []" border size="small">
            <el-table-column prop="supply_name" label="Supply" />
            <el-table-column prop="quantity" label="Requested" width="90" />
            <el-table-column v-if="request.status === 90" label="Issued from stock" width="120">
              <template #default="{ row }">{{ row.quantity_issued_from_stock ?? 0 }}</template>
            </el-table-column>
            <el-table-column prop="unit_price" label="Unit Price" width="100">
              <template #default="{ row }">¥{{ row.unit_price.toFixed(2) }}</template>
            </el-table-column>
            <el-table-column prop="subtotal" label="Subtotal" width="100">
              <template #default="{ row }">¥{{ row.subtotal.toFixed(2) }}</template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <el-col :span="8">
        <el-card>
          <template #header><span>Approval History</span></template>
          <el-timeline>
            <el-timeline-item
              v-for="h in request.approval_history || []"
              :key="h.id"
              :type="h.action === 'approve' ? 'success' : 'danger'"
              :timestamp="formatDate(h.created_at)"
            >
              <p><strong>{{ h.approver_name }}</strong> — {{ h.action.toUpperCase() }}</p>
              <p v-if="h.comment" style="color: #666;">{{ h.comment }}</p>
            </el-timeline-item>
          </el-timeline>
          <el-empty v-if="!request.approval_history?.length" description="No history yet" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, reactive, watch, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { procurementApi } from '../api/procurement'
import { useUserStore } from '../stores/user'

const route = useRoute()
const userStore = useUserStore()
const loading = ref(false)
const request = ref({})
const shipSubmitting = ref(false)
const receiptSubmitting = ref(false)
const issueSubmitting = ref(false)
const fulfillSubmitting = ref(false)

const shipForm = reactive({
  tracking_no: '',
  carrier_name: '',
  notes: ''
})

const receiptForm = reactive({
  overall_remarks: ''
})

const receiptLines = ref([])

onMounted(() => loadData())

watch(
  () => [request.value.items, request.value.status],
  () => initReceiptLines(),
  { deep: true }
)

function initReceiptLines() {
  const items = request.value.items || []
  if (!items.length || request.value.status !== 50) {
    receiptLines.value = []
    return
  }
  receiptLines.value = items.map((it) => ({
    procurement_item_id: it.id,
    supply_name: it.supply_name,
    quantity_ordered: it.quantity,
    quantity_received: it.quantity,
    quality_status: 'ok',
    discrepancy_note: ''
  }))
}

async function loadData() {
  loading.value = true
  try {
    const res = await procurementApi.getDetail(route.params.id)
    if (res.code === 200) {
      request.value = res.data
      initReceiptLines()
    }
  } finally {
    loading.value = false
  }
}

function getStatusType(status) {
  const types = {
    0: 'info',
    10: 'warning',
    20: 'warning',
    30: 'success',
    40: 'primary',
    50: 'warning',
    70: 'success',
    90: 'success',
    '-1': 'danger'
  }
  return types[status] || 'info'
}

function getPriorityType(priority) {
  const types = { low: 'info', medium: '', high: 'warning', urgent: 'danger' }
  return types[priority] || ''
}

function formatDate(dateStr) {
  return dateStr ? new Date(dateStr).toLocaleString() : ''
}

async function submitFulfillFromStock() {
  try {
    await ElMessageBox.confirm(
      'Issue available quantities from stock to the requesting department and close this request? Shortfalls are handled through normal replenishment (not this PR).',
      'Issue from stock',
      { type: 'warning' }
    )
  } catch {
    return
  }
  fulfillSubmitting.value = true
  try {
    const res = await procurementApi.fulfillFromStock(request.value.id)
    if (res.code === 200) {
      ElMessage.success(res.message || 'Issued')
      await loadData()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || 'Failed')
  } finally {
    fulfillSubmitting.value = false
  }
}

async function submitShipment() {
  const tn = (shipForm.tracking_no || '').trim()
  if (tn.length < 2) {
    ElMessage.warning('Please enter tracking number')
    return
  }
  shipSubmitting.value = true
  try {
    const res = await procurementApi.registerShipment(request.value.id, {
      tracking_no: tn,
      carrier_name: shipForm.carrier_name || undefined,
      notes: shipForm.notes || undefined
    })
    if (res.code === 200) {
      ElMessage.success('Tracking registered')
      shipForm.tracking_no = ''
      shipForm.carrier_name = ''
      shipForm.notes = ''
      await loadData()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || 'Failed')
  } finally {
    shipSubmitting.value = false
  }
}

async function submitReceipt() {
  const lines = receiptLines.value.map((r) => ({
    procurement_item_id: r.procurement_item_id,
    quantity_received: r.quantity_received,
    quality_status: r.quality_status,
    discrepancy_note: r.discrepancy_note || undefined
  }))
  receiptSubmitting.value = true
  try {
    const res = await procurementApi.submitReceipt(request.value.id, {
      overall_remarks: receiptForm.overall_remarks || undefined,
      lines
    })
    if (res.code === 200) {
      ElMessage.success(res.message || 'Receiving saved')
      receiptForm.overall_remarks = ''
      await loadData()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || 'Failed')
  } finally {
    receiptSubmitting.value = false
  }
}

async function submitIssue() {
  try {
    await ElMessageBox.confirm(
      'Stock will be deducted and the request will be closed. Continue?',
      'Issue to department',
      { type: 'warning' }
    )
  } catch {
    return
  }
  issueSubmitting.value = true
  try {
    const res = await procurementApi.issueToDepartment(request.value.id)
    if (res.code === 200) {
      ElMessage.success(res.message || 'Issued')
      await loadData()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || 'Failed')
  } finally {
    issueSubmitting.value = false
  }
}
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
.flow-alert { margin-top: 16px; }
.flow-steps { margin: 8px 0 0 18px; padding: 0; line-height: 1.6; }
.hint { color: #666; font-size: 13px; margin-bottom: 12px; line-height: 1.5; }
.receipt-block { margin-bottom: 20px; }
.receipt-meta { font-size: 13px; color: #333; }
</style>
