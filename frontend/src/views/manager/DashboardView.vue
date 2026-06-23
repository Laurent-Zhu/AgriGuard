<script setup>
import { ref, computed, onMounted } from 'vue'
import { getDashboardStats, getTasks } from '../../api/index.js'
import { pestZhName } from '../../utils/pestNames.js'

const EMPTY_STATS = {
  total_tasks: 0,
  pending_tasks: 0,
  in_progress_tasks: 0,
  completed_tasks: 0,
  high_risk_fields: null,
}

const stats = ref(null)
const recentTasks = ref([])

onMounted(async () => {
  try {
    const s = await getDashboardStats()
    stats.value = { ...EMPTY_STATS, ...(s.data || {}) }
  } catch {
    stats.value = { ...EMPTY_STATS }
  }

  try {
    const t = await getTasks({ page_size: 5 })
    recentTasks.value = (t.data?.items || []).slice(0, 6)
  } catch {
    recentTasks.value = []
  }
})

const statusMap = {
  pending:     { label: '待分配',  color: '#6B7280', bg: '#F3F4F6', dot: '#9CA3AF' },
  assigned:    { label: '已分配',  color: '#92400E', bg: '#FFFBEB', dot: '#F59E0B' },
  confirmed:   { label: '已确认',  color: '#1D4ED8', bg: '#EFF6FF', dot: '#3B82F6' },
  in_progress: { label: '进行中',  color: '#1E40AF', bg: '#DBEAFE', dot: '#3B82F6' },
  completed:   { label: '已完成',  color: '#15803D', bg: '#F0FDF4', dot: '#22C55E' },
  rejected:    { label: '已拒绝',  color: '#B91C1C', bg: '#FEF2F2', dot: '#EF4444' },
  cancelled:   { label: '已取消',  color: '#6B7280', bg: '#F3F4F6', dot: '#9CA3AF' },
}
const priorityMap = {
  urgent: { label: '紧急', color: '#B91C1C', bg: '#FEF2F2' },
  normal: { label: '普通', color: '#374151', bg: '#F3F4F6' },
}

const statItems = [
  { label: '任务总数',   key: 'total_tasks',      icon: 'Calendar',    color: '#1B5E35', bg: 'rgba(27,94,53,0.08)',   iconColor: '#1B5E35' },
  { label: '进行中',     key: 'in_progress_tasks', icon: 'Clock',       color: '#1E40AF', bg: 'rgba(59,130,246,0.08)', iconColor: '#3B82F6' },
  { label: '已完成',     key: 'completed_tasks',   icon: 'CircleCheck', color: '#15803D', bg: 'rgba(34,197,94,0.08)',  iconColor: '#22C55E' },
  { label: '高风险地块', key: 'high_risk_fields',  icon: 'Warning',     color: '#B91C1C', bg: 'rgba(239,68,68,0.08)',  iconColor: '#EF4444' },
]

const distItems = computed(() => {
  const s = stats.value
  const countMap = {
    pending:     s?.pending_tasks     ?? null,
    in_progress: s?.in_progress_tasks ?? null,
    completed:   s?.completed_tasks   ?? null,
  }
  return Object.entries(statusMap).map(([key, meta]) => ({
    key,
    ...meta,
    count: countMap[key] ?? null,
  }))
})
</script>

