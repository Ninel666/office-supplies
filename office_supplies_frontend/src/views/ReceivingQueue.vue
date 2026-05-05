<template>
  <div class="page">
    <div class="page-header">
      <h1>Warehouse — employee requests</h1>
      <div class="subtitle">
        <strong>Issue from stock</strong> for approved requests (no purchaser link). Legacy tabs cover older in-transit / stocked flows.
      </div>
    </div>

    <el-tabs v-model="tab" @tab-change="onTabChange">
      <el-tab-pane label="Awaiting issue from stock" name="stock">
        <el-card>
          <el-table :data="stockRows" v-loading="loadingStock" stripe>
            <el-table-column prop="request_no" label="Request No" width="160" />
            <el-table-column prop="requester_name" label="Requester" width="120" />
            <el-table-column prop="department_name" label="Department" width="120" />
            <el-table-column prop="purpose" label="Purpose" min-width="160" show-overflow-tooltip />
            <el-table-column label="Action" width="120" fixed="right">
              <template #default="{ row }">
                <el-button type="primary" size="small" @click="$router.push(`/requests/${row.id}`)">Open</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>
      <el-tab-pane label="Legacy: in transit (receive)" name="receipt">
        <el-card>
          <el-table :data="receiptRows" v-loading="loading" stripe>
            <el-table-column prop="request_no" label="Request No" width="160" />
            <el-table-column prop="requester_name" label="Requester" width="120" />
            <el-table-column prop="department_name" label="Department" width="120" />
            <el-table-column prop="purpose" label="Purpose" min-width="160" show-overflow-tooltip />
            <el-table-column label="Action" width="120" fixed="right">
              <template #default="{ row }">
                <el-button type="primary" size="small" @click="$router.push(`/requests/${row.id}`)">Receive</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>
      <el-tab-pane label="Legacy: stocked (issue)" name="issue">
        <el-card>
          <el-table :data="issueRows" v-loading="loading2" stripe>
            <el-table-column prop="request_no" label="Request No" width="160" />
            <el-table-column prop="requester_name" label="Requester" width="120" />
            <el-table-column prop="department_name" label="Department" width="120" />
            <el-table-column prop="purpose" label="Purpose" min-width="160" show-overflow-tooltip />
            <el-table-column label="Action" width="120" fixed="right">
              <template #default="{ row }">
                <el-button type="success" size="small" @click="$router.push(`/requests/${row.id}`)">Issue</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { procurementApi } from '../api/procurement'

const tab = ref('stock')
const loadingStock = ref(false)
const loading = ref(false)
const loading2 = ref(false)
const stockRows = ref([])
const receiptRows = ref([])
const issueRows = ref([])

onMounted(() => {
  loadStock()
  loadReceipt()
  loadIssue()
})

function onTabChange(name) {
  if (name === 'stock') loadStock()
  if (name === 'receipt') loadReceipt()
  if (name === 'issue') loadIssue()
}

async function loadStock() {
  loadingStock.value = true
  try {
    const res = await procurementApi.getRequests({ awaiting_warehouse_issue: true, per_page: 100 })
    if (res.code === 200) stockRows.value = res.data.list || []
    else ElMessage.error(res.message || 'Failed')
  } catch {
    ElMessage.error('Failed to load')
  } finally {
    loadingStock.value = false
  }
}

async function loadReceipt() {
  loading.value = true
  try {
    const res = await procurementApi.getRequests({ pending_receipt: true, per_page: 100 })
    if (res.code === 200) receiptRows.value = res.data.list || []
    else ElMessage.error(res.message || 'Failed')
  } catch {
    ElMessage.error('Failed to load')
  } finally {
    loading.value = false
  }
}

async function loadIssue() {
  loading2.value = true
  try {
    const res = await procurementApi.getRequests({ pending_issue: true, per_page: 100 })
    if (res.code === 200) issueRows.value = res.data.list || []
    else ElMessage.error(res.message || 'Failed')
  } catch {
    ElMessage.error('Failed to load')
  } finally {
    loading2.value = false
  }
}
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-header h1 { margin: 0; color: #333; }
.subtitle { color: #666; margin-top: 6px; font-size: 14px; line-height: 1.45; }
</style>
