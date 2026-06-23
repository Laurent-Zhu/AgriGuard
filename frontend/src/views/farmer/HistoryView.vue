<script setup>
import { ref, watch, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { getRecognitionHistory, getFields, deleteRecognition } from '../../api/index.js'
import { ElMessage, ElMessageBox } from 'element-plus'
import { pestZhName } from '../../utils/pestNames.js'

const router = useRouter()

const history = ref([])
const fields = ref([])
const fieldsMap = computed(() => {
  const m = {}
  fields.value.forEach(f => { m[f.field_id] = f.field_name })
  return m
})
const loading = ref(false)

const filterFieldId = ref(null)
const filterPestType = ref('')
const filterStatus = ref(null)
const filterDateRange = ref(null)

const page = ref(1)
const pageSize = ref(12)
const total = ref(0)

const statusOptions = [
  { value: 'processing', label: '识别中' },
  { value: 'completed', label: '已完成' },
  { value: 'failed',    label: '识别失败' },
]

const confidenceColor = (v) => v >= 80 ? '#52c41a' : v >= 50 ? '#faad14' : '#f5222d'

const pestTypeTagType = (pestType) => {
  const map = {
    '稻飞虱': 'danger',
    '棉铃虫': 'warning',
    '玉米螟': '',
    '草地贪夜蛾': 'danger',
    '蚜虫': 'success',
    '红蜘蛛': '',
    '未识别': 'info',
  }
  return map[pestType] || 'primary'
}

onMounted(async () => {
  try {
    const f = await getFields({ status: 'all' })
    fields.value = f.data.items || f.data || []
  } catch {
    fields.value = []
  }
  loadHistory()
})

watch([filterFieldId, filterStatus, filterDateRange], () => {
  page.value = 1
  loadHistory()
})

let pestTypeTimer = null
watch(filterPestType, () => {
  clearTimeout(pestTypeTimer)
  pestTypeTimer = setTimeout(() => {
    page.value = 1
    loadHistory()
  }, 400)
})

async function loadHistory() {
  loading.value = true
  try {
    const params = { page: page.value, page_size: pageSize.value }
    if (filterFieldId.value) params.field_id = filterFieldId.value
    if (filterPestType.value) params.pest_type = filterPestType.value
    if (filterStatus.value) params.status = filterStatus.value
    if (filterDateRange.value?.[0]) {
      params.start_date = filterDateRange.value[0] + 'T00:00:00Z'
      params.end_date   = filterDateRange.value[1] + 'T23:59:59Z'
    }
    const res = await getRecognitionHistory(params)
    history.value = res.data.items || []
    total.value = res.data.total || 0
  } catch {
    ElMessage.error('加载识别历史失败，请稍后重试')
    history.value = []
    total.value = 0
  } finally {
    loading.value = false
  }
}

function onPageChange(p) {
  page.value = p
  loadHistory()
}

function goDetail(item) {
  router.push('/farmer/history/' + item.image_id)
}

async function handleDelete(item) {
  try {
    await ElMessageBox.confirm(
      `确认删除识别记录 #${item.image_id} 吗？删除后不可恢复。`,
      '删除识别记录',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
    await deleteRecognition(item.image_id)
    ElMessage.success('已删除识别记录')
    if (history.value.length === 1 && page.value > 1) page.value -= 1
    await loadHistory()
  } catch (e) {
    if (e === 'cancel' || e === 'close') return
    ElMessage.error(e?.message || '删除失败，请稍后重试')
  }
}

function formatTime(iso) {
  if (!iso) return '-'
  const d = new Date(iso)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}
</script>

<template>
  <div>
    <div class="page-header">
      <h2>识别历史</h2>
      <p>我的虫害图像识别记录</p>
    </div>

    <el-card style="margin-bottom:16px;">
      <el-form inline @submit.prevent>
        <el-form-item label="地块">
          <el-select v-model="filterFieldId" placeholder="全部地块" clearable style="width:140px;">
            <el-option v-for="f in fields" :key="f.field_id" :label="f.field_name" :value="f.field_id" />
          </el-select>
        </el-form-item>
        <el-form-item label="病虫类型">
          <el-input v-model="filterPestType" placeholder="输入关键字" clearable style="width:140px;" />
        </el-form-item>
        <el-form-item label="识别状态">
          <el-select v-model="filterStatus" placeholder="全部状态" clearable style="width:120px;">
            <el-option v-for="s in statusOptions" :key="s.value" :label="s.label" :value="s.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="上传日期">
          <el-date-picker
            v-model="filterDateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            clearable
            style="width:220px;"
          />
        </el-form-item>
      </el-form>
    </el-card>

    <div v-loading="loading">
      <el-empty v-if="!history.length && !loading" description="暂无识别记录" />

      <el-row v-if="history.length" :gutter="16">
        <el-col
          v-for="item in history"
          :key="item.image_id"
          :xs="24"
          :sm="12"
          :md="8"
          style="margin-bottom:16px;"
        >
          <el-card
            :body-style="{ padding: '16px' }"
            shadow="hover"
          >
            <!-- 缩略图 -->
            <div style="border-radius:6px;height:140px;overflow:hidden;margin-bottom:12px;background:#f5f5f5;">
              <img
                v-if="item.image_url"
                :src="item.image_url"
                style="width:100%;height:100%;object-fit:cover;"
                :alt="item.pest_type || '识别图片'"
              />
              <div v-else style="height:100%;display:flex;align-items:center;justify-content:center;">
                <div style="text-align:center;color:#c0c4cc;">
                  <el-icon style="font-size:40px;"><Picture /></el-icon>
                  <div style="font-size:12px;margin-top:4px;">点击查看详情</div>
                </div>
              </div>
            </div>

            <!-- 虫害类型 + 时间 -->
            <div style="margin-bottom:8px;display:flex;justify-content:space-between;align-items:center;">
              <el-tag :type="pestTypeTagType(item.pest_type)" size="small">{{ pestZhName(item.pest_type) || '未识别' }}</el-tag>
              <span style="font-size:12px;color:#86909c;">{{ formatTime(item.upload_time) }}</span>
            </div>

            <!-- 置信度 -->
            <div style="margin-bottom:8px;">
              <span style="font-size:12px;color:#86909c;">置信度：</span>
              <el-progress
                :percentage="Math.round((item.confidence || 0) * 100)"
                :color="confidenceColor(Math.round((item.confidence || 0) * 100))"
                :stroke-width="6"
                style="display:inline-block;width:120px;vertical-align:middle;margin-left:4px;"
              />
            </div>

            <!-- 地块名称（从 fields 映射，不依赖接口返回的 field_name） -->
            <div style="font-size:12px;color:#86909c;display:flex;align-items:center;justify-content:space-between;gap:8px;">
              <span>
                <el-icon style="vertical-align:-2px;"><Location /></el-icon>
                {{ fieldsMap[item.field_id] || '-' }}
              </span>
              <span>
                <el-button link type="primary" size="small" @click="goDetail(item)">详情</el-button>
                <el-button link type="danger" size="small" @click="handleDelete(item)">删除</el-button>
              </span>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <!-- 分页 -->
      <div v-if="total > pageSize" style="display:flex;justify-content:center;margin-top:16px;">
        <el-pagination
          v-model:current-page="page"
          :page-size="pageSize"
          :total="total"
          layout="total, prev, pager, next"
          @current-change="onPageChange"
        />
      </div>
    </div>
  </div>
</template>
