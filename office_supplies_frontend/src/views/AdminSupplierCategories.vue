<template>
  <div class="page">
    <div class="page-header">
      <h1>Supplier Categories</h1>
      <el-button type="primary" @click="openCreate">Add Category</el-button>
    </div>

    <el-card>
      <el-table :data="rows" v-loading="loading" stripe>
        <el-table-column prop="name" label="Name" width="200" />
        <el-table-column prop="description" label="Description" min-width="240" show-overflow-tooltip />
        <el-table-column label="Active" width="120">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'">{{ row.is_active ? 'Active' : 'Inactive' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="Actions" width="160" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openEdit(row)">Edit</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="dialogVisible" :title="isEdit ? 'Edit Category' : 'Add Category'" width="520px">
      <el-form label-width="120px">
        <el-form-item label="Name" required>
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="Description">
          <el-input v-model="form.description" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="Active">
          <el-switch v-model="form.is_active" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">Cancel</el-button>
        <el-button type="primary" :loading="submitting" @click="submit">Save</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { supplyApi } from '../api/supply'

const loading = ref(false)
const rows = ref([])

const dialogVisible = ref(false)
const isEdit = ref(false)
const submitting = ref(false)
const form = reactive({ id: null, name: '', description: '', is_active: true })

async function load() {
  loading.value = true
  try {
    const res = await supplyApi.listSupplierCategories()
    if (res.code === 200) rows.value = res.data || []
  } finally {
    loading.value = false
  }
}

function openCreate() {
  isEdit.value = false
  Object.assign(form, { id: null, name: '', description: '', is_active: true })
  dialogVisible.value = true
}

function openEdit(row) {
  isEdit.value = true
  Object.assign(form, { id: row.id, name: row.name, description: row.description || '', is_active: !!row.is_active })
  dialogVisible.value = true
}

async function submit() {
  if (!form.name.trim()) return ElMessage.warning('Name is required')
  submitting.value = true
  try {
    const body = { name: form.name.trim(), description: form.description, is_active: form.is_active }
    const res = isEdit.value
      ? await supplyApi.updateSupplierCategory(form.id, body)
      : await supplyApi.createSupplierCategory(body)
    if (res.code === 200) {
      ElMessage.success('Saved')
      dialogVisible.value = false
      load()
    } else {
      ElMessage.error(res.message || 'Failed')
    }
  } catch (e) {
    ElMessage.error(e?.response?.data?.message || 'Failed')
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>

