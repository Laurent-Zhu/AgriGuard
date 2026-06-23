<script setup>
import { computed, nextTick, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  createWorker,
  createWorkerAccount,
  deleteWorker,
  getFields,
  getWorkers,
  updateWorker,
} from '../../../api/index.js'
import { WORKER_SKILL_TAGS } from '../../../utils/cropTypes.js'

const workers = ref([])
const loading = ref(false)
const page = ref(1)
const pageSize = ref(20)
const statusFilter = ref('')
const areaOptions = ref([])

const dialogVisible = ref(false)
const dialogMode = ref('create')
const editingId = ref(null)
const formLoading = ref(false)
const formRef = ref(null)

const accountDialogVisible = ref(false)
const accountLoading = ref(false)
const accountFormRef = ref(null)
const targetWorker = ref(null)
const accountForm = ref({
  username: '',
  password: '',
})

const credentialDialogVisible = ref(false)
const credentialInfo = ref({
  username: '',
  hasPassword: false,
  message: '',
})
const passwordDisplayRef = ref(null)

const statusMap = {
  idle: { label: '空闲', type: 'success' },
  busy: { label: '忙碌', type: 'warning' },
  offline: { label: '离线', type: 'info' },
}

const statusOptions = [
  { value: '', label: '全部' },
  { value: 'idle', label: '空闲' },
  { value: 'offline', label: '离线' },
]

const skillOptions = WORKER_SKILL_TAGS

const emptyForm = () => ({
  username: '',
  password: '',
  name: '',
  skill_tags: [],
  area: '',
  status: '',
})

const form = ref(emptyForm())

const countByStatus = computed(() => ({
  idle: workers.value.filter(worker => worker.status === 'idle').length,
  busy: workers.value.filter(worker => worker.status === 'busy').length,
  offline: workers.value.filter(worker => worker.status === 'offline').length,
}))

const filteredWorkers = computed(() => {
  if (!statusFilter.value) return workers.value
  return workers.value.filter(worker => worker.status === statusFilter.value)
})

const pagedWorkers = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filteredWorkers.value.slice(start, start + pageSize.value)
})

function requireForCreate(fieldLabel) {
  return (_rule, value, callback) => {
    if (dialogMode.value === 'create' && !String(value || '').trim()) {
      callback(new Error(`请输入${fieldLabel}`))
      return
    }
    callback()
  }
}

function requireNonEmpty(fieldLabel, { isList = false } = {}) {
  return (_rule, value, callback) => {
    if (isList) {
      if (!Array.isArray(value) || value.length === 0) {
        callback(new Error(`请选择${fieldLabel}`))
        return
      }
      callback()
      return
    }
    if (!String(value || '').trim()) {
      callback(new Error(`请输入${fieldLabel}`))
      return
    }
    callback()
  }
}

const formRules = {
  username: [{ validator: requireForCreate('登录账号'), trigger: 'blur' }],
  password: [{ validator: requireForCreate('初始密码'), trigger: 'blur' }],
  name: [{ required: true, message: '请输入姓名', trigger: 'blur' }],
  status: [{ required: true, message: '请选择状态', trigger: 'change' }],
  skill_tags: [{ validator: requireNonEmpty('技能标签', { isList: true }), trigger: 'change' }],
  area: [{ validator: requireNonEmpty('服务区域'), trigger: 'blur' }],
}

const accountRules = {
  username: [{ required: true, message: '请输入登录账号', trigger: 'blur' }],
  password: [{ required: true, message: '请输入初始密码', trigger: 'blur' }],
}

async function loadWorkers() {
  loading.value = true
  try {
    const res = await getWorkers({ page: 1, page_size: 100 })
    workers.value = [...(res.data?.items || [])]
  } catch (error) {
    ElMessage.error(error?.message || '加载工人列表失败')
  } finally {
    loading.value = false
  }
}

