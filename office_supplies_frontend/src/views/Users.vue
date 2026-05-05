<template>
  <div class="page">
    <div class="page-header">
      <h1>User Management</h1>
    </div>

    <!-- Filters -->
    <el-card class="filter-card">
      <el-row :gutter="16" align="middle">
        <el-col :span="6">
          <el-input v-model="filters.keyword" placeholder="Search name / username / email" clearable @keyup.enter="loadData" />
        </el-col>
        <el-col :span="5">
          <el-select v-model="filters.role" placeholder="All Roles" clearable @change="loadData">
            <el-option label="Employee"     value="employee" />
            <el-option label="Dept Manager" value="dept_manager" />
            <el-option label="Warehouse"    value="warehouse" />
            <el-option label="Purchaser"    value="purchaser" />
            <el-option label="Supplier"     value="supplier" />
            <el-option label="Admin"        value="admin" />
            <el-option label="Super Admin"  value="super_admin" />
          </el-select>
        </el-col>
        <el-col :span="5">
          <el-select v-model="filters.department_id" placeholder="All Departments" clearable @change="loadData">
            <el-option v-for="d in departments" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-col>
        <el-col :span="4">
          <el-button type="primary" @click="loadData">Search</el-button>
        </el-col>
      </el-row>
    </el-card>

    <el-card>
      <el-table :data="users" v-loading="loading" stripe>
        <el-table-column prop="username" label="Username" width="120" />
        <el-table-column prop="real_name" label="Name" width="120" />
        <el-table-column prop="email" label="Email" min-width="180" />
        <el-table-column prop="department_name" label="Department" width="130" />
        <el-table-column prop="role" label="Role" width="140">
          <template #default="{ row }">
            <el-tag :type="getRoleType(row.role)" size="small">{{ getRoleLabel(row.role) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="Status" width="90">
          <template #default="{ row }">
            <el-tag :type="row.is_active ? 'success' : 'danger'" size="small">
              {{ row.is_active ? 'Active' : 'Inactive' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="Actions" width="200" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="showEditDialog(row)">Edit</el-button>
            <el-button size="small" type="warning" @click="handleResetPwd(row)">Reset Pwd</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination
        v-model:current-page="pagination.page"
        :total="pagination.total"
        layout="total, prev, pager, next"
        @current-change="loadData"
        class="pagination"
      />
    </el-card>

    <!-- Edit Dialog -->
    <el-dialog v-model="dialogVisible" title="Edit User" width="500px">
      <el-form :model="form" label-width="120px">
        <el-form-item label="Username">
          <el-input v-model="form.username" disabled />
        </el-form-item>
        <el-form-item label="Name">
          <el-input v-model="form.real_name" />
        </el-form-item>
        <el-form-item label="Phone">
          <el-input v-model="form.phone" />
        </el-form-item>
        <el-form-item label="Department">
          <el-select v-model="form.department_id" style="width:100%">
            <el-option v-for="d in departments" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Role">
          <el-select v-model="form.role" style="width:100%">
            <el-option label="Employee"     value="employee" />
            <el-option label="Dept Manager" value="dept_manager" />
            <el-option label="Warehouse"    value="warehouse" />
            <el-option label="Purchaser"    value="purchaser" />
            <el-option label="Supplier"     value="supplier" />
            <el-option label="Admin"        value="admin" />
            <el-option label="Super Admin"  value="super_admin" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="form.role === 'supplier'" label="Supplier Company">
          <el-select v-model="form.supplier_id" placeholder="Select supplier" style="width:100%">
            <el-option v-for="s in suppliers" :key="s.id" :label="s.name" :value="s.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="Active">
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
import { ref, reactive, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { userApi } from '../api/user'
import { adminApi } from '../api/admin'
import { supplyApi } from '../api/supply'

const loading = ref(false)
const dialogVisible = ref(false)
const users = ref([])
const departments = ref([])
const suppliers = ref([])
const pagination = reactive({ page: 1, total: 0 })
const filters = reactive({ keyword: '', role: '', department_id: null })
const form = reactive({ id: null, username: '', real_name: '', phone: '', department_id: null, role: '', is_active: true })

onMounted(() => {
  loadData()
  loadDepartments()
  loadSuppliers()
})

async function loadData() {
  loading.value = true
  try {
    const res = await userApi.getList({
      page: pagination.page,
      keyword: filters.keyword || undefined,
      role: filters.role || undefined,
      department_id: filters.department_id || undefined
    })
    if (res.code === 200) {
      users.value = res.data.list
      pagination.total = res.data.total
    }
  } finally {
    loading.value = false
  }
}

async function loadDepartments() {
  const res = await adminApi.getDepartments()
  if (res.code === 200) departments.value = res.data
}

async function loadSuppliers() {
  const res = await supplyApi.getSuppliers({ per_page: 200 })
  if (res.code === 200) suppliers.value = res.data.list
}

function getRoleLabel(role) {
  const labels = {
    employee: 'Employee',
    dept_manager: 'Dept Manager',
    warehouse: 'Warehouse',
    purchaser: 'Purchaser',
    supplier: 'Supplier',
    admin: 'Admin',
    super_admin: 'Super Admin'
  }
  return labels[role] || role
}

function getRoleType(role) {
  const types = {
    employee: 'info',
    dept_manager: '',
    warehouse: 'success',
    purchaser: 'warning',
    supplier: '',
    admin: 'danger',
    super_admin: 'danger'
  }
  return types[role] || 'info'
}

function showEditDialog(row) {
  Object.assign(form, row)
  dialogVisible.value = true
}

async function handleSubmit() {
  try {
    const res = await userApi.update(form.id, form)
    if (res.code === 200) {
      ElMessage.success('Updated successfully')
      dialogVisible.value = false
      loadData()
    }
  } catch {
    ElMessage.error('Update failed')
  }
}

async function handleResetPwd(row) {
  try {
    await ElMessageBox.confirm(`Reset password for "${row.real_name}" to 123456?`, 'Confirm', { type: 'warning' })
    const res = await userApi.resetPassword(row.id, { new_password: '123456' })
    if (res.code === 200) ElMessage.success('Password reset to 123456')
  } catch (e) {
    if (e !== 'cancel') ElMessage.error('Failed')
  }
}
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
.filter-card { margin-bottom: 16px; }
.pagination { margin-top: 20px; display: flex; justify-content: flex-end; }
</style>