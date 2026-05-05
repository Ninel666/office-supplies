<template>
  <div class="page">
    <div class="page-header">
      <h1>Pending Approvals</h1>
    </div>
    
    <el-card>
      <el-table :data="requests" v-loading="loading" stripe>
        <el-table-column prop="request_no" label="Request No" width="160" />
        <el-table-column prop="requester_name" label="Requester" width="120" />
        <el-table-column prop="department_name" label="Department" width="120" />
        <el-table-column prop="purpose" label="Purpose" min-width="200" show-overflow-tooltip />
        <el-table-column prop="total_amount" label="Amount" width="100">
          <template #default="{ row }">¥{{ Number(row.total_amount ?? 0).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column prop="status_name" label="Status" width="140">
          <template #default="{ row }">
            <el-tag type="warning">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="Created" width="160">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="Actions" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="viewDetail(row)">View</el-button>
            <el-button size="small" type="success" @click="handleApprove(row)">Approve</el-button>
            <el-button size="small" type="danger" @click="handleReject(row)">Reject</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
    
    <!-- Reject Dialog -->
    <el-dialog v-model="rejectDialogVisible" title="Reject Request" width="400px">
      <el-form :model="rejectForm">
        <el-form-item label="Reason" :rules="[{ required: true }]">
          <el-input v-model="rejectForm.comment" type="textarea" :rows="3" placeholder="Please provide rejection reason" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="rejectDialogVisible = false">Cancel</el-button>
        <el-button type="danger" @click="confirmReject">Confirm Reject</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { procurementApi } from '../api/procurement'

const router = useRouter()
const loading = ref(false)
const requests = ref([])
const rejectDialogVisible = ref(false)
const currentRequest = ref(null)
const rejectForm = reactive({ comment: '' })

onMounted(() => loadData())

async function loadData() {
  loading.value = true
  try {
    const res = await procurementApi.getRequests({ pending_approval: true })
    if (res.code === 200) requests.value = res.data.list
  } finally {
    loading.value = false
  }
}

function formatDate(dateStr) {
  return dateStr ? new Date(dateStr).toLocaleDateString() : ''
}

function viewDetail(row) {
  router.push(`/requests/${row.id}`)
}

async function handleApprove(row) {
  try {
    await ElMessageBox.confirm('Approve this request?', 'Confirm')
    const res = await procurementApi.approve(row.id, { comment: 'Approved' })
    if (res.code === 200) {
      ElMessage.success('Approved')
      loadData()
    }
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('Failed')
  }
}

function handleReject(row) {
  currentRequest.value = row
  rejectForm.comment = ''
  rejectDialogVisible.value = true
}

async function confirmReject() {
  if (!rejectForm.comment) {
    ElMessage.warning('Please provide rejection reason')
    return
  }
  try {
    const res = await procurementApi.reject(currentRequest.value.id, rejectForm)
    if (res.code === 200) {
      ElMessage.success('Rejected')
      rejectDialogVisible.value = false
      loadData()
    }
  } catch (e) {
    ElMessage.error('Failed')
  }
}
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>
