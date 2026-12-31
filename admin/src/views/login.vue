<template>
  <main class="login-page">
    <section class="login-card">
      <img src="@/assets/logo/logo.svg" alt="" width="42" height="42">
      <h1>ielts学习站管理后台</h1>
      <p>请使用管理员账号登录</p>
      <el-form label-position="top" @submit.prevent="login">
        <el-form-item label="管理员账号"><el-input v-model="username" autocomplete="username" maxlength="50" required /></el-form-item>
        <el-form-item label="密码"><el-input v-model="password" type="password" autocomplete="current-password" show-password maxlength="128" required /></el-form-item>
        <el-button type="primary" native-type="submit" :loading="loading" style="width:100%">登录</el-button>
      </el-form>
      <a href="/" class="back-link">返回学习站</a>
    </section>
  </main>
</template>
<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { request } from '@/utils/request'
import { setToken } from '@/utils/auth'
import usePermissionStore from '@/store/modules/permission'
const username = ref('')
const password = ref('')
const loading = ref(false)
const router = useRouter()
async function login() {
  if (loading.value || !username.value.trim() || !password.value) return
  loading.value = true
  try {
    const result = await request('/login', { method: 'POST', body: JSON.stringify({ username: username.value.trim(), password: password.value }) })
    setToken(result.token)
    password.value = ''
    usePermissionStore().loaded = false
    await router.replace('/')
  }
  catch { /* Error is displayed by request helper. */ }
  finally { loading.value = false }
}
</script>
<style scoped>
.login-page { min-height: 100dvh; display: grid; place-items: center; background: #eaf0f8; padding: 24px; }
.login-card { background: white; width: 100%; max-width: 410px; border-radius: 10px; padding: 36px; box-shadow: 0 12px 45px #23365012; }
h1 { font-size: 23px; margin: 20px 0 10px; }
p { color: #909399; font-size: 14px; margin-bottom: 28px; }
.back-link { display: block; text-align: center; font-size: 13px; color: #606266; margin-top: 24px; }
</style>
