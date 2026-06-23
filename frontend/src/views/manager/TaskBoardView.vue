<script setup>
import { ref, onMounted, onUnmounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { getTasks, updateTaskStatus, getWorkers, getFields } from '../../api/index.js'
import { ElMessage, ElMessageBox } from 'element-plus'
import { pestZhName } from '../../utils/pestNames.js'
import { priorityMeta, workerStatusMeta, kanbanColumns } from '../../utils/taskMaps.js'

const router = useRouter()
const tasks = ref([])
const workers = ref([])
const fields = ref([])
const loading = ref(false)
const loadError = ref('')
const showCancelDialog = ref(false)
const cancelingTask = ref(null)
const cancelReason = ref('')
const cancelLoading = ref(false)

const POLL_INTERVAL_MS = 5000
let pollTimer = null
let pestTypeTimer = null

const columns = kanbanColumns

// ── 筛选状态 ────────────────────────────────────────────────────────
const filters = ref({
  status: '',
  worker_id: '',
  field_id: '',
  pest_type: '',
  priority: '',
  date_range: null,
})

// ── 分页状态（看板默认较大 page_size，减少分列缺项）────────────────
const page = ref(1)
const pageSize = ref(100)
const total = ref(0)

const tasksByStatus = computed(() => {
  const map = {}
  columns.forEach(c => { map[c.status] = [] })
  tasks.value.forEach(t => { if (map[t.status]) map[t.status].push(t) })
  return map
})

function errMsg(e, fallback = '操作失败') {
  if (!e) return fallback
  if (e.code === 'ERR_NETWORK' || e.message === 'Network Error') return '网络异常，请检查网络连接后重试'
  if (e.code === 'ECONNABORTED') return '请求超时，请稍后重试'
  return e.message || e.detail || fallback
}

function formatDateTime(value) {
  if (!value) return '-'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '-'
  return d.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function buildParams(overrides = {}) {
  const f = filters.value
  const params = { ...overrides }

  if (f.status) params.status = f.status
  if (f.worker_id) params.worker_id = f.worker_id
  if (f.field_id) params.field_id = f.field_id
  if (f.pest_type && f.pest_type.trim()) params.pest_type = f.pest_type.trim()
  if (f.priority) params.priority = f.priority
  if (f.date_range && f.date_range.length === 2) {
    params.start_date = f.date_range[0] instanceof Date
      ? f.date_range[0].toISOString()
      : new Date(f.date_range[0]).toISOString()
    params.end_date = f.date_range[1] instanceof Date
      ? new Date(new Date(f.date_range[1]).setHours(23, 59, 59, 999)).toISOString()
      : new Date(new Date(f.date_range[1]).setHours(23, 59, 59, 999)).toISOString()
  }

  return params
}

async function load(resetPage = false, { silent = false } = {}) {
  if (!silent) loading.value = true
  try {
    if (resetPage) page.value = 1
    const params = buildParams({
      page: page.value,
      page_size: pageSize.value,
    })

    const [t, w, f] = await Promise.all([
      getTasks(params),
      getWorkers({ page: 1, page_size: 100 }),
      getFields({ page: 1, page_size: 100, status: 'all' }),
    ])

    const data = t?.data
    tasks.value = data?.items ?? []
    total.value = data?.total ?? 0
    page.value = data?.page ?? 1
    pageSize.value = data?.page_size ?? pageSize.value
    workers.value = w?.data?.items ?? []
    fields.value = f?.data?.items ?? []
    loadError.value = ''
  } catch (e) {
    loadError.value = errMsg(e, '加载任务看板失败')
    if (!silent) ElMessage.error(loadError.value)
  } finally {
    if (!silent) loading.value = false
  }
}

function startPolling() {
  stopPolling()
  pollTimer = setInterval(() => load(false, { silent: true }), POLL_INTERVAL_MS)
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer)
    pollTimer = null
  }
}

onMounted(() => {
  load(true)
  startPolling()
})

onUnmounted(() => {
  stopPolling()
  if (pestTypeTimer) clearTimeout(pestTypeTimer)
})

function onFilterChange(source) {
  if (source === 'pest_type') {
    if (pestTypeTimer) clearTimeout(pestTypeTimer)
    pestTypeTimer = setTimeout(() => load(true), 300)
    return
  }
  load(true)
}

function onDateRangeChange(val) {
  if (!val || val.length === 0) {
    filters.value.date_range = null
  }
  load(true)
}

function onPageChange(newPage) {
  page.value = newPage
  load(false)
}

function onPageSizeChange(newSize) {
  pageSize.value = newSize
  load(true)
}

function onClearFilters() {
  filters.value = {
    status: '',
    worker_id: '',
    field_id: '',
    pest_type: '',
    priority: '',
    date_range: null,
  }
  load(true)
}