async function loadFields() {
  try {
    const res = await getFields()
    areaOptions.value = [...new Set((res.data?.items || []).map(field => field.location).filter(Boolean))]
  } catch {
    areaOptions.value = []
  }
}

function onFilterChange() {
  page.value = 1
}

function onPageChange(nextPage) {
  page.value = nextPage
}

function openCreate() {
  dialogMode.value = 'create'
  editingId.value = null
  form.value = emptyForm()
  dialogVisible.value = true
}

function openEdit(row) {
  dialogMode.value = 'edit'
  editingId.value = row.worker_id
  form.value = {
    username: row.username || '',
    password: '',
    name: row.name,
    skill_tags: [...(row.skill_tags || [])],
    area: row.area || '',
    status: row.status,
  }
  dialogVisible.value = true
}

function openCreateAccount(row) {
  targetWorker.value = row
  accountForm.value = { username: '', password: '' }
  accountDialogVisible.value = true
}

function showCredentialDialog({ username, password, message }) {
  credentialInfo.value = { username, hasPassword: !!password, message }
  credentialDialogVisible.value = true
  if (password) {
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
  const pwdText = credentialInfo.value.hasPassword && passwordDisplayRef.value
    ? `\n密码：${passwordDisplayRef.value.textContent}`
    : ''
  const text = `账号：${credentialInfo.value.username}${pwdText}`
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success('账号密码已复制')
  } catch {
    ElMessage.error('复制失败，请手动记录')
  }
}

async function submitForm() {
  await formRef.value.validate()
  formLoading.value = true

  try {
    if (dialogMode.value === 'create') {
      const submittedUsername = form.value.username
      const submittedPassword = form.value.password
      const res = await createWorker({ ...form.value })
      ElMessage.success('新增工人成功')
      showCredentialDialog({
        username: res?.data?.username || submittedUsername,
        password: submittedPassword,
        message: '工人账号已创建，请立即保存并告知工人登录使用。',
      })
    } else {
      const { username, password, ...payload } = form.value
      await updateWorker(editingId.value, payload)
      ElMessage.success('工人档案已更新')
    }

    dialogVisible.value = false
    form.value = emptyForm()
    await loadWorkers()
  } catch (error) {
    ElMessage.error(error?.message || '保存失败，请重试')
  } finally {
    formLoading.value = false
  }
}

async function submitAccountForm() {
  await accountFormRef.value.validate()
  accountLoading.value = true

  try {
    await createWorkerAccount(targetWorker.value.worker_id, {
      username: accountForm.value.username,
      password: accountForm.value.password,
    })
    ElMessage.success('工人账号已补建')
    showCredentialDialog({
      username: accountForm.value.username,
      password: accountForm.value.password,
      message: `已为“${targetWorker.value.name}”补建登录账号，请立即保存并告知工人。`,
    })
    accountDialogVisible.value = false
    targetWorker.value = null
    accountForm.value = { username: '', password: '' }
    await loadWorkers()
  } catch (error) {
    ElMessage.error(error?.message || '补建账号失败，请重试')
  } finally {
    accountLoading.value = false
  }
}

async function handleDelete(row) {
  if (row.status !== 'idle') {
    ElMessage.warning('仅空闲状态的工人可删除，请先将工人状态设为空闲')
    return
  }
  if (row.active_tasks > 0) {
    ElMessage.warning(
      `该工人仍有 ${row.active_tasks} 个进行中的任务，请先在任务看板取消或重分配后再删除`
    )
    return
  }

  try {
    await ElMessageBox.confirm(
      `确认删除工人“${row.name}”吗？将删除工人档案并同步停用其登录账号；历史任务与作业日志仍会保留。`,
      '删除工人',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
      }
    )
    await deleteWorker(row.worker_id)
    ElMessage.success('工人档案已删除，登录账号已停用')
    await loadWorkers()
  } catch (error) {
    if (error === 'cancel' || error === 'close') return
    ElMessage.error(error?.message || error?.detail || '删除失败')
  }
}

