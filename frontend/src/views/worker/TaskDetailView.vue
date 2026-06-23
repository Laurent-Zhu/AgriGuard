<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getWorkerTask, updateTaskStatus, updateWorkerTaskStatus } from '../../api/index.js'
import { pestZhName } from '../../utils/pestNames.js'

const route = useRoute()
const router = useRouter()

const task = ref(null)
const loading = ref(false)
const errorMessage = ref('')
const actionLoading = ref('')
const submitting = ref(false)
const photoFileList = ref([])

const completeForm = reactive({
  drug_used: '',
  dosage_actual: '',
  note: '',
})

const rejectDialogVisible = ref(false)
const rejectNote = ref('')
const rejectNoteError = ref('')
const rejectLoading = ref(false)

const MAX_PHOTO_BYTES = 5 * 1024 * 1024
const ALLOWED_PHOTO_TYPES = ['image/jpeg', 'image/png']

const statusMap = {
  pending: { label: '待分配', type: 'info' },
  assigned: { label: '待确认', type: 'warning' },
  confirmed: { label: '已确认', type: 'primary' },
  in_progress: { label: '进行中', type: 'primary' },
  completed: { label: '已完成', type: 'success' },
  rejected: { label: '已拒绝', type: 'danger' },
  cancelled: { label: '已取消', type: 'info' },
}

const priorityMap = {
  urgent: { label: '紧急', type: 'danger' },
  normal: { label: '普通', type: 'info' },
}

const taskId = computed(() => route.params.id)
const canUpdateTaskStatus = computed(() => task.value?.status === 'assigned')
const currentUserId = computed(() => {
  try {
    return JSON.parse(localStorage.getItem('user') || 'null')?.user_id ?? null
  } catch {
    return null
  }
})
const taskWorkerId = computed(() => task.value?.worker?.user_id ?? task.value?.worker?.worker_id ?? null)
const canStartTask = computed(() => {
  if (!task.value || task.value.status !== 'confirmed') return false
  if (currentUserId.value == null || taskWorkerId.value == null) return false
  return Number(currentUserId.value) === Number(taskWorkerId.value)
})
const completeFormVisible = computed(() => {
  if (!task.value || task.value.status !== 'in_progress') return false
  if (currentUserId.value == null || taskWorkerId.value == null) return false
  return Number(currentUserId.value) === Number(taskWorkerId.value)
})
const recommendedDrug = computed(() => {
  const drug = task.value?.pesticide_name || task.value?.treatment?.recommended_drug
  return typeof drug === 'string' && drug.trim() ? drug.trim() : ''
})

onMounted(loadTask)

async function loadTask() {
  loading.value = true
  errorMessage.value = ''
  task.value = null

  try {
    const res = await getWorkerTask(taskId.value)
    task.value = normalizeTask(res?.data)
    if (recommendedDrug.value && !completeForm.drug_used) {
      completeForm.drug_used = recommendedDrug.value
    }
  } catch (error) {
    errorMessage.value = formatError(error, '任务详情加载失败')
  } finally {
    loading.value = false
  }
}

function normalizeTask(data) {
  let taskData = null
  if (Array.isArray(data)) taskData = data[0] || null
  else if (Array.isArray(data?.items)) taskData = data.items[0] || null
  else if (Array.isArray(data?.results)) taskData = data.results[0] || null
  else if (data && typeof data === 'object') taskData = data

  if (taskData) {
    return {
      ...taskData,
      field: taskData.field || {},
      worker: taskData.worker || {},
      treatment: taskData.treatment || null,
      pesticide_name: taskData.pesticide_name || '',
      treatment_requirement: taskData.treatment_requirement || '',
      deadline: taskData.deadline || null,
      note: taskData.note || '',
    }
  }
  return null
}

function formatError(error, fallback) {
  const code = error?.code || error?.status || error?.response?.status
  const message = error?.message || error?.detail

  if (code === 401 || code === 'UNAUTHORIZED') return '登录已过期或未登录，系统将返回登录页，请重新登录后查看任务详情。'
  if (code === 403 || code === 'FORBIDDEN') return '当前账号无权查看该任务。'
  if (code === 404 || code === 'TASK_NOT_FOUND' || code === 'NOT_FOUND') return '任务不存在或已被删除。'
  return message || fallback
}

function formatDate(value) {
  if (!value) return '-'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN')
}

function statusMeta(status) {
  return statusMap[status] || { label: status || '未知', type: 'info' }
}

