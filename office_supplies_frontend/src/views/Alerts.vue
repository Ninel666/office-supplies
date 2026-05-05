<template>
  <div class="page">
    <div class="page-header">
      <h1>Stock Alerts</h1>
    </div>
    
    <el-card>
      <el-table :data="alerts" v-loading="loading" stripe>
        <el-table-column prop="supply_name" label="Supply" min-width="150" />
        <el-table-column prop="alert_type_name" label="Alert Type" width="120">
          <template #default="{ row }">
            <el-tag :type="row.alert_type === 'out_of_stock' ? 'danger' : 'warning'">{{ row.alert_type_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="current_stock" label="Current Stock" width="120" />
        <el-table-column prop="threshold" label="Threshold" width="100" />
        <el-table-column prop="suggested_quantity" label="Suggested Order" width="130" />
        <el-table-column prop="created_at" label="Created" width="160">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="Actions" width="150" v-if="userStore.isAdmin">
          <template #default="{ row }">
            <el-button size="small" type="success" @click="handleResolve(row)">Resolve</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { inventoryApi } from '../api/inventory'
import { useUserStore } from '../stores/user'

const userStore = useUserStore()
const loading = ref(false)
const alerts = ref([])

onMounted(() => loadData())

async function loadData() {
  loading.value = true
  try {
    const res = await inventoryApi.getAlerts({ is_resolved: false })
    if (res.code === 200) alerts.value = res.data
  } finally {
    loading.value = false
  }
}

function formatDate(dateStr) {
  return dateStr ? new Date(dateStr).toLocaleString() : ''
}

async function handleResolve(row) {
  try {
    await ElMessageBox.confirm('Mark this alert as resolved?', 'Confirm')
    const res = await inventoryApi.resolveAlert(row.id)
    if (res.code === 200) {
      ElMessage.success('Alert resolved')
      loadData()
    }
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('Failed')
  }
}
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>