<template>
  <div class="dashboard">
    <div class="page-header">
      <h2>指挥总览</h2>
      <p>今日病虫害防治工作实时概况</p>
    </div>

    <!-- ── Stat cards ──────────────────────────────── -->
    <div class="stat-grid">
      <div
        v-for="item in statItems"
        :key="item.label"
        class="stat-card-new"
      >
        <div class="stat-icon" :style="{ background: item.bg }">
          <el-icon :style="{ fontSize: '22px', color: item.iconColor }">
            <component :is="item.icon" />
          </el-icon>
        </div>
        <div class="stat-content">
          <div class="stat-label-new">{{ item.label }}</div>
          <div class="stat-value" :style="{ color: item.color }">
            <el-skeleton-item v-if="!stats" variant="text" style="width:40px; height:32px;" />
            <span v-else>{{ stats[item.key] ?? 0 }}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- ── Pending alert ───────────────────────────── -->
    <div v-if="stats && stats.pending_tasks > 0" class="pending-alert">
      <el-icon style="color:#F59E0B; font-size:18px;"><Warning /></el-icon>
      <span>
        当前有 <strong>{{ stats.pending_tasks }}</strong> 个任务待分配工人
      </span>
      <el-button
        size="small"
        type="warning"
        class="pending-cta"
        @click="$router.push('/manager/tasks')"
      >立即分配</el-button>
    </div>

    <!-- ── Main grid ───────────────────────────────── -->
    <el-row :gutter="20" class="main-grid">
      <!-- Recent tasks -->
      <el-col :span="16">
        <el-card>
          <template #header>
            <div class="card-header-row">
              <span>最近任务</span>
              <el-button link type="primary" class="ag-link-button-on-primary" @click="$router.push('/manager/tasks')">
                查看全部 <el-icon><ArrowRight /></el-icon>
              </el-button>
            </div>
          </template>

          <div v-if="!recentTasks.length && !stats" class="table-loading">
            <el-skeleton :rows="5" animated />
          </div>

          <div v-else-if="!recentTasks.length" class="table-empty">
            <el-empty description="暂无任务" :image-size="80" />
          </div>

          <div v-else class="task-list">
            <div
              v-for="task in recentTasks"
              :key="task.task_id"
              class="task-row"
              @click="$router.push(`/manager/tasks/${task.task_id}`)"
            >
              <!-- Priority dot -->
              <div
                class="priority-dot"
                :style="{ background: priorityMap[task.priority]?.color || '#9CA3AF' }"
              ></div>

              <div class="task-row-main">
                <div class="task-row-name">{{ pestZhName(task.pest_type) }}</div>
                <div class="task-row-field">{{ task.field?.field_name || '—' }}</div>
              </div>

              <div class="task-row-badges">
                <span
                  class="mini-badge"
                  :style="{ color: priorityMap[task.priority]?.color, background: priorityMap[task.priority]?.bg }"
                >{{ priorityMap[task.priority]?.label || '普通' }}</span>
                <span
                  class="mini-badge"
                  :style="{ color: statusMap[task.status]?.color, background: statusMap[task.status]?.bg }"
                >{{ statusMap[task.status]?.label || task.status }}</span>
              </div>

              <div class="task-row-worker">{{ task.worker?.name || '未分配' }}</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <!-- Quick actions -->
      <el-col :span="8">
        <el-card style="margin-bottom: 20px;">
          <template #header><span>快捷操作</span></template>
          <div class="quick-actions">
            <button class="quick-action-btn quick-action-primary" @click="$router.push('/manager/tasks/create')">
              <el-icon><Plus /></el-icon>
              <span>创建防治任务</span>
            </button>
            <button class="quick-action-btn" @click="$router.push('/manager/prediction')">
              <el-icon style="color:#3B82F6;"><DataLine /></el-icon>
              <span>查看风险预测</span>
            </button>
            <button class="quick-action-btn" @click="$router.push('/manager/logs')">
              <el-icon style="color:#6B7280;"><Document /></el-icon>
              <span>查询作业日志</span>
            </button>
            <button class="quick-action-btn" @click="$router.push('/manager/data/fields')">
              <el-icon style="color:#22C55E;"><Location /></el-icon>
              <span>管理地块信息</span>
            </button>
          </div>
        </el-card>

        <el-card>
          <template #header><span>任务状态分布</span></template>
          <div class="status-summary">
            <div
              v-for="item in distItems"
              :key="item.key"
              class="status-row"
            >
              <div class="status-dot" :style="{ background: item.dot }"></div>
              <span class="status-row-label">{{ item.label }}</span>
              <span v-if="item.count !== null" class="status-row-count">{{ item.count }}</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
