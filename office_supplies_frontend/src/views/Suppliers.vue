<template>
  <div class="page">
    <div class="page-header">
      <h1>Suppliers</h1>
      <el-button v-if="userStore.isPurchaser" type="primary" @click="showAddDialog">
        <el-icon><Plus /></el-icon> Add Supplier
      </el-button>
    </div>
    
    <el-card>
      <div style="display:flex; gap:12px; align-items:center; margin-bottom: 12px;">
        <el-select v-model="filters.category_id" placeholder="Category" clearable style="width: 220px" @change="loadData">
          <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
        </el-select>
        <el-button @click="loadData">Refresh</el-button>
      </div>
      <el-table :data="suppliers" v-loading="loading" stripe>
        <el-table-column prop="name" label="Name" min-width="150" />
        <el-table-column prop="category_name" label="Category" width="160" />
        <el-table-column prop="contact_person" label="Contact Person" width="140" />
        <el-table-column prop="phone" label="Phone" width="140" />
        <el-table-column prop="email" label="Email" width="180" />
        <el-table-column prop="address" label="Address" min-width="200" show-overflow-tooltip />
        <el-table-column label="Status" width="100">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'">{{ row.is_active ? 'Active' : 'Inactive' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="Actions" width="100" v-if="canManageAnySupplier">
          <template #default="{ row }">
            <el-button
              v-if="userStore.isAdmin || row.created_by_id === userStore.user?.id"
              size="small"
              @click="showEditDialog(row)"
            >
              Edit
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
    
    <el-dialog v-model="dialogVisible" :title="isEdit ? 'Edit Supplier' : 'Add Supplier'" width="500px">
      <el-form :model="form" ref="formRef" label-width="120px">
        <el-form-item label="Name" :rules="[{ required: true, message: 'Required' }]">
          <el-input v-model="form.name" />
        </el-form-item>
        <el-form-item label="Category">
          <el-select v-model="form.category_id" placeholder="Optional" clearable style="width: 100%">
            <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Contact Person">
          <el-input v-model="form.contact_person" />
        </el-form-item>
        <el-form-item label="Phone">
          <el-input v-model="form.phone" />
        </el-form-item>
        <el-form-item label="Email">
          <el-input v-model="form.email" />
        </el-form-item>
        <el-form-item label="Address">
          <el-input v-model="form.address" type="textarea" />
        </el-form-item>
        <el-form-item label="Active" v-if="isEdit">
          <el-switch v-model="form.is_active" />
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
import { ref, reactive, onMounted, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { supplyApi } from '../api/supply'
import { useUserStore } from '../stores/user'
import { Plus } from '@element-plus/icons-vue'

const userStore = useUserStore()
/** Admin can edit any row; purchaser can edit only rows they created (backend enforces). */
const canManageAnySupplier = computed(() => userStore.isPurchaser)
const loading = ref(false)
const dialogVisible = ref(false)
const isEdit = ref(false)
const formRef = ref(null)
const suppliers = ref([])
const categories = ref([])
const filters = reactive({ category_id: null })
const form = reactive({ id: null, name: '', category_id: null, contact_person: '', phone: '', email: '', address: '', is_active: true })

onMounted(() => {
  loadCategories()
  loadData()
})

async function loadCategories() {
  const res = await supplyApi.listSupplierCategories()
  if (res.code === 200) categories.value = res.data || []
}

async function loadData() {
  loading.value = true
  try {
    const res = await supplyApi.getSuppliers({ per_page: 100, category_id: filters.category_id || undefined })
    if (res.code === 200) suppliers.value = res.data.list
  } finally {
    loading.value = false
  }
}

function showAddDialog() {
  isEdit.value = false
  Object.assign(form, { id: null, name: '', category_id: null, contact_person: '', phone: '', email: '', address: '', is_active: true })
  dialogVisible.value = true
}

function showEditDialog(row) {
  isEdit.value = true
  Object.assign(form, row)
  dialogVisible.value = true
}

async function handleSubmit() {
  try {
    const res = isEdit.value ? await supplyApi.updateSupplier(form.id, form) : await supplyApi.createSupplier(form)
    if (res.code === 200) {
      ElMessage.success('Success')
      dialogVisible.value = false
      loadData()
    }
  } catch (e) {
    const backendMsg = e?.response?.data?.message || e?.response?.data?.error
    ElMessage.error(backendMsg || e?.message || 'Failed')
  }
}
</script>

<style scoped>
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>
