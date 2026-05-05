<template>
  <div class="page">
    <div class="page-header">
      <h1>Categories</h1>
      <el-button v-if="userStore.isAdmin" type="primary" @click="showAddDialog">
        <el-icon><Plus /></el-icon> Add Category
      </el-button>
    </div>
    
    <el-card>
      <el-table :data="categories" v-loading="loading" stripe>
        <el-table-column prop="id" label="ID" width="80" />
        <el-table-column prop="name" label="Name" />
        <el-table-column prop="description" label="Description" />
        <el-table-column label="Actions" width="120" v-if="userStore.isAdmin">
          <template #default="{ row }">
            <el-button size="small" @click="showEditDialog(row)">Edit</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
    
    <el-dialog v-model="dialogVisible" :title="isEdit ? 'Edit Category' : 'Add Category'" width="400px">
      <el-form :model="form" ref="formRef" label-width="100px">
        <el-form-item label="Name" prop="name" :rules="[{ required: true, message: 'Required' }]">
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
import { ElMessage } from 'element-plus'
import { supplyApi } from '../api/supply'
import { useUserStore } from '../stores/user'
import { Plus } from '@element-plus/icons-vue'

const userStore = useUserStore()
const loading = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const formRef = ref(null)
const categories = ref([])
const form = reactive({ id: null, name: '', description: '' })

onMounted(() => loadData())

async function loadData() {
  loading.value = true
  try {
    const res = await supplyApi.getCategories()
    if (res.code === 200) categories.value = res.data
  } finally {
    loading.value = false
  }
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
    const res = await supplyApi.createCategory(form)
    if (res.code === 200) {
      ElMessage.success('Success')
      dialogVisible.value = false
      loadData()
    }
  } catch (e) {
    ElMessage.error('Failed')
  }
}
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>
