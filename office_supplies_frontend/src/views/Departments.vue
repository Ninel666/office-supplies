<template>
  <div class="page">
    <div class="page-header">
      <h1>Departments</h1>
      <el-button type="primary" @click="showAddDialog"><el-icon><Plus /></el-icon> Add Department</el-button>
    </div>
    
    <el-card>
      <el-table :data="departments" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="name" label="Name" />
        <el-table-column prop="description" label="Description" />
        <el-table-column label="Actions" width="150">
          <template #default="{ row }">
            <el-button size="small" @click="showEditDialog(row)">Edit</el-button>
            <el-button size="small" type="danger" @click="handleDelete(row)">Delete</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
    
    <el-dialog v-model="dialogVisible" :title="isEdit ? 'Edit Department' : 'Add Department'" width="400px">
      <el-form :model="form" label-width="100px">
        <el-form-item label="Name" :rules="[{ required: true }]">
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="Description">
          <el-input v-model="form.description" type="textarea" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">Cancel</el-button>
        <el-button type="primary" @click="handleSubmit">Save</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { adminApi } from '../api/admin'
import { Plus } from '@element-plus/icons-vue'

const loading = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const departments = ref([])
const form = reactive({ id: null, name: '', description: '' })

onMounted(() => loadData())

async function loadData() {
  loading.value = true
  const res = await adminApi.getDepartments()
  if (res.code === 200) departments.value = res.data
  loading.value = false
}

function showAddDialog() {
  isEdit.value = false
  Object.assign(form, { id: null, name: '', description: '' })
  dialogVisible.value = true
}

function showEditDialog(row) {
  isEdit.value = true
  Object.assign(form, row)
  dialogVisible.value = true
}

async function handleSubmit() {
  try {
    const res = isEdit.value ? await adminApi.updateDepartment(form.id, form) : await adminApi.createDepartment(form)
    if (res.code === 200) {
      ElMessage.success('Success')
      dialogVisible.value = false
      loadData()
    }
  } catch (e) {
    ElMessage.error('Failed')
  }
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm('Delete this department?', 'Warning', { type: 'warning' })
    const res = await adminApi.deleteDepartment(row.id)
    if (res.code === 200) {
      ElMessage.success('Deleted')
      loadData()
    } else {
      ElMessage.error(res.message)
    }
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('Failed')
  }
}
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>