function onWorkerChipClick(userId) {
  filters.value.worker_id = filters.value.worker_id === userId ? '' : userId
  load(true)
}

const activeFilterCount = computed(() => {
  let count = 0
  if (filters.value.status) count++
  if (filters.value.worker_id) count++
  if (filters.value.field_id) count++
  if (filters.value.pest_type && filters.value.pest_type.trim()) count++
  if (filters.value.priority) count++
  if (filters.value.date_range && filters.value.date_range.length === 2) count++
  return count
})

// ── 管理端真实支持的任务操作 ───────────────────────────────────────
const actionMeta = {
  cancel: { label: '取消', type: 'info', needReason: true },
}

const statusActions = {
  pending: ['cancel'],
  assigned: ['cancel'],
  confirmed: ['cancel'],
  in_progress: ['cancel'],
  completed: [],
  rejected: [],
  cancelled: [],
}

async function doAction(task, action) {
  if (action === 'cancel') {
    cancelingTask.value = task
    cancelReason.value = ''
    showCancelDialog.value = true
    return
  }
  const meta = actionMeta[action]
  if (!meta) return
  try {
    let note
    if (meta.needReason) {
      const { value } = await ElMessageBox.prompt(`请输入${meta.label}原因`, `${meta.label}任务 #${task.task_id}`, {
        confirmButtonText: '确定', cancelButtonText: '返回',
        inputPattern: /\S+/, inputErrorMessage: '请填写原因',
      })
      note = value
    } else {
      await ElMessageBox.confirm(`确定要${meta.label}该任务吗？`, `${meta.label}任务 #${task.task_id}`, {
        confirmButtonText: '确定', cancelButtonText: '返回', type: 'warning',
      })
    }
    await updateTaskStatus(task.task_id, { action, note })
    ElMessage.success(`${meta.label}成功`)
    await load(false)
  } catch (e) {
    if (e === 'cancel' || e === 'close') return
    ElMessage.error(errMsg(e, `${meta.label}失败`))
  }
}

async function doCancelConfirm() {
  if (!cancelingTask.value) return
  cancelLoading.value = true
  try {
    await updateTaskStatus(cancelingTask.value.task_id, { action: 'cancel', note: cancelReason.value, version: cancelingTask.value.version ?? 0 })
    ElMessage.success('任务已取消')
    showCancelDialog.value = false
    await load(false)
  } catch (e) {
    ElMessage.error(errMsg(e, '取消失败'))
  } finally {
    cancelLoading.value = false
  }
}
</script>

