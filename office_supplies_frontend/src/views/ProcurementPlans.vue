<template>
  <div class="plans-page">
    <div class="page-header">
      <h1>Procurement Plans</h1>
      <el-button type="primary" @click="openCreateDialog">
        <el-icon><Plus /></el-icon> New Plan
      </el-button>
    </div>

    <!-- Filters -->
    <el-card class="filter-card">
      <el-row :gutter="16" align="middle">
        <el-col :span="6">
          <el-select v-model="filters.status" placeholder="All Statuses" clearable @change="fetchPlans">
            <el-option label="Draft" value="draft" />
            <el-option label="Ordered" value="ordered" />
            <el-option label="Partially Received" value="partial" />
            <el-option label="Completed" value="completed" />
            <el-option label="Cancelled" value="cancelled" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <el-button @click="fetchPlans">Search</el-button>
        </el-col>
      </el-row>
    </el-card>

    <!-- Plans table -->
    <el-card>
      <el-table :data="plans" stripe v-loading="loading">
        <el-table-column prop="plan_no" label="Plan No" width="160" />
        <el-table-column prop="title" label="Title" show-overflow-tooltip />
        <el-table-column prop="supplier_name" label="Supplier" width="140" />
        <el-table-column prop="total_amount" label="Total Amount" width="130">
          <template #default="{ row }">¥{{ row.total_amount.toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="status_name" label="Status" width="140">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="expected_delivery" label="Expected Delivery" width="140" />
        <el-table-column prop="created_at" label="Created" width="130">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="Actions" width="180" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="viewPlan(row)">View</el-button>
            <el-button
              v-if="row.status === 'draft'"
              size="small" type="primary"
              @click="openCreatePoDialog(row)"
            >Create PO</el-button>
            <el-button
              v-if="row.status === 'draft'"
              size="small" type="primary"
              @click="openStatusDialog(row, 'ordered')"
            >Mark Ordered</el-button>
            <el-button
              v-if="row.status === 'ordered' || row.status === 'partial'"
              size="small" type="success"
              @click="openArrivalDialog(row)"
            >Record Arrival</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="pagination.page"
        v-model:page-size="pagination.per_page"
        :total="pagination.total"
        layout="total, prev, pager, next"
        @current-change="fetchPlans"
        class="pagination"
      />
    </el-card>

    <!-- Create Plan Dialog -->
    <el-dialog v-model="createDialog" title="Create Procurement Plan" width="700px">
      <el-form :model="createForm" :rules="createRules" ref="createFormRef" label-width="140px">
        <el-form-item label="Title" prop="title">
          <el-input v-model="createForm.title" placeholder="e.g. Q1 Office Supplies" />
        </el-form-item>
        <el-form-item label="Supplier" prop="supplier_id">
          <el-select v-model="createForm.supplier_id" placeholder="Select supplier" style="width:100%">
            <el-option v-for="s in suppliers" :key="s.id" :label="`${s.name}${s.category_name ? ` (${s.category_name})` : ''}`" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Expected Delivery" prop="expected_delivery">
          <el-date-picker v-model="createForm.expected_delivery" type="date" value-format="YYYY-MM-DD" style="width:100%" />
        </el-form-item>
        <el-form-item label="Remarks">
          <el-input v-model="createForm.remarks" type="textarea" :rows="2" />
        </el-form-item>

        <el-divider>Line Items</el-divider>
        <div v-for="(item, idx) in createForm.items" :key="idx" class="item-row">
          <el-select v-model="item.supply_id" placeholder="Supply" style="width:200px">
            <el-option v-for="s in supplies" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
          <el-input-number v-model="item.quantity" :min="1" placeholder="Qty" style="width:100px" />
          <el-input-number v-model="item.unit_price" :min="0" :precision="2" placeholder="Unit Price" style="width:130px" />
          <el-button type="danger" circle size="small" @click="removeItem(idx)">
            <el-icon><Delete /></el-icon>
          </el-button>
        </div>
        <el-button text @click="addItem" style="margin-top:8px">
          <el-icon><Plus /></el-icon> Add Item
        </el-button>
      </el-form>
      <template #footer>
        <el-button @click="createDialog = false">Cancel</el-button>
        <el-button type="primary" :loading="submitting" @click="submitCreate">Create</el-button>
      </template>
    </el-dialog>

    <!-- Arrival Dialog -->
    <el-dialog v-model="arrivalDialog" title="Record Goods Arrival" width="600px">
      <p style="color:#666;margin-bottom:16px">Enter the received quantity for each item. Stock-in will be triggered automatically.</p>
      <el-table :data="arrivalItems" stripe size="small">
        <el-table-column prop="supply_name" label="Supply" />
        <el-table-column prop="quantity" label="Ordered" width="90" />
        <el-table-column prop="received_quantity" label="Already Received" width="130" />
        <el-table-column label="Receive Now" width="140">
          <template #default="{ row }">
            <el-input-number v-model="row.receive_now" :min="0" :max="row.quantity" size="small" />
          </template>
        </el-table-column>
      </el-table>
      <el-radio-group v-model="arrivalStatus" style="margin-top:16px">
        <el-radio label="partial">Partially Received</el-radio>
        <el-radio label="completed">All Received (Complete)</el-radio>
      </el-radio-group>
      <template #footer>
        <el-button @click="arrivalDialog = false">Cancel</el-button>
        <el-button type="primary" :loading="submitting" @click="submitArrival">Confirm</el-button>
      </template>
    </el-dialog>

    <!-- Create PO Dialog -->
    <el-dialog v-model="poDialog" title="Create Purchase Order" width="520px">
      <el-form label-width="120px">
        <el-form-item label="Supplier" required>
          <el-select v-model="poForm.supplier_id" placeholder="Select supplier" style="width:100%">
            <el-option v-for="s in suppliers" :key="s.id" :label="`${s.name}${s.category_name ? ` (${s.category_name})` : ''}`" :value="s.id" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="poDialog = false">Cancel</el-button>
        <el-button type="primary" :loading="poSubmitting" @click="submitCreatePo">Submit</el-button>
      </template>
    </el-dialog>

    <!-- View Detail Drawer -->
    <el-drawer v-model="detailDrawer" title="Plan Detail" size="500px">
      <template v-if="selectedPlan">
        <el-descriptions :column="2" border>
          <el-descriptions-item label="Plan No">{{ selectedPlan.plan_no }}</el-descriptions-item>
          <el-descriptions-item label="Status">
            <el-tag :type="statusTagType(selectedPlan.status)" size="small">{{ selectedPlan.status_name }}</el-tag>
          </el-descriptions-item>
          <el-descriptions-item label="Supplier">{{ selectedPlan.supplier_name || 'N/A' }}</el-descriptions-item>
          <el-descriptions-item label="Total Amount">¥{{ selectedPlan.total_amount?.toFixed(2) }}</el-descriptions-item>
          <el-descriptions-item label="Expected Delivery">{{ selectedPlan.expected_delivery || 'N/A' }}</el-descriptions-item>
          <el-descriptions-item label="Actual Delivery">{{ selectedPlan.actual_delivery || 'N/A' }}</el-descriptions-item>
        </el-descriptions>
        <el-divider>Items</el-divider>
        <el-table :data="selectedPlan.items" stripe size="small">
          <el-table-column prop="supply_name" label="Supply" show-overflow-tooltip />
          <el-table-column prop="quantity" label="Ordered" width="80" />
          <el-table-column prop="received_quantity" label="Received" width="90" />
          <el-table-column prop="unit_price" label="Unit Price" width="100">
            <template #default="{ row }">¥{{ row.unit_price }}</template>
          </el-table-column>
          <el-table-column prop="subtotal" label="Subtotal" width="100">
            <template #default="{ row }">¥{{ row.subtotal }}</template>
          </el-table-column>
        </el-table>
      </template>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { plansApi } from '../api/plans'