onMounted(() => {
  loadWorkers()
  loadFields()
})
</script>

<template>
  <div>
    <div class="page-header" style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:16px;">
      <div>
        <h2 style="margin:0 0 4px;">工人档案管理</h2>
        <p style="margin:0;color:#86909c;font-size:13px;">维护现场工人信息、技能标签、服务区域与账号绑定状态。</p>
      </div>
      <el-button type="primary" @click="openCreate">+ 新增工人</el-button>
    </div>

    <el-row :gutter="16" style="margin-bottom:16px;">
      <el-col v-for="status in ['idle', 'busy', 'offline']" :key="status" :span="8">
        <el-card :body-style="{ padding: '16px' }">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span style="font-size:13px;color:#86909c;">{{ statusMap[status].label }}</span>
            <el-tag :type="statusMap[status].type">{{ countByStatus[status] }} 人</el-tag>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-card style="margin-bottom:16px;" :body-style="{ padding: '12px 16px' }">
      <div style="display:flex;align-items:center;gap:12px;">
        <span style="font-size:13px;color:#606266;">按状态筛选：</span>
        <el-radio-group v-model="statusFilter" @change="onFilterChange" size="small">
          <el-radio-button
            v-for="option in statusOptions"
            :key="option.value"
            :label="option.value"
          >
            {{ option.label }}
          </el-radio-button>
        </el-radio-group>
      </div>
    </el-card>

    <el-card>
      <el-table :data="pagedWorkers" v-loading="loading" border stripe style="width:100%;">
        <el-table-column type="index" label="序号" width="60" align="center" />
        <el-table-column prop="name" label="姓名" width="120" />
        <el-table-column label="登录账号" width="150">
          <template #default="{ row }">
            <span v-if="row.username">{{ row.username }}</span>
            <span v-else style="color:#f56c6c;">未绑定账号</span>
          </template>
        </el-table-column>
        <el-table-column label="服务区域" width="120">
          <template #default="{ row }">{{ row.area || '-' }}</template>
        </el-table-column>
        <el-table-column label="技能标签" min-width="180">
          <template #default="{ row }">
            <template v-if="row.skill_tags?.length">
              <el-tag
                v-for="tag in row.skill_tags"
                :key="tag"
                size="small"
                style="margin-right:4px;margin-bottom:2px;"
              >
                {{ tag }}
              </el-tag>
            </template>
            <span v-else style="color:#c0c4cc;">-</span>
          </template>
        </el-table-column>
        <el-table-column label="当前状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="statusMap[row.status]?.type" size="small">
              {{ statusMap[row.status]?.label ?? row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="活跃任务" width="90" align="center">
          <template #default="{ row }">
            <el-badge
              v-if="row.active_tasks > 0"
              :value="row.active_tasks"
              :max="9"
              :type="row.active_tasks > 2 ? 'warning' : 'primary'"
            />
            <span v-else style="color:#c0c4cc;">-</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" align="center">
          <template #default="{ row }">
            <el-button
              v-if="!row.user_id"
              type="warning"
              link
              size="small"
              @click="openCreateAccount(row)"
            >
              补建账号
            </el-button>
            <el-button type="primary" link class="ag-link-button-on-primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-tooltip
              v-if="row.status !== 'idle'"
              content="仅空闲状态的工人可删除，请先将状态设为空闲"
            >
              <el-button type="danger" link size="small" disabled>删除</el-button>
            </el-tooltip>
            <el-tooltip
              v-else-if="row.active_tasks > 0"
              content="该工人有进行中的任务，请先在任务看板取消或重分配"
            >
              <el-button type="danger" link size="small" disabled>删除</el-button>
            </el-tooltip>
            <el-button
              v-else
              type="danger"
              link
              size="small"
              @click="handleDelete(row)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div style="display:flex;justify-content:flex-end;margin-top:16px;">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="filteredWorkers.length"
          layout="total, prev, pager, next"
          @current-change="onPageChange"
          background
          small
        />
      </div>
    </el-card>

    <el-dialog
      v-model="dialogVisible"
      :title="dialogMode === 'create' ? '新增工人' : '编辑工人档案'"
      width="520px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" :rules="formRules" label-width="90px" style="padding-right:16px;" hide-required-asterisk>
        <el-form-item prop="username">
          <template #label><span style="color:#f56c6c;margin-right:4px;">*</span>登录账号</template>
          <el-input
            v-model="form.username"
            maxlength="30"
            :disabled="dialogMode === 'edit'"
            :placeholder="dialogMode === 'create' ? '请输入登录账号' : '已有账号不可在此修改'"
          />
        </el-form-item>

        <el-form-item v-if="dialogMode === 'create'" prop="password">
          <template #label><span style="color:#f56c6c;margin-right:4px;">*</span>初始密码</template>
          <el-input
            v-model="form.password"
            type="password"
            show-password
            maxlength="64"
            placeholder="请输入初始密码"
          />
        </el-form-item>

        <el-form-item prop="name">
          <template #label><span style="color:#f56c6c;margin-right:4px;">*</span>姓名</template>
          <el-input v-model="form.name" maxlength="30" />
        </el-form-item>

        <el-form-item prop="status">
          <template #label><span style="color:#f56c6c;margin-right:4px;">*</span>当前状态</template>
          <el-select v-model="form.status" placeholder="请选择状态" style="width:100%;">
            <el-option label="空闲" value="idle" />
            <el-option v-if="dialogMode !== 'create'" label="忙碌" value="busy" />
            <el-option label="离线" value="offline" />
          </el-select>
        </el-form-item>

        <el-form-item prop="skill_tags">
          <template #label><span style="color:#f56c6c;margin-right:4px;">*</span>技能标签</template>
          <el-select v-model="form.skill_tags" multiple placeholder="可选择多项技能" style="width:100%;">
            <el-option
              v-for="skill in skillOptions"
              :key="skill"
              :label="skill"
              :value="skill"
            />
          </el-select>
        </el-form-item>

        <el-form-item prop="area">
          <template #label><span style="color:#f56c6c;margin-right:4px;">*</span>服务区域</template>
          <el-select
            v-if="areaOptions.length"
            v-model="form.area"
            allow-create
            filterable
            placeholder="请选择或输入区域"
            style="width:100%;"
          >
            <el-option
              v-for="area in areaOptions"
              :key="area"
              :label="area"
              :value="area"
            />
          </el-select>
          <el-input v-else v-model="form.area" maxlength="50" placeholder="请输入服务区域" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="formLoading" @click="submitForm">
          {{ dialogMode === 'create' ? '新增' : '保存' }}
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="accountDialogVisible"
      title="补建工人账号"
      width="460px"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <p style="margin-top:0;color:#606266;">
        为“{{ targetWorker?.name || '-' }}”补建登录账号。创建后，该工人即可使用新账号登录。
      </p>

      <el-form ref="accountFormRef" :model="accountForm" :rules="accountRules" label-width="90px">
        <el-form-item label="登录账号" prop="username">
          <el-input v-model="accountForm.username" maxlength="30" />
        </el-form-item>
        <el-form-item label="初始密码" prop="password">
          <el-input v-model="accountForm.password" type="password" show-password maxlength="64" />
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="accountDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="accountLoading" @click="submitAccountForm">创建账号</el-button>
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
        <el-descriptions-item v-if="credentialInfo.hasPassword" label="初始密码">
          <span ref="passwordDisplayRef"></span>
        </el-descriptions-item>
      </el-descriptions>

      <template #footer>
        <el-button @click="copyCredentials">复制账号密码</el-button>
        <el-button type="primary" @click="closeCredentialDialog">我已记录</el-button>
      </template>
    </el-dialog>
  </div>
</template>
