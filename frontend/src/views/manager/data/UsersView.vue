<script setup>
import { nextTick, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  createAdminUser,
  disableAdminUser,
  enableAdminUser,
  getAdminUsers,
  updateAdminUser,
} from '../../../api/index.js'
import {
  PASSWORD_VALIDATION_MESSAGE,
  PHONE_VALIDATION_MESSAGE,
  createPasswordValidator,
  phoneValidator,
} from '../../../utils/userValidation.js'

const users = ref([])
const loading = ref(false)

const dialogVisible = ref(false)
const dialogMode = ref('create')
const editingUserId = ref(null)
const formLoading = ref(false)
const formRef = ref(null)

const credentialDialogVisible = ref(false)
const credentialInfo = ref({
  username: '',
  hasPassword: false,
  message: '',
})
const passwordDisplayRef = ref(null)

const roleMap = {
  farmer: { label: '农户', type: 'success' },
  worker: { label: '工人', type: 'info' },
  manager: { label: '管理员', type: 'warning' },
}

const statusMap = {
  active: { label: '正常', type: 'success' },
  disabled: { label: '已停用', type: 'info' },
}

const roleOptions = [
  { value: 'farmer', label: '农户' },
  { value: 'worker', label: '工人' },
  { value: 'manager', label: '管理员' },
]

const emptyForm = () => ({
  username: '',
  password: '',
  role: '',
  name: '',
  phone: '',
})

const form = ref(emptyForm())

const passwordValidator = createPasswordValidator({ required: false })

function validatePasswordField(_rule, value, callback) {
  if (dialogMode.value === 'create') {
    createPasswordValidator({ required: true })(_rule, value, callback)
    return
  }
  passwordValidator(_rule, value, callback)
}

const formRules = {
  username: [{ required: true, message: '请输入用户名', trigger: 'blur' }],
  password: [{ validator: validatePasswordField, trigger: 'blur' }],
  role: [{ required: true, message: '请选择角色', trigger: 'change' }],
  name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  phone: [{ validator: phoneValidator, trigger: 'blur' }],
}

