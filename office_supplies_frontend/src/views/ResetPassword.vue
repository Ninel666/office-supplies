<template>
  <div class="auth-container">
    <div class="auth-box">
      <h1>Set new password</h1>
      <p class="hint">Paste the reset token from your email (or from the screen in demo mode), then choose a new password.</p>

      <el-form :model="form" :rules="rules" ref="formRef" @submit.prevent="submit">
        <el-form-item prop="token" label="Token">
          <el-input v-model="form.token" type="textarea" :rows="3" placeholder="Paste reset token here" />
        </el-form-item>
        <el-form-item prop="new_password">
          <el-input
            v-model="form.new_password"
            type="password"
            placeholder="New password (min 6 characters)"
            prefix-icon="Lock"
            size="large"
            show-password
            autocomplete="new-password"
          />
        </el-form-item>
        <el-form-item prop="confirm_password">
          <el-input
            v-model="form.confirm_password"
            type="password"
            placeholder="Confirm new password"
            prefix-icon="Lock"
            size="large"
            show-password
            autocomplete="new-password"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" size="large" style="width: 100%" @click="submit">
            Reset password
          </el-button>
        </el-form-item>
      </el-form>

      <div class="footer-links">
        <router-link to="/login">Back to login</router-link>
        <span class="sep">·</span>
        <router-link to="/forgot-password">Request new token</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi } from '../api/auth'

const route = useRoute()
const router = useRouter()
const formRef = ref(null)
const loading = ref(false)

const form = reactive({
  token: '',
  new_password: '',
  confirm_password: ''
})

const validateConfirm = (rule, value, callback) => {
  if (value !== form.new_password) callback(new Error('Passwords do not match'))
  else callback()
}

const rules = {
  token: [{ required: true, message: 'Reset token is required', trigger: 'blur' }],
  new_password: [
    { required: true, message: 'Required', trigger: 'blur' },
    { min: 6, message: 'At least 6 characters', trigger: 'blur' }
  ],
  confirm_password: [
    { required: true, message: 'Required', trigger: 'blur' },
    { validator: validateConfirm, trigger: 'blur' }
  ]
}

onMounted(() => {
  const q = route.query.token
  if (typeof q === 'string' && q) form.token = q
})

async function submit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    loading.value = true
    try {
      const res = await authApi.resetPassword({
        token: form.token.trim(),
        new_password: form.new_password
      })
      if (res.code === 200) {
        ElMessage.success(res.message || 'Password updated')
        router.push('/login')
      } else {
        ElMessage.error(res.message || 'Failed')
      }
    } catch (e) {
      const msg = e?.response?.data?.message
      ElMessage.error(msg || 'Failed')
    } finally {
      loading.value = false
    }
  })
}
</script>

<style scoped>
.auth-container {
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}
.auth-box {
  width: 420px;
  padding: 40px;
  background: white;
  border-radius: 10px;
  box-shadow: 0 10px 40px rgba(0, 0, 0, 0.2);
}
.auth-box h1 {
  text-align: center;
  color: #333;
  margin: 0 0 12px;
  font-size: 22px;
}
.hint {
  color: #666;
  font-size: 13px;
  margin: 0 0 24px;
  line-height: 1.5;
}
.footer-links {
  text-align: center;
  margin-top: 20px;
  color: #666;
  font-size: 14px;
}
.footer-links a {
  color: #667eea;
  text-decoration: none;
}
.sep {
  margin: 0 8px;
  color: #ccc;
}
</style>