<template>
  <div>
    <!-- ── Header ─────────────────────────────────────── -->
    <div class="board-header">
      <div class="page-header" style="margin:0;">
        <h2>任务看板</h2>
        <p>防治任务全局状态视图 · 每 {{ POLL_INTERVAL_MS / 1000 }} 秒自动刷新</p>
      </div>
      <div class="board-actions">
        <el-button :loading="loading" class="board-btn" @click="load(false)">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        <el-button type="primary" class="board-btn" @click="router.push('/manager/tasks/create')">
          <el-icon><Plus /></el-icon> 创建任务
        </el-button>
      </div>
    </div>

    <!-- ── 筛选栏 ──────────────────────────────────────── -->
    <div class="board-panel filter-panel">
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="状态">
          <el-select
            v-model="filters.status"
            placeholder="全部"
            clearable
            style="width:130px;"
            @change="onFilterChange('status')"
          >
            <el-option
              v-for="col in columns"
              :key="col.status"
              :label="col.label"
              :value="col.status"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="工人">
          <el-select
            v-model="filters.worker_id"
            placeholder="全部"
            clearable
            style="width:140px;"
            @change="onFilterChange('worker_id')"
          >
            <el-option
              v-for="w in workers"
              :key="w.user_id"
              :label="w.name"
              :value="w.user_id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="地块">
          <el-select
            v-model="filters.field_id"
            placeholder="全部"
            clearable
            style="width:150px;"
            @change="onFilterChange('field_id')"
          >
            <el-option
              v-for="f in fields"
              :key="f.field_id"
              :label="f.field_name"
              :value="f.field_id"
            />
          </el-select>
        </el-form-item>

        <el-form-item label="虫害">
          <el-input
            v-model="filters.pest_type"
            placeholder="输入关键词搜索"
            clearable
            style="width:170px;"
            @input="onFilterChange('pest_type')"
            @clear="onFilterChange('pest_type')"
          />
        </el-form-item>

        <el-form-item label="优先级">
          <el-select
            v-model="filters.priority"
            placeholder="全部"
            clearable
            style="width:110px;"
            @change="onFilterChange('priority')"
          >
            <el-option label="紧急" value="urgent" />
            <el-option label="普通" value="normal" />
          </el-select>
        </el-form-item>

        <el-form-item label="创建时间">
          <el-date-picker
            v-model="filters.date_range"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            style="width:240px;"
            @change="onDateRangeChange"
          />
        </el-form-item>

        <el-form-item v-if="activeFilterCount > 0">
          <el-button type="default" @click="onClearFilters">清除筛选</el-button>
        </el-form-item>
      </el-form>
    </div>

    <!-- ── 工人分布 ─────────────────────────────────────── -->
    <div class="board-panel workers-panel">
      <div class="workers-header">
        <span class="workers-title">工人分布</span>
        <span class="workers-hint">点击工人姓名可筛选看板任务</span>
      </div>
      <div v-if="workers.length" class="workers-scroll">
        <div
          v-for="w in workers"
          :key="w.user_id"
          class="worker-chip"
          :class="{ 'worker-chip--active': filters.worker_id === w.user_id }"
          @click="onWorkerChipClick(w.user_id)"
        >
          <div class="worker-chip-header">
            <span class="worker-chip-name">{{ w.name }}</span>
            <el-tag :type="workerStatusMeta(w.status).type" size="small">
              {{ workerStatusMeta(w.status).label }}
            </el-tag>
          </div>
          <div class="worker-chip-tasks">
            进行中任务
            <el-badge
              :value="w.active_tasks ?? 0"
              :max="99"
              :type="(w.active_tasks ?? 0) > 2 ? 'warning' : 'primary'"
              class="worker-chip-badge"
            />
          </div>
        </div>
      </div>
      <el-empty v-else :image-size="48" description="暂无工人数据" />
    </div>

    <!-- ── 错误提示 ─────────────────────────────────────── -->
    <el-alert
      v-if="loadError"
      :title="loadError"
      type="error"
      show-icon
      class="board-error"
    >
      <template #default>
        <el-button type="primary" link @click="load(false)">重试</el-button>
      </template>
    </el-alert>

    <!-- ── Kanban board ─────────────────────────────────── -->
    <div v-loading="loading" class="kanban-board">
      <div
        v-for="col in columns"
        :key="col.status"
        class="kanban-col"
      >
        <!-- Column header -->
        <div class="kanban-col-header" :style="{ background: col.bg }">
          <div class="kanban-col-header-inner">
            <el-icon class="kanban-col-icon" :style="{ color: col.color }">
              <component :is="col.icon" />
            </el-icon>
            <span class="kanban-col-label" :style="{ color: col.color }">{{ col.label }}</span>
          </div>
          <span class="kanban-col-badge" :style="{ background: col.color }">
            {{ tasksByStatus[col.status]?.length || 0 }}
          </span>
        </div>

        <!-- Column body -->
        <div class="kanban-col-body">
          <div
            v-for="task in tasksByStatus[col.status]"
            :key="task.task_id"
            class="kanban-card"
            @click="router.push(`/manager/tasks/${task.task_id}`)"
          >
            <div class="kanban-card-top">
              <el-tag :type="priorityMeta(task.priority).type" size="small">
                {{ priorityMeta(task.priority).label }}
              </el-tag>
              <span class="kanban-card-id">#{{ task.task_id }}</span>
            </div>
            <div class="kanban-card-title">{{ pestZhName(task.pest_type) }}</div>
            <div class="kanban-card-field">
              <el-icon class="kanban-card-icon"><Location /></el-icon>
              {{ task.field?.field_name || '-' }}
            </div>
            <div class="kanban-card-worker">
              <el-icon class="kanban-card-icon"><User /></el-icon>
              {{ task.worker?.name || '未分配' }}
            </div>
            <div class="kanban-card-date">{{ formatDateTime(task.create_time) }}</div>

            <div
              v-if="statusActions[task.status]?.length"
              class="kanban-card-actions"
              @click.stop
            >
              <el-button
                v-for="act in statusActions[task.status]"
                :key="act"
                :type="actionMeta[act].type"
                size="small"
                plain
                @click.stop="doAction(task, act)"
              >{{ actionMeta[act].label }}</el-button>
            </div>
          </div>

          <el-empty v-if="!tasksByStatus[col.status]?.length" :image-size="48" description="暂无任务" />
        </div>
      </div>
    </div>

    <!-- ── 分页 ─────────────────────────────────────────── -->
    <div v-if="total > 0" class="pagination-row">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[20, 50, 100]"
        layout="total, sizes, prev, pager, next"
        @current-change="onPageChange"
        @size-change="onPageSizeChange"
      />
    </div>
  </div>

  <!-- ── Cancel task dialog ──────────────────────────── -->
  <el-dialog v-model="showCancelDialog" title="取消任务" width="420px" :close-on-click-modal="false">
    <el-alert
      title="确认取消此任务？此操作不可撤销"
      type="warning"
      :closable="false"
      show-icon
      class="cancel-alert"
    />
    <el-form>
      <el-form-item label="取消原因" label-width="80px">
        <el-input
          v-model="cancelReason"
          type="textarea"
          :rows="3"
          placeholder="请输入取消原因（选填，最多 500 字）"
          maxlength="500"
          show-word-limit
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="showCancelDialog = false">返回</el-button>
      <el-button type="danger" :loading="cancelLoading" @click="doCancelConfirm">确认取消</el-button>
    </template>
  </el-dialog>
