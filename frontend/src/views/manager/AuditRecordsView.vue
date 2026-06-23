<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { exportAuditRecords, getAuditRecords } from '../../api/index.js'

const loading = ref(false)
const exportingFormat = ref(null)
const records = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const detailVisible = ref(false)
const currentRecord = ref(null)
const timeRange = ref([])

const filters = ref({
  record_type: '',
  action_type: '',
})

const recordTypeOptions = [
  { label: '全部类型', value: '' },
  { label: '操作记录', value: 'operation' },
  { label: '推荐记录', value: 'recommendation' },
]

const actionTypeOptions = [
  { label: '全部操作', value: '' },
  { label: '登录', value: 'login' },
  { label: '登出', value: 'logout' },
  { label: '任务状态变更', value: 'task_status_change' },
  { label: '日志导出', value: 'log_export' },
  { label: '账号变更', value: 'account_change' },
  { label: '工人推荐', value: 'worker_recommendation' },
]

const recordTypeLabelMap = {
  operation: '操作记录',
  recommendation: '推荐记录',
}

const actionTypeLabelMap = {
  login: '登录',
  logout: '登出',
  task_status_change: '任务状态变更',
  log_export: '日志导出',
  account_change: '账号变更',
  worker_recommendation: '工人推荐',
}

const currentWorkers = computed(() => {
  if (currentRecord.value?.record_type !== 'recommendation') return []
  return currentRecord.value?.detail?.workers || []
})

function buildQueryParams() {
  const params = {
    page: page.value,
    page_size: pageSize.value,
    record_type: filters.value.record_type || undefined,
    action_type: filters.value.action_type || undefined,
  }

  if (Array.isArray(timeRange.value) && timeRange.value.length === 2) {
    params.start_date = timeRange.value[0]
    params.end_date = timeRange.value[1]
  }

  return params
}

function buildExportParams(format) {
  const params = { ...buildQueryParams(), format }
  delete params.page
  delete params.page_size
  return params
}

function parseFilename(disposition) {
  if (!disposition) return ''
  const star = /filename\*=(?:UTF-8'')?([^;]+)/i.exec(disposition)
  if (star) {
    try {
      return decodeURIComponent(star[1].trim().replace(/^["']|["']$/g, ''))
    } catch {
      return ''
    }
  }
  const plain = /filename="?([^";]+)"?/i.exec(disposition)
  return plain ? plain[1].trim() : ''
}

function fallbackFilename(ext) {
  const d = new Date()
  const p = n => String(n).padStart(2, '0')
  const ts = `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`
  return `audit_records_${ts}.${ext}`
}

async function parseBlobError(blob, fallback) {
  if (!(blob instanceof Blob) || !blob.type?.includes('application/json')) return fallback
  try {
    const text = await blob.text()
    return JSON.parse(text).message || fallback
  } catch {
    return fallback
  }
}

async function loadRecords() {
  loading.value = true
  try {
    const res = await getAuditRecords(buildQueryParams())
    records.value = res.data.items || []
    total.value = res.data.total || 0
    page.value = res.data.page || 1
    pageSize.value = res.data.page_size || 20
  } catch (error) {
    records.value = []
    total.value = 0
    ElMessage.error(error.message || '加载操作记录失败')
  } finally {
    loading.value = false
  }
}

async function handleExport(format) {
  if (exportingFormat.value) return
  exportingFormat.value = format
  try {
    const res = await exportAuditRecords(buildExportParams(format))
    const blob = res.data
    const ext = format === 'pdf' ? 'pdf' : 'xlsx'

    if (blob instanceof Blob && blob.type?.includes('application/json')) {
      ElMessage.error(await parseBlobError(blob, '导出审计记录失败'))
      return
    }

    const filename = parseFilename(res.headers?.['content-disposition']) || fallbackFilename(ext)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)

    ElMessage.success(`已导出 ${filename}`)
    await loadRecords()
  } catch (error) {
    const message = await parseBlobError(error?.response?.data, error.message || '导出审计记录失败')
    ElMessage.error(message)
  } finally {
    exportingFormat.value = null
  }
}

async function handleSearch() {
  page.value = 1
  await loadRecords()
}

async function handlePageChange(nextPage) {
  page.value = nextPage
  await loadRecords()
}

function handleReset() {
  timeRange.value = []
  filters.value.record_type = ''
  filters.value.action_type = ''
  handleSearch()
}

function openDetail(record) {
  currentRecord.value = record
  detailVisible.value = true
}

function formatDateTime(value) {
  if (!value) return '-'
  return new Date(value).toLocaleString('zh-CN')
}

onMounted(loadRecords)
</script>