function priorityMeta(priority) {
  return priorityMap[priority] || { label: priority || '未知', type: 'info' }
}

function formatCompleteError(error) {
  const code = error?.code
  const message = error?.message

  if (code === 'PHOTO_REQUIRED') return '请至少上传 1 张现场照片'
  if (code === 'INVALID_PHOTOS') return '照片数量应在 1~5 张之间'
  if (code === 'FILE_TOO_LARGE') return '单张照片不能超过 5MB'
  if (code === 'UNSUPPORTED_MEDIA_TYPE') return '仅支持 JPG/PNG 格式'
  if (code === 'VERSION_CONFLICT') return '任务已被修改，请刷新后重试'
  if (code === 'TASK_STATE_CONFLICT') return '任务状态已变更，无法完成'
  if (code === 'FORBIDDEN') return '只有当前任务的指派工人才能完成'
  return message || '提交失败，请重试'
}

function beforePhotoUpload(file) {
  if (!ALLOWED_PHOTO_TYPES.includes(file.type)) {
    ElMessage.warning('仅支持 JPG/PNG 格式')
    return false
  }
  if (file.size > MAX_PHOTO_BYTES) {
    ElMessage.warning('单张照片不能超过 5MB')
    return false
  }
  return true
}

function handlePhotoExceed() {
  ElMessage.warning('最多上传 5 张照片')
}

async function handleComplete() {
  if (submitting.value) return

  const photos = photoFileList.value.filter(item => item.raw)
  if (photos.length === 0) {
    ElMessage.warning('请至少上传 1 张现场照片')
    return
  }
  if (!completeForm.drug_used.trim()) {
    ElMessage.warning('请填写药剂名称')
    return
  }
  if (!completeForm.dosage_actual.trim()) {
    ElMessage.warning('请填写实际用量')
    return
  }
  if (task.value?.version == null) {
    ElMessage.warning('任务版本信息缺失，请刷新页面后重试')
    return
  }

  submitting.value = true
  try {
    const formData = new FormData()
    formData.append('action', 'complete')
    formData.append('drug_used', completeForm.drug_used.trim())
    formData.append('dosage_actual', completeForm.dosage_actual.trim())
    formData.append('version', String(task.value.version))
    if (completeForm.note.trim()) formData.append('note', completeForm.note.trim())
    photos.forEach(file => formData.append('photos', file.raw))

    await updateTaskStatus(taskId.value, formData)
    ElMessage.success('作业记录已提交')
    photoFileList.value = []
    completeForm.drug_used = ''
    completeForm.dosage_actual = ''
    completeForm.note = ''
    await loadTask()
  } catch (error) {
    ElMessage.error(formatCompleteError(error))
  } finally {
    submitting.value = false
  }
}

async function handleWorkerStatusUpdate(status) {
  actionLoading.value = status
  errorMessage.value = ''

  try {
    const res = await updateWorkerTaskStatus(taskId.value, status)
    task.value = normalizeTask(res?.data) || task.value
  } catch (error) {
    errorMessage.value = formatError(error, '任务状态更新失败，请稍后重试')
  } finally {
    actionLoading.value = ''
  }
}

async function handleStartTask() {
  if (actionLoading.value) return
  if (task.value?.version == null) {
    errorMessage.value = '任务版本信息缺失，请刷新页面后重试'
    return
  }

  actionLoading.value = 'start'
  errorMessage.value = ''

  try {
    const res = await updateTaskStatus(taskId.value, {
      action: 'start',
      note: '',
      version: task.value.version,
    })
    task.value = normalizeTask({
      ...task.value,
      ...(res?.data || {}),
    }) || task.value
  } catch (error) {
    errorMessage.value = formatError(error, '任务状态更新失败，请稍后重试')
  } finally {
    actionLoading.value = ''
  }
}

function openRejectDialog() {
  rejectNote.value = ''
  rejectNoteError.value = ''
  rejectDialogVisible.value = true
}

async function handleRejectConfirm() {
  if (!rejectNote.value.trim()) {
    rejectNoteError.value = '请填写拒绝原因'
    return
  }
  rejectLoading.value = true
  rejectNoteError.value = ''
  try {
    const res = await updateWorkerTaskStatus(taskId.value, 'rejected', rejectNote.value.trim())
    task.value = normalizeTask(res?.data) || task.value
    rejectDialogVisible.value = false
  } catch (error) {
    rejectNoteError.value = formatError(error, '任务状态更新失败，请稍后重试')
  } finally {
    rejectLoading.value = false
  }
}
</script>