import { supplyApi } from '../api/supply'
import { Plus, Delete } from '@element-plus/icons-vue'
import { purchaseApi } from '../api/purchase'

const loading = ref(false)
const submitting = ref(false)
const plans = ref([])
const suppliers = ref([])
const supplies = ref([])
const filters = ref({ status: '' })
const pagination = ref({ page: 1, per_page: 20, total: 0 })

const createDialog = ref(false)
const arrivalDialog = ref(false)
const detailDrawer = ref(false)
const selectedPlan = ref(null)
const arrivalItems = ref([])
const arrivalStatus = ref('partial')
const activePlanId = ref(null)

const poDialog = ref(false)
const poSubmitting = ref(false)
const poPlan = ref(null)
const poForm = ref({ supplier_id: null })

const createFormRef = ref(null)
const createForm = ref({ title: '', supplier_id: null, expected_delivery: '', remarks: '', items: [] })
const createRules = {
  title: [{ required: true, message: 'Title is required', trigger: 'blur' }]
}

async function fetchPlans() {
  loading.value = true
  try {
    const res = await plansApi.getList({ page: pagination.value.page, per_page: pagination.value.per_page, status: filters.value.status || undefined })
    if (res.code === 200) {
      plans.value = res.data.list
      pagination.value.total = res.data.total
    }
  } finally { loading.value = false }
}

