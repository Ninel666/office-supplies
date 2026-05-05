<template>
  <div class="requests-page">
    <div class="page-header">
      <h1>{{ pageTitle }}</h1>
      <el-button type="primary" @click="$router.push('/requests/new')">
        <el-icon><Plus /></el-icon> New Request
      </el-button>
    </div>
    
    <!-- Filters -->
    <el-card class="filter-card">
      <el-form :inline="true" :model="filters">
        <el-form-item label="Status">
          <el-select v-model="filters.status" placeholder="All Status" clearable>
            <el-option label="Submitted" :value="0" />
            <el-option label="Department Review" :value="10" />
            <el-option label="Admin Review" :value="20" />
            <el-option label="Await warehouse pickup" :value="40" />
            <el-option label="In transit (legacy)" :value="50" />
            <el-option label="Received & stocked" :value="70" />
            <el-option label="Issued / closed" :value="90" />
            <el-option label="Completed (legacy)" :value="30" />
            <el-option label="Rejected" :value="-1" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="showMyOnlyToggle" label="Scope">
          <el-switch
            v-model="filters.my_requests"
            active-text="My requests only"
            inactive-text="Organization"
            @change="loadData"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadData">Search</el-button>
        </el-form-item>
      </el-form>
    </el-card>
    
    <!-- Table -->
    <el-card>
      <el-table :data="requests" v-loading="loading" stripe>
        <el-table-column prop="request_no" label="Request No" width="160" />
        <el-table-column v-if="!filters.my_requests" prop="requester_name" label="Requester" width="120" />
        <el-table-column v-if="!filters.my_requests" prop="department_name" label="Department" width="120" />
        <el-table-column prop="purpose" label="Purpose" min-width="200" show-overflow-tooltip />
        <el-table-column prop="total_amount" label="Total Amount" width="120">
          <template #default="{ row }">
            ¥{{ row.total_amount.toFixed(2) }}
          </template>
        </el-table-column>
        <el-table-column prop="status_name" label="Status" width="140">
          <template #default="{ row }">
            <el-tag :type="getStatusType(row.status)">{{ row.status_name }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="priority" label="Priority" width="100">
          <template #default="{ row }">
            <el-tag :type="getPriorityType(row.priority)" size="small">{{ row.priority }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="Created At" width="180">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="Actions" width="150" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="$router.push(`/requests/${row.id}`)">View</el-button>
            <el-button
              v-if="canCancelAsRequester(row)"
              size="small"
              type="danger"
              @click="handleCancel(row)"
            >Cancel</el-button>
          </template>
        </el-table-column>
      </el-table>
      
      <!-- Pagination -->
      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.per_page"
          :total="pagination.total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          @size-change="loadData"
          @current-change="loadData"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { procurementApi } from '../api/procurement'
import { Plus } from '@element-plus/icons-vue'
import { useUserStore } from '../stores/user'

const userStore = useUserStore()
const loading = ref(false)
const requests = ref([])

// Only employees default to "my requests". Admins, managers, warehouse, etc. need the full list
// (e.g. warehouse-submitted PRs waiting at Admin Review / status 20).
const filters = reactive({
  status: null,
  my_requests: userStore.user?.role === 'employee'
})

const showMyOnlyToggle = computed(() => userStore.user?.role !== 'employee')
const pageTitle = computed(() =>
  filters.my_requests ? 'My Procurement Requests' : 'Procurement Requests (organization)'
)

function canCancelAsRequester(row) {
  const uid = userStore.user?.id
  if (!uid || row.requester_id !== uid) return false
  return row.status === 10 || row.status === 20
}

const pagination = reactive({
  page: 1,
  per_page: 20,
  total: 0
})

onMounted(() => {
  loadData()
})

async function loadData() {
  loading.value = true
  try {
    const params = {
      page: pagination.page,
      per_page: pagination.per_page
    }
    if (filters.status != null && filters.status !== '') params.status = filters.status
    if (filters.my_requests) params.my_requests = true

    const res = await procurementApi.getRequests(params)
    if (res.code === 200) {
      requests.value = res.data.list
      pagination.total = res.data.total
    }
  } catch (error) {
    ElMessage.error('Failed to load requests')
  } finally {
    loading.value = false
  }
}

function getStatusType(status) {
  const types = {
    0: 'info',
    10: 'warning',
    20: 'warning',
    30: 'success',
    40: 'primary',
    50: 'warning',
    70: 'primary',
    90: 'success',
    '-1': 'danger'
  }
  return types[status] || 'info'
}

function getPriorityType(priority) {
  const types = {
    low: 'info',
    medium: '',
    high: 'warning',
    urgent: 'danger'
  }
  return types[priority] || ''
}

function formatDate(dateStr) {
  if (!dateStr) return ''
  return new Date(dateStr).toLocaleString()
}

async function handleCancel(row) {
  try {
    await ElMessageBox.confirm('Are you sure to cancel this request?', 'Warning', {
      type: 'warning'
    })
    
    const res = await procurementApi.cancel(row.id)
    if (res.code === 200) {
      ElMessage.success('Request cancelled')
      loadData()
    } else {
      ElMessage.error(res.message)
    }
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('Cancel failed')
    }
  }
}
</script>

<style scoped>
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.page-header h1 {
  margin: 0;
  color: #333;
}

.filter-card {
  margin-bottom: 20px;
}

.pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}
</style>
