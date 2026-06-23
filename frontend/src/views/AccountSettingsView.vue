<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { getMe, updateMe, updateMyPassword } from '../api/index.js'
import { useAuthStore } from '../stores/auth.js'

const auth = useAuthStore()
const router = useRouter()

const loading = ref(false)
const profileSaving = ref(false)
const passwordSaving = ref(false)

const profileFormRef = ref(null)
const passwordFormRef = ref(null)

const profileForm = ref({
  username: '',
  role: '',
  name: '',
  phone: '',
})

const passwordForm = ref({
  current_password: '',
  new_password: '',
  confirm_new_password: '',
})

const roleLabelMap = {
  farmer: '农户',
  manager: '管理员',
  worker: '工人',
}

const profileRules = {
  name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
}

const passwordRules = {
  current_password: [{ required: true, message: '请输入当前密码', trigger: 'blur' }],
  new_password: [{ required: true, message: '请输入新密码', trigger: 'blur' }],
  confirm_new_password: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    {
      validator: (_rule, value, callback) => {
        if (value !== passwordForm.value.new_password) {
          callback(new Error('两次输入的新密码不一致'))
          return
        }
        callback()
      },
      trigger: 'blur',
    },
  ],
}

const roleLabel = computed(() => roleLabelMap[profileForm.value.role] || profileForm.value.role || '-')

async function loadProfile() {
  loading.value = true
  try {
    const res = await getMe()
    profileForm.value = {
      username: res.data.username || '',
      role: res.data.role || '',
      name: res.data.name || '',
      phone: res.data.phone || '',
    }
    auth.updateCurrentUser({
      user_id: res.data.user_id,
      username: res.data.username || '',
      name: res.data.name || '',
      role: res.data.role || '',
      phone: res.data.phone || '',
      status: res.data.status || 'active',
    })
  } catch (error) {
    ElMessage.error(error?.message || '加载账号信息失败')
  } finally {
    loading.value = false
  }
}

async function submitProfile() {
  await profileFormRef.value.validate()
  profileSaving.value = true
  try {
    const res = await updateMe({
      name: profileForm.value.name,
      phone: profileForm.value.phone,
    })
    auth.updateCurrentUser({
      username: res.data.username,
      name: res.data.name,
      role: res.data.role,
      phone: res.data.phone,
      status: res.data.status,
    })
    profileForm.value = {
      ...profileForm.value,
      username: res.data.username || profileForm.value.username,
      role: res.data.role || profileForm.value.role,
      name: res.data.name || profileForm.value.name,
      phone: res.data.phone || '',
    }
    ElMessage.success('账号资料已更新')
  } catch (error) {
    ElMessage.error(error?.message || '保存失败，请重试')
  } finally {
    profileSaving.value = false
  }
}

async function submitPassword() {
  await passwordFormRef.value.validate()
  passwordSaving.value = true
  try {
    await updateMyPassword({
      current_password: passwordForm.value.current_password,
      new_password: passwordForm.value.new_password,
    })
    ElMessage.success('密码已修改，请使用新密码重新登录')
    await auth.logout()
    router.replace('/login')
  } catch (error) {
    ElMessage.error(error?.message || '密码修改失败，请重试')
  } finally {
    passwordSaving.value = false
  }
}

onMounted(loadProfile)
</script>

<template>
  <div class="settings-page" v-loading="loading">
    <div class="page-header">
      <div>
        <h2>账号设置</h2>
        <p>维护个人资料，并在需要时修改登录密码。</p>
      </div>
    </div>

    <el-row :gutter="16">
      <el-col :xs="24" :lg="12">
        <el-card shadow="never" class="settings-card">
          <template #header>
            <div class="card-title">基本资料</div>
          </template>

          <el-form ref="profileFormRef" :model="profileForm" :rules="profileRules" label-width="96px">
            <el-form-item label="登录账号">
              <el-input v-model="profileForm.username" disabled />
            </el-form-item>
            <el-form-item label="角色">
              <el-input :model-value="roleLabel" disabled />
            </el-form-item>
            <el-form-item label="姓名" prop="name">
              <el-input v-model="profileForm.name" maxlength="30" />
            </el-form-item>
            <el-form-item label="手机号">
              <el-input v-model="profileForm.phone" maxlength="20" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="profileSaving" @click="submitProfile">保存资料</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <el-col :xs="24" :lg="12">
        <el-card shadow="never" class="settings-card">
          <template #header>
            <div class="card-title">修改密码</div>
          </template>

          <el-alert
            title="修改密码后会立即退出当前登录，请使用新密码重新登录。"
            type="warning"
            :closable="false"
            style="margin-bottom: 16px;"
          />

          <el-form ref="passwordFormRef" :model="passwordForm" :rules="passwordRules" label-width="96px">
            <el-form-item label="当前密码" prop="current_password">
              <el-input v-model="passwordForm.current_password" type="password" show-password />
            </el-form-item>
            <el-form-item label="新密码" prop="new_password">
              <el-input v-model="passwordForm.new_password" type="password" show-password />
            </el-form-item>
            <el-form-item label="确认新密码" prop="confirm_new_password">
              <el-input v-model="passwordForm.confirm_new_password" type="password" show-password />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="passwordSaving" @click="submitPassword">更新密码</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.settings-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.page-header h2 {
  margin: 0 0 4px;
  font-size: 32px;
  color: #111827;
}

.page-header p {
  margin: 0;
  color: #6b7280;
  font-size: 14px;
}

.settings-card {
  border-radius: 18px;
}

.card-title {
  font-size: 16px;
  font-weight: 600;
  color: #111827;
}
</style>
