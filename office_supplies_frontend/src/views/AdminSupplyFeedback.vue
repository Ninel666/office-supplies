<template>
  <div class="page">
    <div class="page-header">
      <h1>Product Feedback</h1>
      <div class="subtitle">Employee feedback on catalog supplies (quality, issues, suggestions).</div>
    </div>

    <el-card class="filter-card">
      <el-form :inline="true">
        <el-form-item label="Supply name">
          <el-input v-model="filters.keyword" placeholder="Search" clearable style="width: 200px" @clear="load" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="load">Search</el-button>
          <el-button @click="resetFilters">Reset</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="created_at" label="When" width="170">
          <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
        </el-table-column>
        <el-table-column prop="supply_name" label="Supply" min-width="180" show-overflow-tooltip />
        <el-table-column prop="user_real_name" label="User" width="120" show-overflow-tooltip />
        <el-table-column prop="department_name" label="Department" width="130" show-overflow-tooltip />
        <el-table-column label="Rating" width="90">
          <template #default="{ row }">{{ row.rating != null ? row.rating + ' / 5' : '—' }}</template>
        </el-table-column>
        <el-table-column prop="comment" label="Comment" min-width="240" show-overflow-tooltip />
      </el-table>
      <div class="pagination">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.per_page"
          :total="pagination.total"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next"
          @size-change="load"
          @current-change="load"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { adminApi } from '../api/admin'

const loading = ref(false)
const rows = ref([])

const filters = reactive({
  keyword: ''
})

const pagination = reactive({
  page: 1,
  per_page: 20,
  total: 0
})

onMounted(() => load())

function formatDate(iso) {
  if (!iso) return ''
  return new Date(iso).toLocaleString()
}

function resetFilters() {
  filters.keyword = ''
  pagination.page = 1
  load()
}

async function load() {
  loading.value = true
  try {
    const res = await adminApi.getSupplyFeedback({
      page: pagination.page,
      per_page: pagination.per_page,
      keyword: filters.keyword || undefined
    })
    if (res.code === 200) {
      const d = res.data || {}
      rows.value = d.list || []
      pagination.total = d.total ?? 0
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch {
    ElMessage.error('Failed to load')
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.page-header { margin-bottom: 16px; }
.page-header h1 { margin: 0; color: #333; }
.subtitle { color: #666; margin-top: 6px; font-size: 14px; }
.filter-card { margin-bottom: 16px; }
.pagination { margin-top: 16px; display: flex; justify-content: flex-end; }
</style>
