<template>
  <div class="page">
    <div class="page-header">
      <h1>Product Feedback</h1>
      <div class="subtitle">Feedback from internal users on items you supply.</div>
    </div>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="created_at" label="When" width="180">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column prop="supply_name" label="Supply" width="180" />
        <el-table-column prop="rating" label="★" width="70">
          <template #default="{ row }">{{ row.rating ?? '—' }}</template>
        </el-table-column>
        <el-table-column prop="department_name" label="Department" width="140" />
        <el-table-column prop="user_real_name" label="Reporter" width="140" />
        <el-table-column prop="comment" label="Comment" min-width="220" show-overflow-tooltip />
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { supplyApi } from '../api/supply'

const loading = ref(false)
const rows = ref([])

function fmt(s) {
  return s ? new Date(s).toLocaleString() : ''
}

async function load() {
  loading.value = true
  try {
    const res = await supplyApi.supplierListFeedback({ page: 1, per_page: 100 })
    if (res.code === 200) rows.value = res.data.list || []
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
.subtitle { color: #666; font-size: 12px; margin-top: 6px; }
</style>