</template>

<style scoped>
/* ── Board header ─────────────────────────────────── */
.board-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 20px;
}

.board-actions {
  display: flex;
  gap: 8px;
}

.board-btn {
  border-radius: 8px !important;
}

/* ── Shared panel style ───────────────────────────── */
.board-panel {
  background: #fff;
  border-radius: 12px;
  margin-bottom: 16px;
  box-shadow: 0 1px 4px rgba(27, 94, 53, 0.06);
  border: 1px solid #E5E7EB;
}

/* ── Filter panel ─────────────────────────────────── */
.filter-panel {
  padding: 16px;
}

.filter-form {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0;
}

/* ── Workers panel ────────────────────────────────── */
.workers-panel {
  padding: 14px 16px;
}

.workers-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.workers-title {
  font-weight: 600;
  font-size: 14px;
  color: #111827;
}

.workers-hint {
  font-size: 12px;
  color: #9CA3AF;
}

.workers-scroll {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  padding-bottom: 4px;
}

.worker-chip {
  flex: 0 0 auto;
  min-width: 160px;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid #E5E7EB;
  background: #F9FAFB;
  cursor: pointer;
  transition: all 0.15s;
}

.worker-chip--active {
  border: 2px solid #1B5E35;
  background: #E8F5E9;
}

.worker-chip-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.worker-chip-name {
  font-weight: 600;
  font-size: 13px;
  color: #111827;
}

.worker-chip-tasks {
  font-size: 12px;
  color: #6B7280;
}

.worker-chip-badge {
  margin-left: 6px;
}

/* ── Error alert ──────────────────────────────────── */
.board-error {
  margin-bottom: 16px;
}

/* ── Kanban board ─────────────────────────────────── */
.kanban-board {
  display: flex;
  gap: 14px;
  overflow-x: auto;
  padding-bottom: 16px;
  align-items: flex-start;
  min-height: 400px;
}

.kanban-col {
  flex: 0 0 226px;
  min-height: 400px;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid #E5E7EB;
  box-shadow: 0 1px 4px rgba(27, 94, 53, 0.06);
}

.kanban-col-header {
  padding: 11px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border-bottom: 1px solid #E5E7EB;
}

.kanban-col-header-inner {
  display: flex;
  align-items: center;
  gap: 6px;
}

.kanban-col-icon {
  font-size: 14px;
}

.kanban-col-label {
  font-weight: 700;
  font-size: 13px;
}

.kanban-col-badge {
  min-width: 20px;
  height: 20px;
  border-radius: 20px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 700;
  padding: 0 6px;
  color: #fff;
}

.kanban-col-body {
  background: #F8FAFC;
  padding: 8px;
  min-height: 360px;
}

/* ── Kanban card ──────────────────────────────────── */
.kanban-card {
  background: #fff;
  border-radius: 10px;
  padding: 12px;
  margin-bottom: 8px;
  cursor: pointer;
  border: 1px solid #E5E7EB;
  transition: box-shadow 0.18s, transform 0.15s;
}

.kanban-card:hover {
  box-shadow: 0 4px 14px rgba(27, 94, 53, 0.12);
  transform: translateY(-1px);
}

.kanban-card-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 8px;
}

.kanban-card-id {
  font-size: 11px;
  color: #D1D5DB;
  font-weight: 500;
}

.kanban-card-title {
  font-size: 14px;
  font-weight: 600;
  color: #111827;
  margin-bottom: 6px;
  line-height: 1.4;
}

.kanban-card-field,
.kanban-card-worker {
  font-size: 12px;
  color: #9CA3AF;
  margin-bottom: 6px;
  display: flex;
  align-items: center;
  gap: 4px;
}

.kanban-card-worker {
  color: #6B7280;
}

.kanban-card-icon {
  font-size: 12px;
}

.kanban-card-date {
  font-size: 11px;
  color: #D1D5DB;
}

.kanban-card-actions {
  margin-top: 10px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  border-top: 1px dashed #F0F0F0;
  padding-top: 8px;
}

/* ── Pagination ───────────────────────────────────── */
.pagination-row {
  display: flex;
  justify-content: center;
  margin-top: 16px;
}

/* ── Cancel dialog ────────────────────────────────── */
.cancel-alert {
  margin-bottom: 16px;
}
</style>
