<script setup>
import { ref, onMounted } from 'vue'
import { getLogs, exportLogs, getFields, getWorkers } from '../../api/index.js'
import { ElMessage } from 'element-plus'
import { pestZhName } from '../../utils/pestNames.js'

const logs = ref([])
const fields = ref([])
const workers = ref([])
const loading = ref(false)
const exportingFormat = ref(null) // 'xlsx' | 'pdf' | null，导出中防重复点击
const total = ref(0)
const page = ref(1)

const filters = ref({ start_date: '', end_date: '', field_id: null, worker_id: null, pest_type: '' })

onMounted(async () => {
  const [f, w] = await Promise.all([getFields({ status: 'all' }), getWorkers()])
  fields.value = f.data.items
  workers.value = w.data.items
  await loadLogs()
})

function buildLogQueryParams() {
  const params = { page: page.value, page_size: 20, ...filters.value }
  Object.keys(params).forEach(key => {
    if (params[key] === '' || params[key] === null || params[key] === undefined) {
      delete params[key]
    }
  })
  return params
}

function getErrorMessage(error, fallback) {
  return error?.message || fallback
}

async function loadLogs() {
  loading.value = true
  try {
    const res = await getLogs(buildLogQueryParams())
    logs.value = res.data.items
    total.value = res.data.total
  } catch (error) {
    logs.value = []
    total.value = 0
    ElMessage.error(getErrorMessage(error, '加载日志失败，请稍后重试'))
  } finally {
    loading.value = false
  }
}

async function handleSearch() {
  page.value = 1
  await loadLogs()
}

async function handlePageChange(nextPage) {
  page.value = nextPage
  await loadLogs()
}

// 从 Content-Disposition 解析文件名，兼容 filename*=UTF-8'' 与 filename="..."
function parseFilename(disposition) {
  if (!disposition) return ''
  const star = /filename\*=(?:UTF-8'')?([^;]+)/i.exec(disposition)
  if (star) { try { return decodeURIComponent(star[1].trim().replace(/^["']|["']$/g, '')) } catch { /* ignore */ } }
  const plain = /filename="?([^";]+)"?/i.exec(disposition)
  return plain ? plain[1].trim() : ''
}

// 兜底文件名：logs_YYYYMMDD_HHmmss.<ext>
function fallbackFilename(ext) {
  const d = new Date()
  const p = n => String(n).padStart(2, '0')
  const ts = `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}_${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`
  return `logs_${ts}.${ext}`
}

async function doExport(format) {
  if (exportingFormat.value) return
  exportingFormat.value = format
  try {
    // 清洗筛选条件（去掉空值），与 loadLogs 保持一致
    const params = { format, ...filters.value }
    Object.keys(params).forEach(k => !params[k] && delete params[k])

    const res = await exportLogs(params)
    const blob = res.data

    // 错误 JSON 被包在 Blob 中（responseType:'blob'），需读出文本解析 message
    if (blob.type && blob.type.includes('application/json')) {
      const text = await blob.text()
      let msg = '导出失败'
      try { msg = JSON.parse(text).message || msg } catch { /* 非 JSON，沿用默认 */ }
      ElMessage.error(msg)
      return
    }

    const ext = format === 'pdf' ? 'pdf' : 'xlsx'
    const filename = parseFilename(res.headers?.['content-disposition']) || fallbackFilename(ext)

    // 触发浏览器下载
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)

    ElMessage.success(`已导出 ${filename}`)
  } catch (e) {
    // 网络/解析等异常：尝试从 blob 中读 message，否则用通用提示
    let msg = e?.message || '导出失败，请稍后重试'
    const blob = e?.response?.data
    if (blob instanceof Blob && blob.type?.includes('application/json')) {
      try { msg = JSON.parse(await blob.text()).message || msg } catch { /* ignore */ }
    }
    ElMessage.error(msg)
  } finally {
    exportingFormat.value = null
  }
}

function resetFilters() {
  filters.value = { start_date: '', end_date: '', field_id: null, worker_id: null, pest_type: '' }
  handleSearch()
}
</script>

<template>
  <div>
    <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:20px;">
      <div class="page-header" style="margin:0;">
        <h2>作业日志</h2>
        <p>查询和导出防治作业记录</p>
      </div>
      <div style="display:flex;gap:8px;">
        <el-button
          @click="doExport('xlsx')"
          :loading="exportingFormat === 'xlsx'"
          :disabled="!!exportingFormat"
        >
          <el-icon><Download /></el-icon> 导出 Excel
        </el-button>
        <el-button
          @click="doExport('pdf')"
          :loading="exportingFormat === 'pdf'"
          :disabled="!!exportingFormat"
        >
          <el-icon><Download /></el-icon> 导出 PDF
        </el-button>
      </div>
    </div>

    <!-- Filters -->
    <el-card style="margin-bottom:16px;">
      <el-form inline @submit.prevent>
        <el-form-item label="时间范围">
          <el-date-picker
            v-model="filters.start_date"
            type="date"
            placeholder="开始日期"
            value-format="YYYY-MM-DD"
            style="width:140px;"
          />
          <span style="margin:0 8px;color:#86909c;">至</span>
          <el-date-picker
            v-model="filters.end_date"
            type="date"
            placeholder="结束日期"
            value-format="YYYY-MM-DD"
            style="width:140px;"
          />
        </el-form-item>
        <el-form-item label="地块">
          <el-select v-model="filters.field_id" placeholder="全部地块" clearable style="width:140px;">
            <el-option v-for="f in fields" :key="f.field_id" :label="f.field_name" :value="f.field_id" />
          </el-select>
        </el-form-item>
        <el-form-item label="工人">
          <el-select v-model="filters.worker_id" placeholder="全部工人" clearable style="width:130px;">
            <el-option v-for="w in workers" :key="w.worker_id" :label="w.name" :value="w.worker_id" />
          </el-select>
        </el-form-item>
        <el-form-item label="虫害类型">
          <el-input v-model="filters.pest_type" placeholder="关键词" clearable style="width:120px;" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="handleSearch">
            <el-icon><Search /></el-icon> 查询
          </el-button>
          <el-button @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- Table -->
    <el-card>
      <el-table :data="logs" v-loading="loading" style="width:100%;" border stripe>
        <el-table-column prop="log_id" label="日志ID" width="80" />
        <el-table-column prop="field_name" label="地块" min-width="120" />
        <el-table-column label="虫害类型" width="100">
          <template #default="{ row }">{{ pestZhName(row.pest_type) }}</template>
        </el-table-column>
        <el-table-column prop="worker_name" label="作业工人" width="90" />
        <el-table-column prop="drug_used" label="使用药剂" min-width="120" />
        <el-table-column prop="dosage_actual" label="实际用量" min-width="140" />
        <el-table-column label="作业时间" width="160">
          <template #default="{ row }">
            {{ new Date(row.operation_time).toLocaleString('zh-CN') }}
          </template>
        </el-table-column>
        <el-table-column prop="note" label="备注" min-width="120" show-overflow-tooltip />
      </el-table>

      <div style="display:flex;justify-content:flex-end;margin-top:16px;">
        <el-pagination
          v-model:current-page="page"
          :page-size="20"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="handlePageChange"
        />
      </div>
    </el-card>
  </div>
</template>
