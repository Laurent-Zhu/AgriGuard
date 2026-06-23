<script setup>
import { computed, ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getRecognitionHistory, getFields, deleteRecognition, getTreatment } from '../../api/index.js'
import { ElMessage, ElMessageBox } from 'element-plus'
import { pestZhName } from '../../utils/pestNames.js'

const route = useRoute()
const router = useRouter()

const imageId = Number(route.params.image_id)

const record = ref(null)
const loading = ref(false)
const notFound = ref(false)
const fieldsMap = ref({})
const treatment = ref(null)
const loadingTreatment = ref(false)
const treatmentNotFound = ref(false)
const treatmentError = ref('')

const canLoadTreatment = computed(() => {
  return Boolean(record.value?.pest_type && record.value?.recommendation_needed)
})

const treatmentSources = computed(() => {
  const structuredSources = Array.isArray(treatment.value?.sources)
    ? treatment.value.sources.filter(item => item?.source)
    : []
  if (structuredSources.length) return structuredSources
  if (!treatment.value?.source) return []
  return [{
    source: treatment.value.source,
    pest_type: treatment.value.pest_type,
    score: null,
    excerpt: '推荐内容参考自上述资料',
  }]
})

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

const statusTagType = (status) => {
  const map = {
    completed:  'success',
    processing: 'warning',
    failed:     'danger',
  }
  return map[status] || 'info'
}

const statusLabel = (status) => {
  const map = {
    completed:  '已完成',
    processing: '识别中',
    failed:     '识别失败',
  }
  return map[status] || status
}

const confidenceColor = (v) => v >= 80 ? '#52c41a' : v >= 50 ? '#faad14' : '#f5222d'

