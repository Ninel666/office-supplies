<template>
  <div class="register-container">
    <div class="register-box">
      <h1>Office Supplies Management</h1>
      <h2>Register</h2>
      
      <el-form :model="form" :rules="rules" ref="formRef">
        <el-form-item prop="username">
          <el-input v-model="form.username" placeholder="Username" prefix-icon="User" size="large" />
        </el-form-item>
        
        <el-form-item prop="email">
          <el-input v-model="form.email" placeholder="Email" prefix-icon="Message" size="large" />
        </el-form-item>
        
        <el-form-item prop="real_name">
          <el-input v-model="form.real_name" placeholder="Full Name" prefix-icon="UserFilled" size="large" />
        </el-form-item>
        
        <el-form-item prop="phone">
          <el-input v-model="form.phone" placeholder="Phone (optional)" prefix-icon="Phone" size="large" />
        </el-form-item>

        <el-form-item prop="role">
          <el-select v-model="form.role" placeholder="Select Role" size="large" style="width: 100%">
            <el-option label="Employee" value="employee" />
            <el-option label="Department Manager" value="dept_manager" />
            <el-option label="Warehouse Staff" value="warehouse" />
            <el-option label="Purchaser" value="purchaser" />
            <el-option label="Supplier (Vendor)" value="supplier" />
            <el-option label="Admin" value="admin" />
            <el-option label="Super Admin" value="super_admin" />
          </el-select>
        </el-form-item>

        <el-form-item
          v-if="form.role === 'employee' || form.role === 'dept_manager'"
          prop="department_id"
        >
          <el-select
            v-model="form.department_id"
            placeholder="Select Company Department"
            size="large"
            style="width: 100%"
          >
            <el-option v-for="dept in departments" :key="dept.id" :label="dept.name" :value="dept.id" />
          </el-select>
        </el-form-item>

        <el-form-item v-if="form.role === 'supplier'" prop="supplier_company_name">
          <el-input
            v-model="form.supplier_company_name"
            placeholder="Supplier Company Name"
            prefix-icon="OfficeBuilding"
            size="large"
          />
        </el-form-item>

        <el-form-item v-if="form.role === 'supplier'" prop="invite_code">
          <el-input v-model="form.invite_code" placeholder="Supplier Invite Code" prefix-icon="Key" size="large" />
        </el-form-item>
        
        <el-form-item prop="password">
          <el-input v-model="form.password" type="password" placeholder="Password" prefix-icon="Lock" size="large" show-password />
        </el-form-item>
        
        <el-form-item prop="confirmPassword">
          <el-input v-model="form.confirmPassword" type="password" placeholder="Confirm Password" prefix-icon="Lock" size="large" show-password />
        </el-form-item>
        
        <el-form-item>
          <el-button type="primary" :loading="loading" @click="handleRegister" size="large" style="width: 100%">
            Register
          </el-button>
        </el-form-item>
      </el-form>
      
      <div class="login-link">
        Already have an account? 
        <router-link to="/login">Login</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi } from '../api/auth'
import { adminApi } from '../api/admin'

const router = useRouter()
const formRef = ref(null)
const loading = ref(false)
const departments = ref([])

const form = reactive({
  username: '',
  email: '',
  real_name: '',
  phone: '',
  department_id: null,
  role: 'employee',
  supplier_company_name: '',
  invite_code: '',
  password: '',
  confirmPassword: ''
})

const validateConfirmPassword = (rule, value, callback) => {
  if (value !== form.password) {
    callback(new Error('Passwords do not match'))
  } else {
    callback()
  }
}

const validateDepartmentId = (rule, value, callback) => {
  if ((form.role === 'employee' || form.role === 'dept_manager') && !value) {
    callback(new Error('Company Department is required'))
  } else {
    callback()
  }
}

watch(
  () => form.role,
  (role) => {
    if (role !== 'employee' && role !== 'dept_manager') {
      form.department_id = null
    }
    if (role !== 'supplier') {
      form.supplier_company_name = ''
      form.invite_code = ''
    }
  }
)

const rules = {
  username: [{ required: true, message: 'Please enter username', trigger: 'blur' }],
  email: [
    { required: true, message: 'Please enter email', trigger: 'blur' },
    { type: 'email', message: 'Please enter valid email', trigger: 'blur' }
  ],
  real_name: [{ required: true, message: 'Please enter full name', trigger: 'blur' }],
  role: [{ required: true, message: 'Please select role', trigger: 'change' }],
  department_id: [{ validator: validateDepartmentId, trigger: 'change' }],
  supplier_company_name: [{
    validator: (rule, value, callback) => {
      if (form.role === 'supplier' && !value) callback(new Error('Supplier company name is required'))
      else callback()
    },
    trigger: 'blur'
  }],
  invite_code: [{
    validator: (rule, value, callback) => {
      if (form.role === 'supplier' && !value) callback(new Error('Invite code is required'))
      else callback()
    },
    trigger: 'blur'
  }],
  password: [
    { required: true, message: 'Please enter password', trigger: 'blur' },
    { min: 6, message: 'Password must be at least 6 characters', trigger: 'blur' }
  ],
  confirmPassword: [
    { required: true, message: 'Please confirm password', trigger: 'blur' },
    { validator: validateConfirmPassword, trigger: 'blur' }
  ]
}

onMounted(async () => {
  try {
    const res = await authApi.getDepartments()
    if (res.code === 200) {
      departments.value = res.data
    }
  } catch (error) {
    console.error('Failed to load departments')
  }
})

async function handleRegister() {
  if (!formRef.value) return
  
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    
    loading.value = true
    try {
      const { confirmPassword, ...data } = form
      const res = await authApi.register(data)
      if (res.code === 200) {
        ElMessage.success('Registration successful, please login')
        router.push('/login')
      } else {
        ElMessage.error(res.message || 'Registration failed')
      }
    } catch (error) {
      ElMessage.error('Registration failed')
    } finally {
      loading.value = false
    }
  })
}
</script>

<style scoped>
.register-container {
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  padding: 20px;
}

.register-box {
  width: 450px;
  padding: 40px;
  background: white;
  border-radius: 10px;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.2);
}

.register-box h1 {
  text-align: center;
  color: #333;
  margin-bottom: 10px;
  font-size: 24px;
}

.register-box h2 {
  text-align: center;
  color: #666;
  margin-bottom: 30px;
  font-weight: normal;
}

.login-link {
  text-align: center;
  color: #666;
  margin-top: 20px;
}

.login-link a {
  color: #667eea;
  text-decoration: none;
}
</style>
