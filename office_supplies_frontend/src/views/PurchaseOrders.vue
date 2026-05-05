<template>
  <div class="page">
    <div class="page-header">
      <h1>Purchase Orders</h1>
    </div>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="order_no" label="PO No" width="160" />
        <el-table-column prop="plan_no" label="Plan" width="160" />
        <el-table-column prop="supplier_name" label="Supplier" width="160" />
        <el-table-column prop="status_name" label="Status" width="180" />
        <el-table-column prop="created_at" label="Created" width="180">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="Actions" width="220" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openDetail(row)">View</el-button>
            <el-button
              v-if="row.status === 'submitted' || row.status === 'pay_proof_uploaded'"
              size="small"
              type="primary"
              @click="openPay(row)"
            >Upload Pay Proof</el-button>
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
          <el-descriptions-item label="Plan">{{ detail.plan_no }}</el-descriptions-item>
          <el-descriptions-item label="Supplier">{{ detail.supplier_name }}</el-descriptions-item>
          <el-descriptions-item label="Payment QR" :span="2">
            <el-image
              v-if="detail.supplier_payment_qr_url"
              style="width: 180px; height: 180px"
              :src="detail.supplier_payment_qr_url"
              :preview-src-list="[detail.supplier_payment_qr_url]"
              fit="contain"
            />
            <span v-else>N/A</span>
          </el-descriptions-item>
          <el-descriptions-item label="Tracking" :span="2">{{ detail.tracking_no || 'N/A' }}</el-descriptions-item>
          <el-descriptions-item label="Pay proof" :span="2">
            <el-image
              v-if="detail.pay_proof_url"
              style="width: 180px; height: 180px"
              :src="detail.pay_proof_url"
              :preview-src-list="[detail.pay_proof_url]"
              fit="contain"
            />
            <span v-else>N/A</span>
          </el-descriptions-item>
        </el-descriptions>
        <el-divider>Items</el-divider>
        <el-table :data="detail.items || []" size="small" stripe>
          <el-table-column prop="supply_name" label="Supply" />
          <el-table-column prop="quantity" label="Qty" width="80" />
          <el-table-column prop="unit_price" label="Unit price" width="110">
            <template #default="{ row }">¥{{ Number(row.unit_price ?? 0).toFixed(2) }}</template>
          </el-table-column>
          <el-table-column prop="received_quantity" label="Received" width="90" />
        </el-table>

        <el-divider>Timeline</el-divider>
        <el-timeline>
          <el-timeline-item :timestamp="fmt(detail.created_at)" type="info">Order submitted</el-timeline-item>
          <el-timeline-item :timestamp="fmt(detail.payment_confirmed_at)" type="success" v-if="detail.payment_confirmed_at">Payment confirmed</el-timeline-item>
          <el-timeline-item :timestamp="fmt(detail.shipped_at)" type="warning" v-if="detail.shipped_at">Shipped ({{ detail.tracking_no || 'N/A' }})</el-timeline-item>
          <el-timeline-item :timestamp="fmt(detail.stocked_in_at)" type="success" v-if="detail.stocked_in_at">Stocked-in</el-timeline-item>
        </el-timeline>
      </template>
    </el-drawer>

    <el-dialog v-model="payVisible" title="Upload payment proof" width="520px">
      <el-form label-width="120px">
        <el-form-item label="Pay proof image" required>
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            accept="image/*"
            :on-change="onPayFileChange"
          >
            <el-button>Choose image</el-button>
          </el-upload>
          <div style="margin-top: 10px">
            <el-image
              v-if="payForm.pay_proof_url"
              style="width: 180px; height: 180px"
              :src="payForm.pay_proof_url"
              :preview-src-list="[payForm.pay_proof_url]"
              fit="contain"
            />
          </div>
        </el-form-item>
        <el-form-item label="Comment">
          <el-input v-model="payForm.comment" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="payVisible = false">Cancel</el-button>
        <el-button type="primary" :loading="paySubmitting" @click="submitPay">Submit</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { purchaseApi } from '../api/purchase'
import { uploadApi } from '../api/upload'

const loading = ref(false)
const rows = ref([])

const detailVisible = ref(false)
const detail = ref(null)

const payVisible = ref(false)
const paySubmitting = ref(false)
const current = ref(null)
const payForm = reactive({ pay_proof_url: '', comment: '' })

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

async function load() {
  loading.value = true
  try {
    const res = await purchaseApi.purchaserListOrders()
    if (res.code === 200) rows.value = res.data
  } finally {
    loading.value = false
  }
}

async function openDetail(row) {
  const res = await purchaseApi.purchaserGetOrder(row.id)
  if (res.code === 200) {
    detail.value = res.data
    detailVisible.value = true
  }
}

function openPay(row) {
  current.value = row
  payForm.pay_proof_url = row.pay_proof_url || ''
  payForm.comment = row.pay_comment || ''
  payVisible.value = true
}

async function onPayFileChange(uploadFile) {
  const file = uploadFile?.raw
  if (!file) return
  if (!file.type?.startsWith('image/')) return ElMessage.warning('Please select an image')
  paySubmitting.value = true
  try {
    const res = await uploadApi.uploadImage(file)
    if (res.code === 200) {
      payForm.pay_proof_url = res.data.url
      ElMessage.success('Image uploaded')
    } else {
      ElMessage.error(res.message || 'Upload failed')
    }
  } catch (e) {
    const backendMsg = e?.response?.data?.message || e?.response?.data?.error
    ElMessage.error(backendMsg || e?.message || 'Failed')
  } finally {
    paySubmitting.value = false
  }
}

async function submitPay() {
  if (!payForm.pay_proof_url.trim()) return ElMessage.warning('Pay proof image required')
  paySubmitting.value = true
  try {
    const res = await purchaseApi.uploadPayProof(current.value.id, payForm)
    if (res.code === 200) {
      ElMessage.success('Uploaded')
      payVisible.value = false
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } finally {
    paySubmitting.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>

