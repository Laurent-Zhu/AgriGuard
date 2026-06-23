<script setup>
import { ref, computed, onMounted } from 'vue'
import { uploadRecognition, getTreatment, getFields } from '../../api/index.js'
import { ElMessage } from 'element-plus'
import { pestZhName } from '../../utils/pestNames.js'

const uploadRef = ref(null)
const step = ref(0) // 0=upload 1=result 2=treatment
const activeStep = ref(0) // drives el-steps indicator independently

const previewUrl = ref('')
const uploading = ref(false)
const result = ref(null)
const treatment = ref(null)
const loadingTreatment = ref(false)
const uploadError = ref('')
const treatmentNotFound = ref(false) // 知识库无匹配（TREATMENT_NOT_FOUND）
const treatmentError = ref('')       // 其他接口异常（网络/服务端等），与"无方案"区分

const fields = ref([])
const selectedFieldId = ref(null)

onMounted(async () => {
  try {
    const res = await getFields()
    fields.value = res.data.items || res.data || []
  } catch {
    fields.value = []
  }
})

// step 2（防治建议）的状态由此 computed 控制，覆盖 el-steps :active 的默认计算
const treatmentStepStatus = computed(() => {
  if (step.value < 2) return 'wait'
  if (loadingTreatment.value) return 'process'
  return 'finish'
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

function parseRecognitionError(e) {
  const codeMessages = {
    UNAUTHORIZED: '登录已过期，请重新登录',
    FILE_TOO_LARGE: '文件过大，图片大小不能超过 10MB',
    UNSUPPORTED_MEDIA_TYPE: '格式不支持，请上传 JPG 或 PNG 格式的图片',
    MODEL_SERVICE_UNAVAILABLE: '识别服务暂时不可用，请稍后重试',
  }
  if (e?.code && codeMessages[e.code]) return codeMessages[e.code]
  if (e?.message) return e.message
  return '识别失败，请检查网络后重试'
}

function handleFileChange(file) {
  const isImage = file.raw.type === 'image/jpeg' || file.raw.type === 'image/png'
  const isLt10M = file.raw.size / 1024 / 1024 < 10
  if (!isImage) {
    uploadError.value = '格式不支持，请上传 JPG 或 PNG 格式的图片'
    ElMessage.error(uploadError.value)
    return false
  }
  if (!isLt10M) {
    uploadError.value = '文件过大，图片大小不能超过 10MB'
    ElMessage.error(uploadError.value)
    return false
  }
  uploadError.value = ''
  previewUrl.value = URL.createObjectURL(file.raw)
  doUpload(file.raw)
  return false
}

async function doUpload(file) {
  uploading.value = true
  step.value = 1
  activeStep.value = 1
  try {
    const fd = new FormData()
    fd.append('image', file)
    if (selectedFieldId.value) fd.append('field_id', selectedFieldId.value)
    const res = await uploadRecognition(fd)
    result.value = res.data
    activeStep.value = 2
  } catch (e) {
    uploadError.value = parseRecognitionError(e)
    ElMessage.error(uploadError.value)
    step.value = 0
    activeStep.value = 0
  } finally {
    uploading.value = false
  }
}

async function fetchTreatment() {
  if (!result.value?.pest_type) return
  loadingTreatment.value = true
  step.value = 2
  treatment.value = null
  treatmentNotFound.value = false
  treatmentError.value = ''
  try {
    const res = await getTreatment(
      result.value.pest_type,
      result.value.result_id ?? undefined,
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

function reset() {
  step.value = 0
  activeStep.value = 0
  result.value = null
  treatment.value = null
  treatmentNotFound.value = false
  treatmentError.value = ''
  previewUrl.value = ''
  uploadError.value = ''
  selectedFieldId.value = null
}

const confidenceLabel = c => c >= 0.8 ? '高置信度' : c >= 0.5 ? '中置信度' : '低置信度'
const confidenceType = c => c >= 0.8 ? 'success' : c >= 0.5 ? 'warning' : 'danger'
const riskLevelColor = c => c >= 0.8 ? '#52c41a' : c >= 0.5 ? '#faad14' : '#f5222d'
const formatSourceScore = score => {
  if (score === null || score === undefined || score === '') return ''
  const value = Number(score)
  if (!Number.isFinite(value)) return ''
  return value <= 1 ? `${(value * 100).toFixed(1)}%` : value.toFixed(2)
}
</script>

<template>
  <div>
    <div class="page-header">
      <h2>虫害识别</h2>
      <p>上传田间作物照片，系统自动识别虫害类型并给出防治建议</p>
    </div>

    <el-row :gutter="24">
      <!-- Left: Upload / Preview -->
      <el-col :span="10">
        <el-card>
          <template #header>
            <div class="card-header-row">
              <span class="card-title">
                <el-icon><Camera /></el-icon>图片上传
              </span>
              <el-button v-if="step > 0" link @click="reset">重新上传</el-button>
            </div>
          </template>

          <!-- Field selector -->
          <div v-if="step === 0" class="field-selector">
            <el-select
              v-model="selectedFieldId"
              placeholder="选择所在地块（可选）"
              clearable
              style="width:100%;"
            >
              <el-option
                v-for="f in fields"
                :key="f.field_id"
                :label="f.field_name"
                :value="f.field_id"
              />
            </el-select>
          </div>

          <!-- Upload area -->
          <el-upload
            v-if="step === 0"
            ref="uploadRef"
            drag
            action="#"
            :auto-upload="false"
            :show-file-list="false"
            accept="image/jpeg,image/png"
            :on-change="handleFileChange"
          >
            <div class="upload-dragger">
              <el-icon class="upload-icon"><Upload /></el-icon>
              <p>拖拽图片至此处或 <em style="color:#409eff;">点击选择</em></p>
              <small>支持 JPG / PNG，单张不超过 10MB</small>
            </div>
          </el-upload>

          <!-- Inline error -->
          <el-alert
            v-if="uploadError && step === 0"
            :title="uploadError"
            type="error"
            show-icon
            :closable="false"
            class="upload-error-alert"
          />

          <!-- Preview -->
          <div v-if="step > 0" class="preview-container">
            <img
              :src="previewUrl"
              class="preview-img"
              :alt="result?.pest_type ? pestZhName(result.pest_type) + ' 识别图片' : '上传的图片'"
            />
            <div v-if="uploading" class="uploading-tip">
              <el-icon class="is-loading"><Loading /></el-icon>
              <span>识别中，请稍候...</span>
            </div>
          </div>
        </el-card>

        <!-- Steps indicator -->
        <el-steps :active="activeStep" class="rec-steps" align-center>
          <el-step title="上传图片" icon="Upload" />
          <el-step title="识别结果" icon="Search" />
          <el-step
            v-if="!result || result.recommendation_needed"
            title="防治建议"
            icon="MagicStick"
            :status="treatmentStepStatus"
          />
        </el-steps>
      </el-col>

      <!-- Right: Result + Treatment -->
      <el-col :span="14">
        <!-- Empty state -->
        <el-card v-if="step === 0" :body-style="{ textAlign: 'center', padding: '60px 20px' }">
          <el-empty description="上传图片后，识别结果和防治建议将在这里显示" />
        </el-card>

        <!-- Recognition result -->
        <el-card v-if="step >= 1" class="result-card">
          <template #header>
            <span class="card-title">
              <el-icon><Search /></el-icon>识别结果
            </span>
          </template>

          <div v-if="uploading" class="panel-skeleton">
            <el-skeleton :rows="4" animated />
          </div>

          <template v-else-if="result">
            <div v-if="result.confidence >= 0.5" class="result-content">
              <div class="result-body">
                <div v-if="result.pest_type" class="result-section">
                  <span class="meta-label">识别虫害</span>
                  <div class="pest-name">{{ pestZhName(result.pest_type) }}</div>
                </div>
                <div class="result-section">
                  <span class="meta-label">置信度</span>
                  <el-progress
                    :percentage="Math.round(result.confidence * 100)"
                    :color="riskLevelColor(result.confidence)"
                    :stroke-width="12"
                  />
                  <el-tag :type="confidenceType(result.confidence)" size="small" class="confidence-tag">
                    {{ confidenceLabel(result.confidence) }} · {{ (result.confidence * 100).toFixed(1) }}%
                  </el-tag>
                </div>
                <div class="result-meta-grid">
                  <div>
                    <span class="meta-label">模型版本</span>
                    <div class="meta-value">{{ result.model_version }}</div>
                  </div>
                  <div>
                    <span class="meta-label">识别时间</span>
                    <div class="meta-value">{{ new Date(result.recognition_time).toLocaleTimeString('zh-CN') }}</div>
                  </div>
                </div>
              </div>
            </div>

            <el-alert
              v-if="result.confidence < 0.5"
              title="未识别到已知虫害（置信度 <50%），请尝试重新拍摄更清晰的图片"
              type="error"
              show-icon
              :closable="false"
              class="result-alert"
            />
            <el-alert
              v-else-if="result.manual_review_required"
              title="识别结果不确定（置信度 50%~80%），建议重新上传清晰图片或人工确认"
              type="warning"
              show-icon
              :closable="false"
              class="result-alert"
            />

            <div v-if="result.recommendation_needed" class="result-action">
              <el-button type="primary" @click="fetchTreatment" :loading="loadingTreatment">
                <el-icon><MagicStick /></el-icon>查看防治建议
              </el-button>
            </div>
          </template>
        </el-card>

        <!-- Treatment advice -->
        <el-card v-if="step === 2">
          <template #header>
            <span class="card-title">
              <el-icon><MagicStick /></el-icon>防治建议
            </span>
          </template>

          <div v-if="loadingTreatment" class="panel-skeleton">
            <el-skeleton :rows="5" animated />
          </div>

          <template v-else-if="treatment">
            <el-alert
              title="以下建议仅供参考，实际用药需结合当地规定和农技人员意见"
              type="info"
              :closable="false"
              class="treatment-disclaimer"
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
                <span class="safety-tip">
                  <el-icon><Warning /></el-icon>
                  {{ treatment.safety_tips || '-' }}
                </span>
              </el-descriptions-item>
            </el-descriptions>

            <div v-if="treatmentSources.length" class="sources-section">
              <div class="sources-heading">
                <el-icon><Reading /></el-icon>知识来源
              </div>
              <div
                v-for="(source, index) in treatmentSources"
                :key="`${source.source}-${index}`"
                class="source-item"
              >
                <div class="source-header">
                  <div class="source-name">{{ source.source }}</div>
                  <el-tag v-if="formatSourceScore(source.score)" size="small" type="success" effect="plain">
                    相似度 {{ formatSourceScore(source.score) }}
                  </el-tag>
                </div>
                <el-tag v-if="source.pest_type" size="small" type="warning" effect="plain" class="source-pest-tag">
                  {{ pestZhName(source.pest_type) }}
                </el-tag>
                <div class="source-excerpt">
                  <span>{{ source.excerpt || '暂无来源摘要' }}</span>
                </div>
              </div>
            </div>
          </template>

          <div v-else-if="treatmentError" class="treatment-error">
            <el-alert
              :title="treatmentError"
              type="error"
              show-icon
              :closable="false"
            />
            <div class="retry-action">
              <el-button type="primary" @click="fetchTreatment" :loading="loadingTreatment">
                <el-icon><RefreshRight /></el-icon>重试
              </el-button>
            </div>
          </div>

          <el-empty v-else description="暂无该虫害的可靠防治方案，建议咨询当地农技站" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<style scoped>
/* ── Card header ─────────────────────────────────── */
.card-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  font-size: 14px;
  color: #1F2937;
}

/* ── Upload panel ────────────────────────────────── */
.field-selector {
  margin-bottom: 12px;
}

.upload-error-alert {
  margin-top: 12px;
}

.preview-container {
  text-align: center;
}

.preview-img {
  max-width: 100%;
  max-height: 280px;
  border-radius: 8px;
  object-fit: contain;
}

.uploading-tip {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  margin-top: 12px;
  color: #86909c;
  font-size: 14px;
}

.rec-steps {
  margin-top: 20px;
}

/* ── Result panel ────────────────────────────────── */
.result-card {
  margin-bottom: 16px;
}

.panel-skeleton {
  text-align: center;
  padding: 30px 0;
}

.result-content {
  display: flex;
  align-items: flex-start;
  gap: 24px;
}

.result-body {
  flex: 1;
}

.result-section {
  margin-bottom: 20px;
}

.meta-label {
  display: block;
  font-size: 13px;
  color: #86909c;
  margin-bottom: 6px;
}

.pest-name {
  font-size: 28px;
  font-weight: 700;
  color: #1d2129;
  font-variant-numeric: tabular-nums;
}

.confidence-tag {
  margin-top: 8px;
}

.result-meta-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  font-size: 13px;
}

.meta-value {
  color: #1d2129;
  margin-top: 2px;
}

.result-alert {
  margin-top: 16px;
}

.result-action {
  margin-top: 16px;
}

/* ── Treatment panel ─────────────────────────────── */
.treatment-disclaimer {
  margin-bottom: 16px;
}

.safety-tip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: #fa8c16;
}

/* ── Knowledge sources ───────────────────────────── */
.sources-section {
  margin-top: 16px;
}

.sources-heading {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: #1d2129;
  margin-bottom: 10px;
}

.source-item {
  border: 1px solid #e5e6eb;
  border-radius: 8px;
  padding: 12px;
  margin-bottom: 10px;
  background: #fafafa;
}

.source-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
}

.source-name {
  font-size: 13px;
  font-weight: 600;
  color: #1d2129;
  line-height: 1.4;
}

.source-pest-tag {
  margin-bottom: 6px;
}

.source-excerpt {
  border-left: 3px solid #d9d9d9;
  padding-left: 8px;
  margin-top: 4px;
}

.source-excerpt span {
  font-size: 12px;
  line-height: 1.7;
  color: #4e5969;
  white-space: pre-wrap;
}

/* ── Error + retry ───────────────────────────────── */
.treatment-error {
  padding: 8px 0;
}

.retry-action {
  text-align: center;
  margin-top: 16px;
}
</style>