<template>
  <div class="worker-task-detail">
    <div class="detail-header">
      <el-button circle size="small" @click="router.back()">
        <el-icon><ArrowLeft /></el-icon>
      </el-button>
      <div>
        <h2>任务详情</h2>
        <p>查看分配给当前工人的防治任务信息</p>
      </div>
    </div>

    <el-alert
      v-if="errorMessage"
      :title="errorMessage"
      type="error"
      show-icon
      :closable="false"
      class="detail-alert"
    />

    <el-skeleton v-if="loading" :rows="9" animated />

    <el-empty
      v-else-if="!task && !errorMessage"
      description="未找到任务详情"
    />

    <template v-else-if="task">
      <section class="summary-panel">
        <div>
          <div class="summary-label">任务编号</div>
          <div class="summary-id">#{{ task.task_id }}</div>
        </div>
        <div>
          <div class="summary-label">虫害类型</div>
          <el-tag type="danger" size="large">{{ pestZhName(task.pest_type) }}</el-tag>
        </div>
        <div>
          <div class="summary-label">紧急程度</div>
          <el-tag :type="priorityMeta(task.priority).type" size="large">
            {{ priorityMeta(task.priority).label }}
          </el-tag>
        </div>
        <div>
          <div class="summary-label">状态</div>
          <el-tag :type="statusMeta(task.status).type" size="large">
            {{ statusMeta(task.status).label }}
          </el-tag>
        </div>
      </section>

      <el-row :gutter="16">
        <el-col :xs="24" :md="14">
          <el-card shadow="never" class="detail-card">
            <template #header>
              <span class="card-title">地块与任务信息</span>
            </template>
            <el-descriptions :column="1" border>
              <el-descriptions-item label="地块 ID">
                {{ task.field?.field_id ?? '-' }}
              </el-descriptions-item>
              <el-descriptions-item label="地块名称">
                {{ task.field?.field_name || '-' }}
              </el-descriptions-item>
              <el-descriptions-item label="作物类型">
                {{ task.field?.crop_type || '-' }}
              </el-descriptions-item>
              <el-descriptions-item label="虫害类型">
                {{ pestZhName(task.pest_type) }}
              </el-descriptions-item>
              <el-descriptions-item label="创建时间">
                {{ formatDate(task.create_time) }}
              </el-descriptions-item>
              <el-descriptions-item label="指定药剂">
                {{ task.pesticide_name || '未指定' }}
              </el-descriptions-item>
              <el-descriptions-item label="防治要求">
                {{ task.treatment_requirement || '暂无' }}
              </el-descriptions-item>
              <el-descriptions-item label="截止时间">
                {{ formatDate(task.deadline) }}
              </el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>

        <el-col :xs="24" :md="10">
          <el-card shadow="never" class="detail-card">
            <template #header>
              <span class="card-title">执行人员</span>
            </template>
            <el-descriptions :column="1" border>
              <el-descriptions-item label="工人 ID">
                {{ task.worker?.user_id ?? task.worker?.worker_id ?? '-' }}
              </el-descriptions-item>
              <el-descriptions-item label="工人姓名">
                {{ task.worker?.name || '-' }}
              </el-descriptions-item>
              <el-descriptions-item label="任务状态">
                <el-tag :type="statusMeta(task.status).type" size="small">
                  {{ statusMeta(task.status).label }}
                </el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="紧急程度">
                <el-tag :type="priorityMeta(task.priority).type" size="small">
                  {{ priorityMeta(task.priority).label }}
                </el-tag>
              </el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>
      </el-row>

      <el-card shadow="never" class="detail-card">
        <template #header>
          <span class="card-title">备注</span>
        </template>
        <div class="note-content">
          {{ task.note || '暂无备注' }}
        </div>
      </el-card>

      <el-card v-if="canUpdateTaskStatus || canStartTask" shadow="never" class="detail-card">
        <template #header>
          <span class="card-title">任务操作</span>
        </template>
        <div class="action-row">
          <el-button
            v-if="canUpdateTaskStatus"
            type="primary"
            :loading="actionLoading === 'confirmed'"
            :disabled="Boolean(actionLoading)"
            @click="handleWorkerStatusUpdate('confirmed')"
          >
            确认任务
          </el-button>
          <el-button
            v-if="canUpdateTaskStatus"
            type="danger"
            plain
            :disabled="Boolean(actionLoading)"
            @click="openRejectDialog"
          >
            拒绝任务
          </el-button>
          <el-button
            v-if="canStartTask"
            type="primary"
            :loading="actionLoading === 'start'"
            :disabled="Boolean(actionLoading)"
            @click="handleStartTask"
          >
            开始作业
          </el-button>
        </div>
      </el-card>

      <el-card v-if="completeFormVisible" shadow="never" class="detail-card complete-form-card">
        <template #header>
          <span class="card-title">标记完成</span>
        </template>
        <el-form label-position="top" class="complete-form" :disabled="submitting">
          <el-form-item label="现场照片" required>
            <el-upload
              v-model:file-list="photoFileList"
              action="#"
              list-type="picture-card"
              accept="image/jpeg,image/png"
              :limit="5"
              :multiple="true"
              :auto-upload="false"
              :before-upload="beforePhotoUpload"
              :on-exceed="handlePhotoExceed"
              :disabled="submitting"
            >
              <el-icon><Plus /></el-icon>
            </el-upload>
            <div class="upload-tip">支持 JPG/PNG，1~5 张，单张不超过 5MB</div>
          </el-form-item>
          <el-form-item label="药剂名称" required>
            <el-input
              v-model="completeForm.drug_used"
              maxlength="100"
              show-word-limit
              placeholder="氯虫苯甲酰胺"
            />
          </el-form-item>
          <el-form-item label="实际用量" required>
            <el-input
              v-model="completeForm.dosage_actual"
              maxlength="50"
              show-word-limit
              placeholder="10ml/亩"
            />
          </el-form-item>
          <el-form-item label="备注">
            <el-input
              v-model="completeForm.note"
              type="textarea"
              :rows="3"
              maxlength="200"
              show-word-limit
              placeholder="喷雾作业完成，天气晴好"
            />
          </el-form-item>
          <el-button
            type="primary"
            class="submit-btn"
            :loading="submitting"
            @click="handleComplete"
          >
            提交作业记录
          </el-button>
        </el-form>
      </el-card>
    </template>
  </div>

  <el-dialog
    v-model="rejectDialogVisible"
    title="拒绝任务"
    width="420px"
    :close-on-click-modal="!rejectLoading"
    :close-on-press-escape="!rejectLoading"
  >
    <el-alert
      v-if="rejectNoteError"
      :title="rejectNoteError"
      type="error"
      show-icon
      :closable="false"
      style="margin-bottom: 12px"
    />
    <el-input
      v-model="rejectNote"
      type="textarea"
      :rows="4"
      maxlength="200"
      show-word-limit
      placeholder="请说明拒绝原因（必填）"
      :disabled="rejectLoading"
    />
    <template #footer>
      <el-button :disabled="rejectLoading" @click="rejectDialogVisible = false">取消</el-button>
      <el-button type="danger" :loading="rejectLoading" @click="handleRejectConfirm">确认拒绝</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
