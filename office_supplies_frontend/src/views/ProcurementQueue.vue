<template>
  <div class="page">
    <div class="page-header">
      <h1>Legacy: in-transit requests</h1>
      <div class="subtitle">
        Employee requests are <strong>not</strong> fulfilled through this list. Warehouse issues from stock; purchasing uses
        <strong>low-stock alerts</strong> and <strong>procurement plans</strong>. This page only lists older requests already “in transit”.
      </div>
    </div>
    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="request_no" label="Request No" width="160" />
        <el-table-column prop="requester_name" label="Requester" width="120" />
        <el-table-column prop="department_name" label="Department" width="120" />
        <el-table-column prop="purpose" label="Purpose" min-width="180" show-overflow-tooltip />
        <el-table-column prop="status_name" label="Status" width="200">
          <template #default="{ row }">
            <el-tag :type="statusTag(row.status)" size="small">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="total_amount" label="Amount" width="100">
          <template #default="{ row }">¥{{ Number(row.total_amount ?? 0).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column label="Action" width="120" fixed="right">
          <template #default="{ row }">
            <el-button type="primary" size="small" @click="$router.push(`/requests/${row.id}`)">Open</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { procurementApi } from '../api/procurement'

const loading = ref(true)
const rows = ref([])

onMounted(() => load())

async function load() {
  loading.value = true
  try {
    const res = await procurementApi.getRequests({ fulfillment_queue: true, per_page: 100 })
    if (res.code === 200) rows.value = res.data.list || []
    else ElMessage.error(res.message || 'Failed')
  } catch {
    ElMessage.error('Failed to load')
  } finally {
    loading.value = false
  }
}

function statusTag(s) {
  if (s === 40) return 'primary'
  if (s === 50) return 'warning'
  return 'info'
}
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-header h1 { margin: 0; color: #333; }
.subtitle { color: #666; margin-top: 6px; font-size: 14px; }
</style>
