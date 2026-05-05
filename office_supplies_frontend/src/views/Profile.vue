<template>
  <div class="page">
    <div class="page-header">
      <h1>My Profile</h1>
    </div>
    
    <el-row :gutter="20">
      <el-col :span="12">
        <el-card>
          <template #header><span>Profile Information</span></template>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="Username">{{ user?.username }}</el-descriptions-item>
            <el-descriptions-item label="Name">{{ user?.real_name }}</el-descriptions-item>
            <el-descriptions-item label="Email">{{ user?.email }}</el-descriptions-item>
            <el-descriptions-item label="Phone">{{ user?.phone || 'N/A' }}</el-descriptions-item>
            <el-descriptions-item label="Department">{{ user?.department_name || 'N/A' }}</el-descriptions-item>
            <el-descriptions-item label="Role">
              <el-tag>{{ user?.role }}</el-tag>
            </el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
      
      <el-col :span="12">
        <el-card>
          <template #header><span>Change Password</span></template>
          <el-form :model="pwdForm" :rules="pwdRules" ref="pwdFormRef" label-width="140px">
            <el-form-item label="Current Password" prop="old_password">
              <el-input v-model="pwdForm.old_password" type="password" show-password />
            </el-form-item>
            <el-form-item label="New Password" prop="new_password">
              <el-input v-model="pwdForm.new_password" type="password" show-password />
            </el-form-item>
            <el-form-item label="Confirm Password" prop="confirm_password">
              <el-input v-model="pwdForm.confirm_password" type="password" show-password />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="handleChangePassword" :loading="loading">Change Password</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, reactive, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { useUserStore } from '../stores/user'
import { authApi } from '../api/auth'

const userStore = useUserStore()
const user = computed(() => userStore.user)
const loading = ref(false)
const pwdFormRef = ref(null)

const pwdForm = reactive({
  old_password: '',
  new_password: '',
  confirm_password: ''
})

const validateConfirm = (rule, value, callback) => {
  if (value !== pwdForm.new_password) callback(new Error('Passwords do not match'))
  else callback()
}

const pwdRules = {
  old_password: [{ required: true, message: 'Required', trigger: 'blur' }],
  new_password: [{ required: true, message: 'Required', trigger: 'blur' }, { min: 6, message: 'Min 6 characters', trigger: 'blur' }],
  confirm_password: [{ required: true, message: 'Required', trigger: 'blur' }, { validator: validateConfirm, trigger: 'blur' }]
}

async function handleChangePassword() {
  await pwdFormRef.value.validate(async (valid) => {
    if (!valid) return
    loading.value = true
    try {
      const res = await authApi.changePassword({
        old_password: pwdForm.old_password,
        new_password: pwdForm.new_password
      })
      if (res.code === 200) {
        ElMessage.success('Password changed successfully')
        pwdForm.old_password = ''
        pwdForm.new_password = ''
        pwdForm.confirm_password = ''
      } else {
        ElMessage.error(res.message)
      }
    } catch {
      // HTTP errors are already shown by src/api/index.js interceptor (single toast, no URL suffix).
    } finally {
      loading.value = false
    }
  })
}
</script>

<style scoped>
.page-header { margin-bottom: 20px; }
.page-header h1 { margin: 0; color: #333; }
</style>
