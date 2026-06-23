<script setup>
import { ref, onMounted, reactive, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { getFields, getWorkers, getRecommendWorkers, createManagerTask } from '../../api/index.js'
import { ElMessage, ElMessageBox } from 'element-plus'

const router = useRouter()
const route = useRoute()
const formRef = ref(null)
const fields = ref([])
const workers = ref([])
const loading = ref(false)

// ── 推荐面板状态 ──────────────────────────────────────────────────────
const recommendWorkers = ref([])
const recommendLoading = ref(false)
const selectedRecommendId = ref(null)

const form = reactive({
  field_id: null,
  pest_type: '',
  priority: 'normal',
  worker_id: null,
  pesticide_name: '',
  treatment_requirement: '',
  deadline: null,
  note: '',
})

const rules = {
  field_id:  [{ required: true, message: '请选择地块' }],
  pest_type: [{ required: true, message: '请填写虫害类型' }],
  priority:  [{ required: true, message: '请选择优先级' }],
}

const commonPests = ['稻飞虱', '棉铃虫', '玉米螟', '蚜虫', '二化螟', '地老虎', '斜纹夜蛾']

onMounted(async () => {
  await loadFields()
  loadWorkers()

  // 从预测页高风险联动跳转时预填表单
  const q = route.query
  if (q.field_id) {
    const fid = Number(q.field_id)
    if (fields.value.some(f => f.field_id === fid)) {
      form.field_id = fid
    }
  }
  if (q.pest_type) {
    form.pest_type = q.pest_type
  }
  if (q.priority) {
    form.priority = q.priority
  }
})

// ── 监听地块 + 虫害变化，自动加载推荐 ───────────────────────────────
watch(
  () => [form.field_id, form.pest_type],
  ([fieldId, pestType]) => {
    selectedRecommendId.value = null
    if (fieldId && pestType) {
      loadRecommendations(fieldId, pestType)
    } else {
      recommendWorkers.value = []
    }
  },
)

// ── 监听手动切换工人下拉 → 取消推荐高亮 ──────────────────────────────
watch(
  () => form.worker_id,
  (newVal) => {
    if (newVal !== selectedRecommendId.value) {
      selectedRecommendId.value = null
    }
  },
)

function normalizeListPayload(payload) {
  const list = payload?.items || payload?.results || payload?.list || payload || []
  return Array.isArray(list) ? list : []
}

function isAssignableWorker(worker) {
  return Boolean(
    worker?.user_id &&
    (worker.role == null || worker.role === '' || worker.role === 'worker') &&
    (worker.profile_status == null || worker.profile_status === 'active') &&
    (worker.status !== 'disabled') &&
    worker.is_active !== false,
  )
}

function workerOptionLabel(worker) {
  if (!worker) return ''
  return worker.username ? `${worker.name}（${worker.username}）` : worker.name
}

async function loadFields() {
  try {
    const res = await getFields()
    fields.value = normalizeListPayload(res.data)
  } catch (e) {
    console.error('Failed to load fields', e)
    fields.value = []
    ElMessage.error(e.message || '地块加载失败')
  }
}

async function loadWorkers() {
  try {
    const res = await getWorkers()
    workers.value = normalizeListPayload(res.data).filter(isAssignableWorker)
  } catch (e) {
    console.error('Failed to load workers', e)
    workers.value = []
  }
}

async function loadRecommendations(fieldId, pestType) {
  recommendLoading.value = true
  try {
    const res = await getRecommendWorkers({ field_id: fieldId, pest_type: pestType })
    recommendWorkers.value = (res.data?.workers || []).filter(isAssignableWorker)
  } catch (e) {
    console.error('Failed to load recommendations', e)
    recommendWorkers.value = []
    ElMessage.warning('推荐加载失败，请手动选择工人')
  } finally {
    recommendLoading.value = false
  }
}

function selectRecommendWorker(worker) {
  form.worker_id = worker.user_id
  selectedRecommendId.value = worker.user_id
}

function normalizeDeadline(value) {
  if (!value) return null
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toISOString()
}

async function handleSubmit() {
  await formRef.value.validate()

  // 忙碌/高负载工人二次确认
  if (form.worker_id != null) {
    const selectedWorker = workers.value.find(w => w.user_id === form.worker_id)
    if (selectedWorker && (selectedWorker.status === 'busy' || selectedWorker.active_tasks >= 3)) {
      try {
        await ElMessageBox.confirm(
          `该工人当前进行中任务 ${selectedWorker.active_tasks} 项，状态${selectedWorker.status === 'busy' ? '忙碌' : '繁忙'}，确认分配？`,
          '二次确认',
          { confirmButtonText: '确认分配', cancelButtonText: '取消', type: 'warning' },
        )
      } catch {
        return // 用户取消
      }
    }
  }

  loading.value = true
  try {
    const payload = {
      field_id: form.field_id,
      pest_type: form.pest_type,
      priority: form.priority,
      worker_id: form.worker_id,
      pesticide_name: form.pesticide_name,
      treatment_requirement: form.treatment_requirement,
      deadline: normalizeDeadline(form.deadline),
      note: form.note,
    }
    const res = await createManagerTask(payload)
    const task = res.data
    const assignedWorker =
      task?.worker?.name ||
      workers.value.find(w => w.user_id === form.worker_id)?.name ||
      ''
    const message =
      task?.status === 'assigned'
        ? `任务创建成功，状态：已分配给 ${assignedWorker}`
        : task?.status === 'pending'
          ? '任务创建成功，状态：待分配'
          : '任务创建成功'
    ElMessage.success(message)
    router.push('/manager/tasks')
  } catch (e) {
    ElMessage.error(e.message || '创建失败')
  } finally {
    loading.value = false
  }
}

const workerStatusMap = { idle: { label: '空闲', type: 'success' }, busy: { label: '忙碌', type: 'warning' }, offline: { label: '离线', type: 'info' } }

function statusTagType(status) {
  return workerStatusMap[status]?.type || 'info'
}

function statusLabel(status) {
  return workerStatusMap[status]?.label || status
}
</script>

<template>
  <div style="max-width:700px;">
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:20px;">
      <el-button @click="router.back()" circle size="small"><el-icon><ArrowLeft /></el-icon></el-button>
      <div>
        <h2 style="margin:0;font-size:20px;font-weight:600;">创建防治任务</h2>
        <p style="margin:0;font-size:14px;color:#86909c;">填写任务信息并指定执行工人</p>
      </div>
    </div>

    <el-card>
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top" size="default">

        <el-form-item label="关联地块" prop="field_id">
          <el-select v-model="form.field_id" placeholder="请选择地块" style="width:100%;" filterable>
            <el-option
              v-for="f in fields"
              :key="f.field_id"
              :label="`${f.field_name}（${f.crop_type}）`"
              :value="f.field_id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="虫害类型" prop="pest_type">
          <el-input v-model="form.pest_type" placeholder="请输入虫害类型，如：稻飞虱" />
          <div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:6px;">
            <el-tag
              v-for="pest in commonPests"
              :key="pest"
              size="small"
              style="cursor:pointer;"
              @click="form.pest_type = pest"
            >{{ pest }}</el-tag>
          </div>
        </el-form-item>

        <el-form-item label="紧急程度" prop="priority">
          <el-radio-group v-model="form.priority">
            <el-radio-button value="normal">普通</el-radio-button>
            <el-radio-button value="urgent">
              <span style="color:#f5222d;">🚨 紧急</span>
            </el-radio-button>
          </el-radio-group>
        </el-form-item>

        <el-form-item label="指定药剂">
          <el-input
            v-model="form.pesticide_name"
            maxlength="100"
            show-word-limit
            placeholder="请输入指定药剂，如吡虫啉、阿维菌素"
          />
        </el-form-item>

        <el-form-item label="防治要求">
          <el-input
            v-model="form.treatment_requirement"
            type="textarea"
            :rows="3"
            :maxlength="500"
            show-word-limit
            placeholder="请输入喷洒剂量、作业注意事项、防治要求等"
          />
        </el-form-item>

        <el-form-item label="截止时间">
          <el-date-picker
            v-model="form.deadline"
            type="datetime"
            placeholder="请选择截止时间"
            style="width:100%;"
          />
        </el-form-item>

        <!-- ── 智能推荐面板 ───────────────────────────────────────────── -->
        <el-form-item v-if="form.field_id && form.pest_type" label="智能推荐工人">
          <el-card shadow="never" v-loading="recommendLoading" style="border:1px solid #e4e7ed;">
            <template v-if="recommendWorkers.length">
              <div
                v-for="w in recommendWorkers"
                :key="w.user_id"
                :class="['recommend-item', { 'recommend-item--active': selectedRecommendId === w.user_id }]"
                @click="selectRecommendWorker(w)"
              >
                <div style="display:flex;align-items:center;gap:8px;flex:1;min-width:0;">
                  <span style="font-weight:600;white-space:nowrap;">{{ w.name }}</span>
                  <el-tag
                    v-for="tag in w.skill_tags"
                    :key="tag"
                    size="small"
                    type="info"
                    style="max-width:80px;overflow:hidden;text-overflow:ellipsis;"
                  >{{ tag }}</el-tag>
                  <el-tag :type="statusTagType(w.status)" size="small">{{ statusLabel(w.status) }}</el-tag>
                  <span style="font-size:12px;color:#86909c;">{{ w.active_tasks }}项任务</span>
                </div>
                <div style="display:flex;align-items:center;gap:8px;flex-shrink:0;">
                  <span style="font-size:12px;color:#86909c;max-width:180px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" :title="w.match_reason">{{ w.match_reason }}</span>
                  <el-tag type="primary" size="small" effect="dark">{{ w.match_score }}</el-tag>
                </div>
              </div>
            </template>
            <template v-else>
              <div style="text-align:center;color:#909399;padding:12px 0;">
                {{ recommendLoading ? '正在分析...' : '暂无可用工人' }}
              </div>
            </template>
          </el-card>
        </el-form-item>

        <el-form-item label="指定工人（可选，不指定则进入待分配队列）">
          <el-select v-model="form.worker_id" placeholder="请选择工人" clearable style="width:100%;">
            <el-option
              v-for="w in workers"
              :key="w.user_id"
              :value="w.user_id"
              :label="workerOptionLabel(w)"
            >
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <span>{{ workerOptionLabel(w) }}</span>
                <div style="display:flex;align-items:center;gap:8px;">
                  <el-tag :type="workerStatusMap[w.status]?.type" size="small">{{ workerStatusMap[w.status]?.label }}</el-tag>
                  <span style="font-size:12px;color:#86909c;">当前任务 {{ w.active_tasks }} 项</span>
                </div>
              </div>
            </el-option>
          </el-select>
        </el-form-item>

        <el-form-item label="备注（最多 500 字）">
          <el-input
            v-model="form.note"
            type="textarea"
            :rows="3"
            :maxlength="500"
            show-word-limit
            placeholder="可填写防治要求、注意事项等"
          />
        </el-form-item>

        <div style="display:flex;gap:12px;margin-top:8px;">
          <el-button type="primary" :loading="loading" @click="handleSubmit" style="min-width:120px;">
            创建任务
          </el-button>
          <el-button @click="router.back()">取消</el-button>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<style scoped>
.recommend-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.2s;
  gap: 12px;
}
.recommend-item:hover {
  background: #f0f5ff;
}
.recommend-item--active {
  background: #e6f4ff;
  border: 1px solid #409eff;
}
.recommend-item + .recommend-item {
  margin-top: 6px;
}
</style>
