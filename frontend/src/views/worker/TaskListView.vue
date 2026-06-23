<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { getWorkerTasks } from '../../api/index.js'
import { pestZhName } from '../../utils/pestNames.js'

const router = useRouter()

const tasks = ref([])
const loading = ref(false)
const errorMessage = ref('')
const filterStatus = ref('all')
const emptyDescription = ref('暂无分配给你的任务')

// ── 分页状态 ────────────────────────────────────────────────────────
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)

// 各 Tab 计数（通过一次全量查询获取，用于 Badge）
const tabCounts = ref({ all: 0, active: 0, completed: 0, rejected: 0 })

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

const activeStatuses = ['assigned', 'confirmed', 'in_progress']

// Tab 切换映射到后端 status 参数
const tabStatusMap = {
  all: null,
  active: activeStatuses.join(','),
  completed: 'completed',
  rejected: 'rejected',
}

const counts = computed(() => ({
  all: tabCounts.value.all,
  active: tabCounts.value.active,
  completed: tabCounts.value.completed,
  rejected: tabCounts.value.rejected,
}))

// 后台获取各 Tab 计数（仅一次，page_size=1）
async function fetchTabCounts() {
  try {
    const [allRes, activeRes, doneRes, rejectedRes] = await Promise.all([
      getWorkerTasks({ page: 1, page_size: 1 }),
      getWorkerTasks({ page: 1, page_size: 1, status: activeStatuses.join(',') }),
      getWorkerTasks({ page: 1, page_size: 1, status: 'completed' }),
      getWorkerTasks({ page: 1, page_size: 1, status: 'rejected' }),
    ])
    tabCounts.value.all = allRes?.data?.total ?? 0
    tabCounts.value.active = activeRes?.data?.total ?? 0
    tabCounts.value.completed = doneRes?.data?.total ?? 0
    tabCounts.value.rejected = rejectedRes?.data?.total ?? 0
  } catch {
    // 计数获取失败不影响主流程
  }
}

onMounted(() => {
  loadTasks(true)
  fetchTabCounts()
})

// Tab 切换 → 重置 page=1 → 重新请求
watch(filterStatus, () => {
  loadTasks(true)
})

async function loadTasks(resetPage = false) {
  loading.value = true
  errorMessage.value = ''
  emptyDescription.value = '暂无分配给你的任务'

  try {
    if (resetPage) page.value = 1

    const params = {
      page: page.value,
      page_size: pageSize.value,
    }

    const statusParam = tabStatusMap[filterStatus.value]
    if (statusParam) {
      params.status = statusParam
    }

    const res = await getWorkerTasks(params)
    const data = res?.data
    tasks.value = normalizeTaskList(data).map(normalizeTask)
    total.value = data?.total ?? 0
    page.value = data?.page ?? 1
    pageSize.value = data?.page_size ?? 20
  } catch (error) {
    tasks.value = []
    total.value = 0
    errorMessage.value = formatError(error, '任务列表加载失败')
  } finally {
    loading.value = false
  }
}

function normalizeTaskList(data) {
  if (Array.isArray(data)) return data
  if (Array.isArray(data?.items)) return data.items
  if (Array.isArray(data?.results)) return data.results
  if (data && typeof data === 'object') return [data]
  return []
}

function normalizeTask(task) {
  return {
    ...task,
    field: task?.field || {},
    worker: task?.worker || {},
    note: task?.note || '',
  }
}

