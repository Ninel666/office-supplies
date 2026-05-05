<template>
  <div class="page">
    <div class="page-header">
      <h1>Supplier Orders</h1>
      <div class="subtitle">Confirm payment proof and register shipping tracking.</div>
    </div>

    <el-card style="margin-bottom: 16px">
      <template #header>
        <div style="display:flex; align-items:center; justify-content:space-between;">
          <span>My Payment QR</span>
          <el-upload
            :auto-upload="false"
            :show-file-list="false"
            accept="image/*"
            :on-change="onQrFileChange"
          >
            <el-button size="small" type="primary" :loading="qrUploading">Upload QR</el-button>
          </el-upload>
        </div>
      </template>
      <el-image
        v-if="paymentQrUrl"
        style="width: 180px; height: 180px"
        :src="paymentQrUrl"
        :preview-src-list="[paymentQrUrl]"
        fit="contain"
      />
      <div v-else style="color:#666">No QR uploaded yet.</div>
    </el-card>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="order_no" label="PO No" width="160" />
        <el-table-column prop="status_name" label="Status" width="200" />
        <el-table-column prop="pay_proof_url" label="Pay proof" min-width="160">
          <template #default="{ row }">
            <el-image
              v-if="row.pay_proof_url"
              style="width: 60px; height: 60px"
              :src="row.pay_proof_url"
              :preview-src-list="[row.pay_proof_url]"
              fit="cover"
            />
            <span v-else>N/A</span>
          </template>
        </el-table-column>
        <el-table-column prop="tracking_no" label="Tracking" width="160" />
        <el-table-column label="Actions" width="260" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openDetail(row)">View</el-button>
            <el-button
              v-if="row.status === 'pay_proof_uploaded'"
              size="small"
              type="success"
              @click="confirmPayment(row)"
            >Confirm Payment</el-button>
            <el-button
              v-if="row.status === 'payment_confirmed'"
              size="small"
              type="primary"
              @click="openShip(row)"
            >Ship</el-button>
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
          <el-table-column prop="received_quantity" label="Received" width="90" />
        </el-table>

        <el-divider>Timeline</el-divider>
        <el-timeline>
          <el-timeline-item :timestamp="fmt(detail.created_at)" type="info">Order submitted</el-timeline-item>
          <el-timeline-item :timestamp="fmt(detail.payment_confirmed_at)" type="success" v-if="detail.payment_confirmed_at">Payment confirmed</el-timeline-item>
          <el-timeline-item :timestamp="fmt(detail.shipped_at)" type="warning" v-if="detail.shipped_at">Shipped</el-timeline-item>
          <el-timeline-item :timestamp="fmt(detail.stocked_in_at)" type="success" v-if="detail.stocked_in_at">Stocked-in</el-timeline-item>
        </el-timeline>
      </template>
    </el-drawer>

    <el-dialog v-model="shipVisible" title="Ship order" width="520px">
      <el-form label-width="120px">
        <el-form-item label="Tracking No" required>
          <el-input v-model="shipForm.tracking_no" placeholder="Carrier tracking number" />
        </el-form-item>
        <el-form-item label="Carrier">
          <el-input v-model="shipForm.carrier_name" placeholder="Optional" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="shipVisible = false">Cancel</el-button>
        <el-button type="primary" :loading="shipSubmitting" @click="submitShip">Submit</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { purchaseApi } from '../api/purchase'
import { supplyApi } from '../api/supply'
import { uploadApi } from '../api/upload'

const loading = ref(false)
const rows = ref([])

const detailVisible = ref(false)
const detail = ref(null)

const paymentQrUrl = ref('')
const qrUploading = ref(false)

const shipVisible = ref(false)
const shipSubmitting = ref(false)
const current = ref(null)
const shipForm = reactive({ tracking_no: '', carrier_name: '' })

async function load() {
  loading.value = true
  try {
    const res = await purchaseApi.supplierListOrders()
    if (res.code === 200) rows.value = res.data
  } finally {
    loading.value = false
  }
}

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

async function openDetail(row) {
  // supplier list already includes detail fields via to_dict()
  detail.value = row
  detailVisible.value = true
}

async function loadMyQr() {
  const res = await supplyApi.supplierGetPaymentQr()
  if (res.code === 200) paymentQrUrl.value = res.data.payment_qr_url || ''
}

async function onQrFileChange(uploadFile) {
  const file = uploadFile?.raw
  if (!file) return
  if (!file.type?.startsWith('image/')) return ElMessage.warning('Please select an image')
  qrUploading.value = true
  try {
    const up = await uploadApi.uploadImage(file)
    if (up.code !== 200) return ElMessage.error(up.message || 'Upload failed')
    const saved = await supplyApi.supplierSetPaymentQr({ payment_qr_url: up.data.url })
    if (saved.code === 200) {
      paymentQrUrl.value = saved.data.payment_qr_url
      ElMessage.success('Saved')
    } else {
      ElMessage.error(saved.message || 'Save failed')
    }
  } catch (e) {
    const backendMsg = e?.response?.data?.message || e?.response?.data?.error
    ElMessage.error(backendMsg || e?.message || 'Failed')
  } finally {
    qrUploading.value = false
  }
}

async function confirmPayment(row) {
  try {
    await ElMessageBox.confirm('Confirm payment for this order?', 'Confirm')
    const res = await purchaseApi.supplierConfirmPayment(row.id)
    if (res.code === 200) {
      ElMessage.success('Confirmed')
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    // ignore cancel
  }
}

function openShip(row) {
  current.value = row
  shipForm.tracking_no = ''
  shipForm.carrier_name = ''
  shipVisible.value = true
}

async function submitShip() {
  if (!shipForm.tracking_no.trim()) return ElMessage.warning('Tracking No required')
  shipSubmitting.value = true
  try {
    const res = await purchaseApi.supplierShip(current.value.id, shipForm)
    if (res.code === 200) {
      ElMessage.success('Shipped')
      shipVisible.value = false
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } finally {
    shipSubmitting.value = false
  }
}

onMounted(() => {
  load()
  loadMyQr()
})
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
.subtitle { color: #666; font-size: 12px; margin-top: 6px; }
</style>

