<template>
  <div class="auth-container">
    <div class="auth-box">
      <h1>Forgot password</h1>
      <p class="hint">Enter the email you registered with. We will issue a one-time reset token.</p>

      <el-form :model="form" :rules="rules" ref="formRef" @submit.prevent="submit">
        <el-form-item prop="email">
          <el-input
            v-model="form.email"
            placeholder="Email"
            prefix-icon="Message"
            size="large"
            type="email"
            autocomplete="email"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="loading" size="large" style="width: 100%" @click="submit">
            Send reset instructions
          </el-button>
        </el-form-item>
      </el-form>

      <el-alert
        v-if="tokenHint"
        type="success"
        :closable="false"
        show-icon
        class="token-alert"
        title="Development mode: copy this token"
      >
        <p class="token-text">{{ tokenHint }}</p>
        <el-button size="small" @click="copyToken">Copy token</el-button>
        <el-button type="primary" size="small" @click="goReset">Go to reset page</el-button>
      </el-alert>

      <div class="footer-links">
        <router-link to="/login">Back to login</router-link>
        <span class="sep">·</span>
        <router-link to="/register">Register</router-link>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { authApi } from '../api/auth'

const router = useRouter()
const formRef = ref(null)
const loading = ref(false)
const tokenHint = ref('')
const form = reactive({ email: '' })

const rules = {
  email: [
    { required: true, message: 'Please enter email', trigger: 'blur' },
    { type: 'email', message: 'Invalid email', trigger: 'blur' }
  ]
}

async function submit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    loading.value = true
    tokenHint.value = ''
    try {
      const res = await authApi.forgotPassword({ email: form.email.trim() })
      if (res.code === 200) {
        if (res.data?.reset_token) {
          tokenHint.value = res.data.reset_token
          ElMessage.success(res.message || 'Reset token issued')
        } else {
          ElMessage.info(res.message || 'If this email is registered, check your inbox.')
        }
      } else {
        ElMessage.error(res.message || 'Request failed')
      }
    } catch (e) {
      const msg = e?.response?.data?.message
      ElMessage.error(msg || 'Request failed')
    } finally {
      loading.value = false
    }
  })
}

function copyToken() {
  if (!tokenHint.value) return
  navigator.clipboard.writeText(tokenHint.value).then(
    () => ElMessage.success('Copied'),
    () => ElMessage.warning('Copy failed — select and copy manually')
  )
}

function goReset() {
  router.push({ path: '/reset-password', query: tokenHint.value ? { token: tokenHint.value } : {} })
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
.token-alert {
  margin-top: 16px;
}
.token-text {
  word-break: break-all;
  font-family: monospace;
  font-size: 12px;
  margin: 8px 0;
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