function formatError(error, fallback) {
  const code = error?.code || error?.status || error?.response?.status
  const message = error?.message || error?.detail

  if (code === 401 || code === 'UNAUTHORIZED') return '登录已过期或未登录，系统将返回登录页，请重新登录后查看任务。'
  if (code === 403 || code === 'FORBIDDEN') return '当前账号无权查看工人任务列表，请确认登录角色与权限。'
  if (code === 404 || code === 'NOT_FOUND') return '未找到任务列表接口或相关资源，请确认后端任务接口是否已提供。'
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

function onPageChange(newPage) {
  page.value = newPage
  loadTasks(false)
}

function onPageSizeChange(newSize) {
  pageSize.value = newSize
  loadTasks(true)
}
</script>

<template>
  <div class="worker-task-list">
    <div class="page-header">
      <h2>我的任务</h2>
      <p>查看分配给当前工人的防治任务</p>
    </div>

    <el-alert
      v-if="errorMessage"
      :title="errorMessage"
      type="error"
      show-icon
      :closable="false"
      class="task-alert"
    />

    <el-tabs v-model="filterStatus" class="task-tabs">
      <el-tab-pane name="all">
        <template #label>
          全部
          <el-badge v-if="counts.all" :value="counts.all" :max="99" class="tab-badge" />
        </template>
      </el-tab-pane>
      <el-tab-pane name="active">
        <template #label>
          进行中
          <el-badge v-if="counts.active" :value="counts.active" :max="99" class="tab-badge" />
        </template>
      </el-tab-pane>
      <el-tab-pane name="completed">
        <template #label>
          已完成
          <el-badge v-if="counts.completed" :value="counts.completed" :max="99" class="tab-badge" />
        </template>
      </el-tab-pane>
      <el-tab-pane name="rejected">
        <template #label>
          已拒绝
          <el-badge v-if="counts.rejected" :value="counts.rejected" :max="99" class="tab-badge" />
        </template>
      </el-tab-pane>
    </el-tabs>

    <div v-loading="loading" class="task-list-body">
      <el-empty
        v-if="!loading && !tasks.length"
        :description="emptyDescription"
      />

      <button
        v-for="task in tasks"
        :key="task.task_id"
        class="task-item"
        type="button"
        @click="router.push(`/worker/tasks/${task.task_id}`)"
      >
        <div class="task-main-row">
          <div class="task-title-group">
            <el-tag :type="priorityMeta(task.priority).type" size="small">
              {{ priorityMeta(task.priority).label }}
            </el-tag>
            <span class="task-title">{{ pestZhName(task.pest_type) }}</span>
          </div>
          <el-tag :type="statusMeta(task.status).type" size="small">
            {{ statusMeta(task.status).label }}
          </el-tag>
        </div>

        <div class="task-meta-grid">
          <div>
            <span class="meta-label">地块</span>
            <span>{{ task.field?.field_name || '-' }}</span>
          </div>
          <div>
            <span class="meta-label">作物</span>
            <span>{{ task.field?.crop_type || '-' }}</span>
          </div>
          <div>
            <span class="meta-label">工人</span>
            <span>{{ task.worker?.name || '-' }}</span>
          </div>
          <div>
            <span class="meta-label">创建时间</span>
            <span>{{ formatDate(task.create_time) }}</span>
          </div>
        </div>

        <div v-if="task.note" class="task-note">
          {{ task.note }}
        </div>

        <div class="task-link">查看详情 ></div>
      </button>
    </div>

    <!-- 分页 -->
    <div v-if="total > 0" style="display:flex;justify-content:center;margin-top:16px;">
      <el-pagination
        v-model:current-page="page"
        v-model:page-size="pageSize"
        :total="total"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next"
        @current-change="onPageChange"
        @size-change="onPageSizeChange"
      />
    </div>
  </div>
</template>

<style scoped>
.worker-task-list { max-width: 960px; }

.page-header { margin-bottom: 20px; }
.page-header h2 {
  margin: 0 0 6px;
  color: #111827;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.3px;
}
.page-header p { margin: 0; color: #9CA3AF; font-size: 14px; }

.task-alert { margin-bottom: 16px; }
.task-tabs { margin-bottom: 16px; }
.tab-badge { margin-left: 6px; }
.task-list-body { min-height: 220px; }

.task-item {
  display: block;
  width: 100%;
  margin-bottom: 12px;
  padding: 18px 20px;
  cursor: pointer;
  text-align: left;
  background: #fff;
  border: 1px solid #E5E7EB;
  border-radius: 12px;
  transition: border-color 0.2s, box-shadow 0.2s, transform 0.18s;
  box-shadow: 0 1px 3px rgba(0,0,0,0.04);
}
.task-item:hover {
  border-color: #A7D7B8;
  box-shadow: 0 6px 20px rgba(27,94,53,0.12);
  transform: translateY(-2px);
}

.task-main-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
}
.task-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.task-title {
  color: #111827;
  font-size: 16px;
  font-weight: 650;
}

.task-meta-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  color: #374151;
  font-size: 13px;
}
.task-meta-grid > div { min-width: 0; }
.meta-label {
  display: block;
  margin-bottom: 3px;
  color: #9CA3AF;
  font-size: 11px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.5px;
}

.task-note {
  margin-top: 12px;
  padding: 10px 14px;
  color: #4B5563;
  font-size: 13px;
  line-height: 1.6;
  background: #F0F7F3;
  border-radius: 8px;
  border-left: 3px solid #C8E6C9;
}

.task-link {
  margin-top: 14px;
  color: #1B5E35;
  font-size: 13px;
  font-weight: 500;
  text-align: right;
}

@media (max-width: 720px) {
  .task-meta-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .task-main-row { align-items: stretch; flex-direction: column; }
}
@media (max-width: 520px) {
  .task-meta-grid { grid-template-columns: 1fr; }
}
</style>