.worker-task-detail {
  max-width: 960px;
}

.detail-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 18px;
}

.detail-header h2 {
  margin: 0 0 4px;
  color: #1d2129;
  font-size: 22px;
  font-weight: 700;
}

.detail-header p {
  margin: 0;
  color: #6b7280;
  font-size: 14px;
}

.detail-alert {
  margin-bottom: 16px;
}

.summary-panel {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 16px;
  padding: 18px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
}

.summary-label {
  margin-bottom: 6px;
  color: #86909c;
  font-size: 13px;
}

.summary-id {
  color: #1d2129;
  font-size: 24px;
  font-weight: 750;
}

.detail-card {
  margin-bottom: 16px;
  border-radius: 8px;
}

.card-title {
  font-weight: 650;
}

.note-content {
  min-height: 56px;
  color: #374151;
  font-size: 14px;
  line-height: 1.7;
  white-space: pre-wrap;
}

.action-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.missing-field {
  color: #d46b08;
}

.complete-form-card :deep(.el-upload--picture-card) {
  width: 96px;
  height: 96px;
}

.upload-tip {
  margin-top: 8px;
  color: #86909c;
  font-size: 12px;
  line-height: 1.5;
}

.submit-btn {
  width: 100%;
  margin-top: 4px;
}

@media (max-width: 720px) {
  .summary-panel {
    grid-template-columns: 1fr 1fr;
  }

  .action-row .el-button {
    flex: 1 1 140px;
    margin-left: 0;
  }
}
</style>
