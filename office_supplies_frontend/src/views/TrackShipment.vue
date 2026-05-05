<template>
  <div class="page">
    <div class="page-header">
      <h1>Track shipment</h1>
      <div class="subtitle">
        Search by carrier tracking number. Results include
        <strong> inbound purchase orders</strong> (supplier-reported on PO) and
        <strong> legacy procurement-request shipments</strong> (purchaser-registered, in-transit PRs only).
      </div>
    </div>
    <el-card class="search-card">
      <el-input
        v-model="q"
        placeholder="Enter tracking number"
        clearable
        style="max-width: 360px"
        @keyup.enter="search"
      />
      <el-button type="primary" style="margin-left: 12px" :loading="loading" @click="search">Search</el-button>
    </el-card>
    <el-card>
      <el-table :data="results" stripe empty-text="No results — enter a tracking number">
        <el-table-column prop="shipment.tracking_no" label="Tracking" width="160" />
        <el-table-column prop="shipment.carrier_name" label="Carrier" width="120" />
        <el-table-column prop="request_no" label="Request No" width="150" />
        <el-table-column prop="status_name" label="Request status" width="200" />
        <el-table-column prop="requester_name" label="Requester" width="120" />
        <el-table-column prop="department_name" label="Department" width="120" />
        <el-table-column prop="purpose" label="Purpose" min-width="160" show-overflow-tooltip />
        <el-table-column label="Action" width="100" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="primary" @click="openResult(row)">Open</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { procurementApi } from '../api/procurement'

const router = useRouter()
const q = ref('')
const loading = ref(false)
const results = ref([])

function openResult(row) {
  if (row.order_id) {
    router.push({ path: '/inbound-orders', query: { openOrder: String(row.order_id) } })
  } else if (row.request_id) {
    router.push(`/requests/${row.request_id}`)
  }
}

async function search() {
  const t = (q.value || '').trim()
  if (t.length < 2) {
    ElMessage.warning('Enter at least 2 characters')
    return
  }
  loading.value = true
  try {
    const res = await procurementApi.trackShipment(t)
    if (res.code === 200) results.value = res.data || []
    else {
      results.value = []
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    results.value = []
    ElMessage.error(e?.response?.data?.message || 'Failed')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-header h1 { margin: 0; color: #333; }
.subtitle { color: #666; margin-top: 6px; font-size: 14px; }
.search-card { margin-bottom: 16px; }
</style>