async function openCreateDialog() {
  createForm.value = { title: '', supplier_id: null, expected_delivery: '', remarks: '', items: [{ supply_id: null, quantity: 1, unit_price: 0 }] }
  createDialog.value = true
}

function openCreatePoDialog(plan) {
  poPlan.value = plan
  poForm.value = { supplier_id: plan.supplier_id || null }
  poDialog.value = true
}

async function submitCreatePo() {
  if (!poPlan.value?.id) return
  if (!poForm.value.supplier_id) return ElMessage.warning('Select supplier')
  poSubmitting.value = true
  try {
    const res = await purchaseApi.createOrderFromPlan(poPlan.value.id, { supplier_id: poForm.value.supplier_id })
    if (res.code === 200) {
      ElMessage.success('PO submitted')
      poDialog.value = false
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } finally {
    poSubmitting.value = false
  }
}

function addItem() { createForm.value.items.push({ supply_id: null, quantity: 1, unit_price: 0 }) }
function removeItem(idx) { createForm.value.items.splice(idx, 1) }

async function submitCreate() {
  await createFormRef.value.validate()
  if (!createForm.value.items.length) return ElMessage.warning('Add at least one item')
  submitting.value = true
  try {
    const res = await plansApi.create(createForm.value)
    if (res.code === 200) {
      ElMessage.success('Plan created')
      createDialog.value = false
      fetchPlans()
    }
  } finally { submitting.value = false }
}

function openArrivalDialog(plan) {
  activePlanId.value = plan.id
  arrivalItems.value = plan.items.map(i => ({ ...i, receive_now: i.quantity - i.received_quantity }))
  arrivalStatus.value = 'partial'
  arrivalDialog.value = true
}

async function submitArrival() {
  submitting.value = true
  try {
    const received_items = arrivalItems.value.map(i => ({ item_id: i.id, received_quantity: i.receive_now }))
    const res = await plansApi.updateStatus(activePlanId.value, { status: arrivalStatus.value, received_items })
    if (res.code === 200) {
      ElMessage.success('Arrival recorded and stock-in triggered')
      arrivalDialog.value = false
      fetchPlans()
    }
  } finally { submitting.value = false }
}

async function openStatusDialog(plan, newStatus) {
  const res = await plansApi.updateStatus(plan.id, { status: newStatus })
  if (res.code === 200) { ElMessage.success('Status updated'); fetchPlans() }
}

function viewPlan(plan) { selectedPlan.value = plan; detailDrawer.value = true }

function statusTagType(status) {
  const map = { draft: 'info', ordered: 'warning', partial: '', completed: 'success', cancelled: 'danger' }
  return map[status] || 'info'
}

function formatDate(iso) { return iso ? iso.substring(0, 10) : '' }

onMounted(async () => {
  fetchPlans()
  const [sr, supr] = await Promise.all([supplyApi.getSuppliers({ per_page: 100 }), supplyApi.getList({ per_page: 200 })])
  if (sr.code === 200) suppliers.value = sr.data.list
  if (supr.code === 200) supplies.value = supr.data.list
})
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
.filter-card { margin-bottom: 16px; }
.item-row { display: flex; gap: 10px; align-items: center; margin-bottom: 10px; }
.pagination { margin-top: 16px; justify-content: flex-end; }
</style>