.dashboard { max-width: 1200px; }

/* Stat grid */
.stat-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 16px;
  margin-bottom: 20px;
}
.stat-card-new {
  background: #fff;
  border: 1px solid var(--ag-border, #E5E7EB);
  border-radius: 14px;
  padding: 20px;
  display: flex;
  align-items: center;
  gap: 16px;
  box-shadow: 0 1px 4px rgba(27,94,53,0.06);
  transition: box-shadow 0.2s, transform 0.18s;
}
.stat-card-new:hover {
  box-shadow: 0 6px 18px rgba(27,94,53,0.1);
  transform: translateY(-2px);
}
.stat-icon {
  width: 52px;
  height: 52px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.stat-content { min-width: 0; }
.stat-label-new {
  font-size: 12px;
  color: var(--ag-text-tertiary, #9CA3AF);
  font-weight: 500;
  margin-bottom: 6px;
  letter-spacing: 0.2px;
}
.stat-value {
  font-size: 30px;
  font-weight: 700;
  line-height: 1;
  letter-spacing: -0.5px;
}

/* Pending alert */
.pending-alert {
  background: #FFFBEB;
  border: 1px solid #FDE68A;
  border-left: 4px solid #F59E0B;
  border-radius: 10px;
  padding: 12px 16px;
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 20px;
  font-size: 14px;
  color: #92400E;
}
.pending-cta {
  margin-left: auto;
}

/* Main grid */
.main-grid { margin-bottom: 0; }

.card-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

/* Task list rows */
.table-loading, .table-empty { padding: 8px 0; }

.task-list { display: flex; flex-direction: column; gap: 2px; }

.task-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 8px;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.15s;
}
.task-row:hover { background: var(--ag-sage, #E8F5E9); }

.priority-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.task-row-main { flex: 1; min-width: 0; }
.task-row-name {
  font-size: 14px;
  font-weight: 500;
  color: #111827;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.task-row-field {
  font-size: 12px;
  color: #9CA3AF;
  margin-top: 2px;
}

.task-row-badges {
  display: flex;
  gap: 6px;
  flex-shrink: 0;
}
.mini-badge {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 20px;
  white-space: nowrap;
}

.task-row-worker {
  font-size: 12px;
  color: #6B7280;
  min-width: 56px;
  text-align: right;
  flex-shrink: 0;
}

/* Quick actions */
.quick-actions { display: flex; flex-direction: column; gap: 8px; }

.quick-action-btn {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  height: 42px;
  padding: 0 14px;
  border-radius: 8px;
  border: 1px solid #E5E7EB;
  background: #F9FAFB;
  font-size: 14px;
  color: #374151;
  cursor: pointer;
  transition: all 0.15s;
  font-family: inherit;
  font-weight: 500;
}
.quick-action-btn:hover {
  border-color: #C8E6C9;
  background: #E8F5E9;
  color: #1B5E35;
}
.quick-action-primary {
  background: linear-gradient(135deg, #1B5E35, #2E7D52);
  color: #fff;
  border-color: transparent;
}
.quick-action-primary:hover {
  background: linear-gradient(135deg, #145229, #1B5E35);
  color: #fff;
  border-color: transparent;
}

/* Status summary */
.status-summary { display: flex; flex-direction: column; gap: 6px; }
.status-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 4px 0;
}
.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.status-row-label {
  font-size: 13px;
  color: #4B5563;
  flex: 1;
}
.status-row-count {
  font-size: 13px;
  font-weight: 600;
  color: #111827;
  font-variant-numeric: tabular-nums;
}

@media (max-width: 900px) {
  .stat-grid { grid-template-columns: repeat(2, 1fr); }
}
</style>
