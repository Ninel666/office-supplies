<template>
  <div class="page">
    <div class="page-header">
      <h1>Supplier Product Requests</h1>
    </div>

    <el-card class="filter-card">
      <el-form :inline="true">
        <el-form-item label="Status">
          <el-select v-model="filters.status" clearable placeholder="All" @change="load">
            <el-option label="Pending" value="pending" />
            <el-option label="Approved" value="approved" />
            <el-option label="Rejected" value="rejected" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="load">Refresh</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="supplier_name" label="Supplier" width="160" />
        <el-table-column prop="name" label="Name" min-width="200" show-overflow-tooltip />
        <el-table-column prop="category_name" label="Category" width="140" />
        <el-table-column prop="unit" label="Unit" width="90" />
        <el-table-column prop="unit_price" label="Price" width="110">
          <template #default="{ row }">¥{{ Number(row.unit_price ?? 0).toFixed(2) }}</template>
        </el-table-column>
        <el-table-column label="Image" width="90">
          <template #default="{ row }">
            <el-image
              v-if="row.image_url"
              :src="row.image_url"
              style="width:48px;height:48px;border-radius:8px"
              fit="cover"
              :preview-src-list="[row.image_url]"
              preview-teleported
            />
          </template>
        </el-table-column>
        <el-table-column prop="status" label="Status" width="110">
          <template #default="{ row }">
            <el-tag :type="row.status === 'approved' ? 'success' : (row.status === 'rejected' ? 'danger' : 'warning')" size="small">
              {{ row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="admin_comment" label="Admin Comment" min-width="200" show-overflow-tooltip />
        <el-table-column prop="created_at" label="Created" width="170">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column label="Actions" width="220" fixed="right">
          <template #default="{ row }">
            <el-button v-if="row.status === 'pending'" type="success" size="small" @click="approve(row)">Approve</el-button>
            <el-button v-if="row.status === 'pending'" type="danger" size="small" @click="openReject(row)">Reject</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="rejectVisible" title="Reject Request" width="460px">
      <el-form :model="rejectForm" label-width="120px">
        <el-form-item label="Reason" required>
          <el-input v-model="rejectForm.admin_comment" type="textarea" :rows="3" placeholder="Why is it rejected?" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="rejectVisible = false">Cancel</el-button>
        <el-button type="danger" :loading="rejectSubmitting" @click="reject">Reject</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi } from '../api/admin'

const loading = ref(false)
const rows = ref([])
const filters = reactive({ status: 'pending' })

const rejectVisible = ref(false)
const rejectSubmitting = ref(false)
const rejectTarget = ref(null)
const rejectForm = reactive({ admin_comment: '' })

onMounted(() => load())

function formatDate(iso) {
  return iso ? new Date(iso).toLocaleString() : ''
}

async function load() {
  loading.value = true
  try {
    const res = await adminApi.getSupplierProductRequests({ status: filters.status || undefined })
    if (res.code === 200) rows.value = res.data || []
  } finally {
    loading.value = false
  }
}

async function approve(row) {
  try {
    await ElMessageBox.confirm(`Approve "${row.name}" and create a Supply item?`, 'Confirm', { type: 'warning' })
    const res = await adminApi.approveSupplierProductRequest(row.id, {})
    if (res.code === 200) {
      ElMessage.success('Approved')
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('Failed')
  }
}

function openReject(row) {
  rejectTarget.value = row
  rejectForm.admin_comment = ''
  rejectVisible.value = true
}

async function reject() {
  if (!rejectForm.admin_comment) return ElMessage.error('Please enter a reason')
  rejectSubmitting.value = true
  try {
    const res = await adminApi.rejectSupplierProductRequest(rejectTarget.value.id, { admin_comment: rejectForm.admin_comment })
    if (res.code === 200) {
      ElMessage.success('Rejected')
      rejectVisible.value = false
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    const msg = e?.response?.data?.message
    ElMessage.error(msg || 'Failed')
  } finally {
    rejectSubmitting.value = false
  }
}
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-header h1 { margin: 0; color: #333; }
.filter-card { margin-bottom: 16px; }
</style>