async function loadUsers() {
  loading.value = true
  try {
    const res = await getAdminUsers()
    users.value = [...(res.data || [])]
  } catch (error) {
    ElMessage.error(error?.message || '加载用户列表失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  dialogMode.value = 'create'
  editingUserId.value = null
  form.value = emptyForm()
  dialogVisible.value = true
}

function openEdit(row) {
  dialogMode.value = 'edit'
  editingUserId.value = row.id
  form.value = {
    username: row.username,
    password: '',
    role: row.role,
    name: row.name || '',
    phone: row.phone || '',
  }
  dialogVisible.value = true
}

function showCredentialDialog({ username, password = '', message }) {
  credentialInfo.value = { username, hasPassword: !!password, message }
  credentialDialogVisible.value = true
  if (password) {
    // Write password directly to DOM after render; do NOT store in reactive state
    // to prevent exposure via Vue DevTools or memory inspection.
    nextTick(() => {
      if (passwordDisplayRef.value) {
        passwordDisplayRef.value.textContent = password
      }
    })
  }
}

function closeCredentialDialog() {
  credentialDialogVisible.value = false
  credentialInfo.value = { username: '', hasPassword: false, message: '' }
}

async function copyCredentials() {
  const lines = [`账号：${credentialInfo.value.username}`]
  if (credentialInfo.value.hasPassword && passwordDisplayRef.value) {
    lines.push(`密码：${passwordDisplayRef.value.textContent}`)
  }
  try {
    await navigator.clipboard.writeText(lines.join('\n'))
    ElMessage.success('账号信息已复制')
  } catch {
    ElMessage.error('复制失败，请手动记录')
  }
}

async function submitForm() {
  await formRef.value.validate()
  ElMessage.closeAll()
  formLoading.value = true

  const refreshUsersAfterSuccessToast = () => {
    loadUsers()
  }

  try {
    if (dialogMode.value === 'create') {
      const payload = {
        username: form.value.username,
        password: form.value.password,
        role: form.value.role,
        name: form.value.name,
        phone: form.value.phone,
      }
      await createAdminUser(payload)

      if (form.value.role === 'worker') {
        ElMessage.success({
          message: '用户创建成功，已自动创建工人档案',
          onClose: refreshUsersAfterSuccessToast,
        })
        showCredentialDialog({
          username: form.value.username,
          password: form.value.password,
          message: '工人账号已创建，并已自动同步工人档案。请立即保存并告知工人登录使用。',
        })
      } else {
        ElMessage.success({
          message: '用户创建成功',
          onClose: refreshUsersAfterSuccessToast,
        })
      }
    } else {
      const originalUser = users.value.find(item => item.id === editingUserId.value)
      const payload = {
        username: form.value.username,
        role: form.value.role,
        name: form.value.name,
        phone: form.value.phone,
      }
      if (form.value.password) payload.password = form.value.password

      const res = await updateAdminUser(editingUserId.value, payload)
      ElMessage.success({
        message: '用户更新成功',
        onClose: refreshUsersAfterSuccessToast,
      })

      if (form.value.password || res.data.username !== originalUser?.username) {
        showCredentialDialog({
          username: res.data.username,
          password: form.value.password,
          message: form.value.password
            ? '账号信息已更新，新密码只会显示这一次，请立即保存。'
            : '登录账号已更新，请使用新账号继续登录。',
        })
      }
    }

    dialogVisible.value = false
    form.value = emptyForm()
  } catch (error) {
    ElMessage.error(error?.message || '保存失败，请重试')
  } finally {
    formLoading.value = false
  }
}

async function handleDisable(row) {
  try {
    await ElMessageBox.confirm(
      `确定要停用用户“${row.name || row.username}”吗？停用后该用户将无法登录。`,
      '停用确认',
      {
        type: 'warning',
        confirmButtonText: '确定停用',
        cancelButtonText: '取消',
      }
    )
  } catch {
    return
  }

  try {
    await disableAdminUser(row.id)
    ElMessage.success('用户已停用')
    await loadUsers()
  } catch (error) {
    ElMessage.error(error?.message || '停用失败，请重试')
  }
}

async function handleEnable(row) {
  try {
    await enableAdminUser(row.id)
    ElMessage.success('用户已启用')
    await loadUsers()
  } catch (error) {
    ElMessage.error(error?.message || '启用失败，请重试')
  }
}

onMounted(loadUsers)
</script>

<template>
  <div>
    <div class="page-header" style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:16px;">
      <div>
        <h2 style="margin:0 0 4px;">用户管理</h2>
        <p style="margin:0;color:#86909c;font-size:13px;">创建、编辑、停用系统账号，并维护登录凭据。</p>
      </div>
      <el-button type="primary" @click="openCreate">+ 新建用户</el-button>
    </div>

    <el-card>
      <el-table :data="users" v-loading="loading" border stripe style="width:100%;">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="id" label="ID" width="70" align="center" />
        <el-table-column prop="username" label="用户名" min-width="140" />
        <el-table-column label="姓名" min-width="120">
          <template #default="{ row }">{{ row.name || '-' }}</template>
        </el-table-column>
        <el-table-column label="角色" width="110" align="center">
          <template #default="{ row }">
            <el-tag :type="roleMap[row.role]?.type" size="small">
              {{ roleMap[row.role]?.label ?? row.role }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="手机号" min-width="140">
          <template #default="{ row }">{{ row.phone || '-' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="statusMap[row.status]?.type" size="small">
              {{ statusMap[row.status]?.label ?? row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="140" align="center">
          <template #default="{ row }">
            <el-button type="primary" link class="ag-link-button-on-primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-button
              v-if="row.status === 'active'"
              type="danger"
              link
              size="small"
              @click="handleDisable(row)"
            >
              停用
            </el-button>
            <el-button
              v-else
              type="success"
              link
              size="small"
              @click="handleEnable(row)"
            >
              启用
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="dialogMode === 'create' ? '新建用户' : '编辑用户'"
      width="520px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px" style="padding-right:16px;">
        <el-form-item label="用户名" prop="username">
          <el-input v-model="form.username" maxlength="30" />
        </el-form-item>

        <el-form-item :label="dialogMode === 'create' ? '密码' : '新密码'" prop="password">
          <el-input
            v-model="form.password"
            type="password"
            show-password
            maxlength="20"
            :placeholder="dialogMode === 'create' ? PASSWORD_VALIDATION_MESSAGE : `留空表示不修改密码；${PASSWORD_VALIDATION_MESSAGE}`"
          />
        </el-form-item>

        <el-form-item label="角色" prop="role">
          <el-select v-model="form.role" placeholder="请选择角色" style="width:100%;">
            <el-option
              v-for="option in roleOptions"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="姓名" prop="name">
          <el-input v-model="form.name" maxlength="30" />
        </el-form-item>

        <el-form-item label="手机号" prop="phone">
          <el-input
            v-model="form.phone"
            maxlength="11"
            inputmode="numeric"
            :placeholder="PHONE_VALIDATION_MESSAGE"
          />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="formLoading" @click="submitForm">
          {{ dialogMode === 'create' ? '新建' : '保存' }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="credentialDialogVisible"
      title="账号信息"
      width="420px"
      :close-on-click-modal="false"
      @close="closeCredentialDialog"
    >
      <p style="margin-top:0;color:#606266;">{{ credentialInfo.message }}</p>
      <el-descriptions :column="1" border>
        <el-descriptions-item label="登录账号">{{ credentialInfo.username }}</el-descriptions-item>
        <el-descriptions-item v-if="credentialInfo.hasPassword" label="密码">
          <span ref="passwordDisplayRef"></span>
        </el-descriptions-item>
      </el-descriptions>

      <template #footer>
        <el-button @click="copyCredentials">复制账号信息</el-button>
        <el-button type="primary" @click="closeCredentialDialog">我已记录</el-button>
      </template>
    </el-dialog>
  </div>
</template>