<template>
  <div class="audit-page">
    <div class="page-header">
      <div>
        <h2>操作记录</h2>
        <p>查看关键操作审计记录与工人推荐结果快照</p>
      </div>
      <div class="header-actions">
        <el-button
          @click="handleExport('xlsx')"
          :loading="exportingFormat === 'xlsx'"
          :disabled="!!exportingFormat"
        >
          <el-icon><Download /></el-icon>
          导出 Excel
        </el-button>
        <el-button
          @click="handleExport('pdf')"
          :loading="exportingFormat === 'pdf'"
          :disabled="!!exportingFormat"
        >
          <el-icon><Download /></el-icon>
          导出 PDF
        </el-button>
      </div>
    </div>

    <el-card class="filter-card">
      <el-form inline @submit.prevent>
        <el-form-item label="时间范围">
          <el-date-picker
            v-model="timeRange"
            type="daterange"
            unlink-panels
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            style="width: 260px;"
          />
        </el-form-item>
        <el-form-item label="记录类型">
          <el-select v-model="filters.record_type" style="width: 140px;">
            <el-option v-for="item in recordTypeOptions" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="操作类型">
          <el-select v-model="filters.action_type" style="width: 180px;">
            <el-option v-for="item in actionTypeOptions" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">
            <el-icon><Search /></el-icon>
            查询
          </el-button>
          <el-button @click="handleReset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card>
      <el-table :data="records" v-loading="loading" border stripe style="width: 100%;">
        <el-table-column label="类型" width="120">
          <template #default="{ row }">
            <el-tag :type="row.record_type === 'recommendation' ? 'success' : 'info'">
              {{ recordTypeLabelMap[row.record_type] || row.record_type }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" min-width="160">
          <template #default="{ row }">
            {{ actionTypeLabelMap[row.action_type] || row.action_type }}
          </template>
        </el-table-column>
        <el-table-column label="操作人" min-width="140">
          <template #default="{ row }">
            {{ row.actor?.name || row.actor?.username || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="对象" min-width="180">
          <template #default="{ row }">
            {{ row.target?.label || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="summary" label="摘要" min-width="280" show-overflow-tooltip />
        <el-table-column label="时间" width="180">
          <template #default="{ row }">
            {{ formatDateTime(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="详情" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">查看</el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-bar">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>

    <el-drawer v-model="detailVisible" title="记录详情" size="48%">
      <template v-if="currentRecord">
        <div class="detail-section">
          <div class="detail-title">基础信息</div>
          <el-descriptions :column="1" border>
            <el-descriptions-item label="记录类型">
              {{ recordTypeLabelMap[currentRecord.record_type] || currentRecord.record_type }}
            </el-descriptions-item>
            <el-descriptions-item label="操作类型">
              {{ actionTypeLabelMap[currentRecord.action_type] || currentRecord.action_type }}
            </el-descriptions-item>
            <el-descriptions-item label="操作人">
              {{ currentRecord.actor?.name || currentRecord.actor?.username || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="操作对象">
              {{ currentRecord.target?.label || '-' }}
            </el-descriptions-item>
            <el-descriptions-item label="摘要">
              {{ currentRecord.summary }}
            </el-descriptions-item>
            <el-descriptions-item label="时间">
              {{ formatDateTime(currentRecord.created_at) }}
            </el-descriptions-item>
          </el-descriptions>
        </div>

        <div v-if="currentRecord.record_type === 'recommendation'" class="detail-section">
          <div class="detail-title">候选工人快照</div>
          <el-table :data="currentWorkers" border size="small">
            <el-table-column prop="name" label="工人" min-width="120" />
            <el-table-column prop="status" label="状态" width="110" />
            <el-table-column prop="active_tasks" label="在途任务" width="110" />
            <el-table-column prop="area" label="区域" width="120" />
            <el-table-column prop="match_score" label="匹配分" width="100" />
          </el-table>
        </div>

        <div class="detail-section">
          <div class="detail-title">结构化明细</div>
          <pre class="detail-json">{{ JSON.stringify(currentRecord.detail || {}, null, 2) }}</pre>
        </div>
      </template>
    </el-drawer>
  </div>
</template>

<style scoped>
.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.header-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.filter-card {
  margin-bottom: 16px;
}

.pagination-bar {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.detail-section + .detail-section {
  margin-top: 20px;
}

.detail-title {
  margin-bottom: 12px;
  font-size: 14px;
  font-weight: 600;
  color: #111827;
}

.detail-json {
  margin: 0;
  padding: 14px 16px;
  background: #0f172a;
  color: #e2e8f0;
  border-radius: 12px;
  overflow: auto;
  font-size: 12px;
  line-height: 1.6;
}
</style>
