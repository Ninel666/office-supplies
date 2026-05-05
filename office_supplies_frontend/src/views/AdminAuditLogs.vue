<template>
  <div class="page">
    <div class="page-header">
      <h1>Audit Logs</h1>
      <div class="subtitle">Key actions by admin / internal roles.</div>
    </div>

    <el-card>
      <div style="display:flex; gap:12px; align-items:center; margin-bottom: 12px; flex-wrap: wrap;">
        <el-input v-model="filters.keyword" placeholder="keyword (action/entity/detail)" style="width: 320px" clearable />
        <el-input v-model="filters.action" placeholder="action (exact)" style="width: 220px" clearable />
        <el-input v-model="filters.entity_type" placeholder="entity_type (exact)" style="width: 220px" clearable />
        <el-button type="primary" @click="load">Search</el-button>
      </div>

      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="created_at" label="When" width="180">
          <template #default="{ row }">{{ fmt(row.created_at) }}</template>
        </el-table-column>
        <el-table-column prop="actor_name" label="Actor" width="140" />
        <el-table-column prop="actor_role" label="Role" width="120" />
        <el-table-column prop="action" label="Action" width="200" />
        <el-table-column prop="entity_type" label="Entity" width="160" />
        <el-table-column prop="entity_id" label="ID" width="90" />
        <el-table-column prop="ip" label="IP" width="140" />
        <el-table-column prop="detail_json" label="Detail" min-width="220" show-overflow-tooltip />
      </el-table>

      <div style="display:flex; justify-content:flex-end; margin-top: 12px;">
        <el-pagination
          background
          layout="prev, pager, next"
          :page-size="perPage"
          :total="total"
          v-model:current-page="page"
          @current-change="load"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { adminApi } from '../api/admin'

const loading = ref(false)
const rows = ref([])
const total = ref(0)
const page = ref(1)
const perPage = 20

const filters = reactive({ keyword: '', action: '', entity_type: '' })

function fmt(s) {
  return s ? new Date(s).toLocaleString() : ''
}

async function load() {
  loading.value = true
  try {
    const res = await adminApi.listAuditLogs({
      page: page.value,
      per_page: perPage,
      keyword: filters.keyword || undefined,
      action: filters.action || undefined,
      entity_type: filters.entity_type || undefined
    })
    if (res.code === 200) {
      rows.value = res.data.list || []
      total.value = res.data.total || 0
    }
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