function formatTime(iso) {
  if (!iso) return '-'
  const d = new Date(iso)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

function goBack() {
  router.push('/farmer/history')
}

async function fetchTreatment() {
  if (!canLoadTreatment.value) return
  loadingTreatment.value = true
  treatment.value = null
  treatmentNotFound.value = false
  treatmentError.value = ''
  try {
    const res = await getTreatment(
      record.value.pest_type,
      record.value.result_id ?? undefined,
    )
    treatment.value = res.data
  } catch (e) {
    if (e.code === 'TREATMENT_NOT_FOUND') {
      treatmentNotFound.value = true
    } else if (e.code === 'LOW_CONFIDENCE_RESULT') {
      treatmentError.value = e.message || '识别置信度不足，无法查询防治方案'
    } else if (e.code === 'RAG_SERVICE_UNAVAILABLE') {
      treatmentError.value = e.message || '方案生成服务暂不可用，请稍后重试'
    } else {
      treatmentError.value = e.message || '防治方案加载失败，请稍后重试'
    }
  } finally {
    loadingTreatment.value = false
  }
}

async function handleDelete() {
  if (!record.value) return
  try {
    await ElMessageBox.confirm(
      `确认删除识别记录 #${record.value.image_id} 吗？删除后不可恢复。`,
      '删除识别记录',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
    await deleteRecognition(record.value.image_id)
    ElMessage.success('已删除识别记录')
    router.push('/farmer/history')
  } catch (e) {
    if (e === 'cancel' || e === 'close') return
    ElMessage.error(e?.message || '删除失败，请稍后重试')
  }
}

onMounted(async () => {
  loading.value = true
  try {
    const [histRes, fieldsRes] = await Promise.all([
      getRecognitionHistory({ page: 1, page_size: 100 }),
      getFields({ status: 'all' }),
    ])
    const fieldsArr = fieldsRes.data.items || fieldsRes.data || []
    fieldsArr.forEach(f => { fieldsMap.value[f.field_id] = f.field_name })

    const items = histRes.data.items || []
    const found = items.find((r) => r.image_id === imageId)
    if (found) {
      record.value = found
      await fetchTreatment()
    } else {
      notFound.value = true
    }
  } catch {
    ElMessage.error('加载识别详情失败，请稍后重试')
    notFound.value = true
  } finally {
    loading.value = false
  }
})

const formatSourceScore = score => {
  if (score === null || score === undefined || score === '') return ''
  const value = Number(score)
  if (!Number.isFinite(value)) return ''
  return value <= 1 ? `${(value * 100).toFixed(1)}%` : value.toFixed(2)
}
</script>

<template>
  <div v-loading="loading">
    <!-- 返回按钮 -->
    <div style="margin-bottom:16px;">
      <el-button @click="goBack">
        <el-icon style="margin-right:4px;"><ArrowLeft /></el-icon>
        返回列表
      </el-button>
    </div>

    <!-- 未找到 -->
    <el-empty v-if="notFound && !loading" description="未找到该识别记录" />

    <!-- 详情内容 -->
    <template v-if="record && !loading">
      <div class="page-header">
        <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;">
          <div>
            <h2>识别详情</h2>
            <p>识别记录 #{{ record.image_id }}</p>
          </div>
          <el-button type="danger" @click="handleDelete">
            <el-icon><Delete /></el-icon>
            删除记录
          </el-button>
        </div>
      </div>

      <el-row :gutter="24">
        <!-- 左侧：缩略图 -->
        <el-col :xs="24" :md="10">
          <el-card :body-style="{ padding: 0 }">
            <img
              v-if="record.image_url"
              :src="record.image_url"
              style="width:100%;height:280px;object-fit:cover;display:block;border-radius:4px;"
              :alt="record.pest_type || '识别图片'"
            />
            <div
              v-else
              style="background:#f5f5f5;border-radius:4px;height:280px;display:flex;align-items:center;justify-content:center;"
            >
              <div style="text-align:center;color:#c0c4cc;">
                <el-icon style="font-size:64px;"><Picture /></el-icon>
                <div style="font-size:14px;margin-top:8px;">暂无原图</div>
              </div>
            </div>
          </el-card>
        </el-col>

        <!-- 右侧：信息 -->
        <el-col :xs="24" :md="14">
          <el-card>
            <template #header>
              <span style="font-weight:600;">识别信息</span>
            </template>

            <el-descriptions :column="1" border>
              <el-descriptions-item label="虫害类型">
                <el-tag :type="pestTypeTagType(record.pest_type)" size="default">
                  {{ pestZhName(record.pest_type) || '未识别' }}
                </el-tag>
              </el-descriptions-item>

              <el-descriptions-item label="置信度">
                <div style="display:flex;align-items:center;gap:8px;">
                  <el-progress
                    :percentage="Math.round((record.confidence || 0) * 100)"
                    :color="confidenceColor(Math.round((record.confidence || 0) * 100))"
                    :stroke-width="8"
                    style="flex:1;"
                  />
                  <span style="font-weight:600;white-space:nowrap;">
                    {{ ((record.confidence || 0) * 100).toFixed(1) }}%
                  </span>
                </div>
              </el-descriptions-item>

              <el-descriptions-item label="识别状态">
                <el-tag :type="statusTagType(record.status)" size="default">
                  {{ statusLabel(record.status) }}
                </el-tag>
              </el-descriptions-item>

              <el-descriptions-item label="识别时间">
                {{ formatTime(record.upload_time) }}
              </el-descriptions-item>

              <el-descriptions-item label="地块名称">
                <el-icon style="vertical-align:-2px;margin-right:4px;"><Location /></el-icon>
                {{ fieldsMap[record.field_id] || '-' }}
              </el-descriptions-item>

              <el-descriptions-item label="记录 ID">
                {{ record.image_id }}
              </el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>
      </el-row>

      <el-card style="margin-top:16px;">
        <template #header>
          <span style="font-weight:600;">防治建议</span>
        </template>

        <div v-if="loadingTreatment" style="text-align:center;padding:30px 0;">
          <el-skeleton :rows="5" animated />
        </div>

        <template v-else-if="treatment">
          <el-alert
            title="以下建议仅供参考，实际用药需结合当地规定和农技人员意见"
            type="info"
            :closable="false"
            style="margin-bottom:16px;"
          />

          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="目标虫害">
              <el-tag type="danger">{{ pestZhName(treatment.zh_name || treatment.pest_type) }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="推荐药剂">
              <strong>{{ treatment.recommended_drug || '-' }}</strong>
            </el-descriptions-item>
            <el-descriptions-item label="使用剂量">{{ treatment.dosage || '-' }}</el-descriptions-item>
            <el-descriptions-item label="施药频率">{{ treatment.frequency || '-' }}</el-descriptions-item>
            <el-descriptions-item label="安全提示">
              <span style="color:#fa8c16;">{{ treatment.safety_tips || '-' }}</span>
            </el-descriptions-item>
          </el-descriptions>

          <div v-if="treatmentSources.length" style="margin-top:16px;">
            <div style="font-size:14px;font-weight:600;color:#1d2129;margin-bottom:10px;">
              <el-icon style="vertical-align:-2px;margin-right:4px;"><Reading /></el-icon>
              知识来源
            </div>
            <div
              v-for="(source, index) in treatmentSources"
              :key="`${source.source}-${index}`"
              style="border:1px solid #e5e6eb;border-radius:8px;padding:12px;margin-bottom:10px;background:#fafafa;"
            >
              <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:8px;">
                <div style="font-size:13px;font-weight:600;color:#1d2129;line-height:1.4;">{{ source.source }}</div>
                <el-tag v-if="formatSourceScore(source.score)" size="small" type="success" effect="plain">
                  相似度 {{ formatSourceScore(source.score) }}
                </el-tag>
              </div>
              <div style="display:flex;gap:8px;align-items:flex-start;">
                <el-tag v-if="source.pest_type" size="small" type="warning" effect="plain">{{ pestZhName(source.pest_type) }}</el-tag>
                <span style="font-size:12px;line-height:1.6;color:#4e5969;">{{ source.excerpt || '暂无来源摘要' }}</span>
              </div>
            </div>
          </div>
        </template>

        <div v-else-if="treatmentError" style="padding:8px 0;">
          <el-alert
            :title="treatmentError"
            type="error"
            show-icon
            :closable="false"
          />
          <div style="text-align:center;margin-top:16px;">
            <el-button type="primary" @click="fetchTreatment" :loading="loadingTreatment">
              <el-icon><RefreshRight /></el-icon>
              重试
            </el-button>
          </div>
        </div>

        <el-alert
          v-else-if="record.manual_review_required"
          title="该识别结果置信度中等，建议重新上传清晰图片或人工确认后再参考防治方案"
          type="warning"
          show-icon
          :closable="false"
        />

        <el-empty
          v-else-if="treatmentNotFound || record.pest_type"
          description="暂无该虫害的可靠防治方案，建议咨询当地农技站"
        />

        <el-empty v-else description="未识别到已知虫害，暂无防治建议" />
      </el-card>
    </template>
  </div>
</template>
