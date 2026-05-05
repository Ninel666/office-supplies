<template>
  <div class="page">
    <div class="page-header">
      <h1>Restock Approvals</h1>
    </div>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="request_no" label="Request No" width="160" />
        <el-table-column prop="requester_name" label="Requester" width="140" />
        <el-table-column prop="status_name" label="Status" width="140" />
        <el-table-column label="Items" min-width="260">
          <template #default="{ row }">
            <div v-for="it in row.items || []" :key="it.id">
              {{ it.supply_name }} × {{ it.quantity }}
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="Created" width="170">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="Actions" width="220" fixed="right">
          <template #default="{ row }">
            <el-button size="small" type="success" :disabled="row.status !== 'submitted'" @click="approve(row)">
              Approve
            </el-button>
            <el-button size="small" type="danger" :disabled="row.status !== 'submitted'" @click="openReject(row)">
              Reject
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="rejectVisible" title="Reject Restock Request" width="420px">
      <el-input v-model="rejectComment" type="textarea" :rows="3" placeholder="Reason (required)" />
      <template #footer>
        <el-button @click="rejectVisible = false">Cancel</el-button>
        <el-button type="danger" :loading="rejecting" @click="doReject">Confirm</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { restockApi } from '../api/restock'

const loading = ref(false)
const rows = ref([])

const rejectVisible = ref(false)
const rejectComment = ref('')
const rejecting = ref(false)
const current = ref(null)

function fmt(s) {
  return s ? new Date(s).toLocaleString() : ''
}

async function load() {
  loading.value = true
  try {
    const res = await restockApi.list({ pending_approval: true })
    if (res.code === 200) rows.value = res.data
  } finally {
    loading.value = false
  }
}

async function approve(row) {
  try {
    await ElMessageBox.confirm('Approve this restock request?', 'Confirm')
    const res = await restockApi.approve(row.id, { comment: 'Approved' })
    if (res.code === 200) {
      ElMessage.success('Approved')
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    // ignore cancel
  }
}

function openReject(row) {
  current.value = row
  rejectComment.value = ''
  rejectVisible.value = true
}

async function doReject() {
  if (!rejectComment.value.trim()) return ElMessage.warning('Please provide reason')
  rejecting.value = true
  try {
    const res = await restockApi.reject(current.value.id, { comment: rejectComment.value })
    if (res.code === 200) {
      ElMessage.success('Rejected')
      rejectVisible.value = false
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } finally {
    rejecting.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>

