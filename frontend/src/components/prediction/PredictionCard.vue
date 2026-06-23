<script setup>
import { ref, watch, computed } from 'vue'
import { Warning, Refresh } from '@element-plus/icons-vue'
import { getPrediction } from '../../api/index.js'
import { riskLevelMeta, riskLevelMap } from '../../utils/riskLevels.js'
import TrendBadge from './TrendBadge.vue'

const props = defineProps({
  fieldId: { type: [Number, String], default: null },
  prediction: { type: Object, default: null },
  selectedDate: { type: String, default: null },
})

const emit = defineEmits(['load-error', 'retry', 'select-date'])

const loading = ref(false)
const errorState = ref(null)
const localPrediction = ref(null)
const activeDates = ref([])

const displayData = computed(() => (props.prediction != null ? props.prediction : localPrediction.value))

const hasRiskLevels = computed(() => {
  const levels = displayData.value?.risk_levels
  return Array.isArray(levels) && levels.length > 0
})

const warnings = computed(() => {
  const w = displayData.value?.data_warnings
  return Array.isArray(w) ? w.filter(Boolean) : []
})

const keyFactors = computed(() => displayData.value?.key_factors || [])

function mapHttpError(err) {
  const status = err?.response?.status ?? err?.status
  const code = err?.code
  if (status === 403 || code === 'FORBIDDEN') {
    return { type: '403', message: '您无权查看该地块的预测数据，请联系管理员' }
  }
  if (status === 404 || code === 'FIELD_NOT_FOUND') {
    return { type: '404', message: '地块未找到，请确认地块是否存在' }
  }
  if (status === 503 || code === 'PREDICTION_SERVICE_UNAVAILABLE') {
    return { type: '503', message: '预测服务暂不可用，请稍后重试' }
  }
  return {
    type: 'other',
    message: err?.message || '加载预测数据失败，请稍后重试',
  }
}

function mapBusinessError(code, message) {
  if (code === 'FORBIDDEN') return { type: '403', message: '您无权查看该地块的预测数据，请联系管理员' }
  if (code === 'FIELD_NOT_FOUND') return { type: '404', message: '地块未找到，请确认地块是否存在' }
  if (code === 'PREDICTION_SERVICE_UNAVAILABLE') return { type: '503', message: '预测服务暂不可用，请稍后重试' }
  return { type: 'other', message: message || '加载预测数据失败' }
}

function syncActiveDate(date) {
  if (!date) return
  activeDates.value = [date]
}

function handleCollapseChange(names) {
  const next = Array.isArray(names) ? names[names.length - 1] : names
  if (next) emit('select-date', next)
}

async function fetchPrediction() {
  if (props.prediction != null) return
  if (props.fieldId == null || props.fieldId === '') return

  loading.value = true
  errorState.value = null
  try {
    const res = await getPrediction(props.fieldId, { days: 7 })
    const ok = res.code === 'OK' || res.code === 0
    if (!ok) {
      errorState.value = mapBusinessError(res.code, res.message)
      emit('load-error', { code: res.code, message: res.message })
      localPrediction.value = null
    } else {
      localPrediction.value = res.data
      syncActiveDate(res.data?.risk_levels?.[0]?.date)
    }
  } catch (err) {
    errorState.value = mapHttpError(err)
    emit('load-error', { code: err?.code ?? errorState.value.type, message: errorState.value.message })
    localPrediction.value = null
  } finally {
    loading.value = false
  }
}

function handleRetry() {
  emit('retry')
  if (props.prediction == null) fetchPrediction()
}

watch(() => props.fieldId, fetchPrediction, { immediate: true })

watch(
  () => props.prediction,
  (val) => {
    if (val != null) {
      errorState.value = null
      syncActiveDate(props.selectedDate || val.risk_levels?.[0]?.date)
    }
  },
)

watch(
  () => props.selectedDate,
  (date) => syncActiveDate(date),
  { immediate: true },
)
</script>

<template>
  <div v-loading="loading && prediction == null" class="prediction-card">
    <el-card v-if="errorState" class="prediction-card__error">
      <el-result icon="warning" :title="errorState.message">
        <template #extra>
          <el-button
            v-if="errorState.type === '503' || errorState.type === 'other'"
            type="primary"
            @click="handleRetry"
          >
            <el-icon><Refresh /></el-icon> 重试
          </el-button>
        </template>
      </el-result>
    </el-card>

    <template v-else-if="displayData">
      <el-row :gutter="16" class="detail-row">
        <el-col :xs="24" :md="14">
          <el-card>
            <template #header>
              <div class="prediction-card__header">
                <span style="font-weight:600;">每日风险详情</span>
                <TrendBadge v-if="displayData.trend" :trend="displayData.trend" />
              </div>
            </template>

            <el-collapse
              v-if="hasRiskLevels"
              v-model="activeDates"
              accordion
              class="day-collapse"
              @change="handleCollapseChange"
            >
              <el-collapse-item
                v-for="row in displayData.risk_levels"
                :key="row.date"
                :name="row.date"
              >
                <template #title>
                  <div class="day-collapse__title">
                    <span>{{ row.date }}</span>
                    <el-tag
                      size="small"
                      :color="riskLevelMeta(row.risk_level).bg"
                      :style="{
                        color: riskLevelMeta(row.risk_level).color,
                        border: `1px solid ${riskLevelMeta(row.risk_level).border || riskLevelMeta(row.risk_level).color}`,
                      }"
                    >
                      {{ riskLevelMeta(row.risk_level).label }}
                    </el-tag>
                    <span class="day-collapse__score">指数 {{ row.score }}</span>
                  </div>
                </template>

                <div class="day-collapse__body">
                  <el-progress
                    :percentage="row.score"
                    :color="riskLevelMeta(row.risk_level).color"
                    :stroke-width="10"
                  />
                  <div v-if="keyFactors.length" class="day-factors">
                    <div class="day-factors__title">关键影响因素</div>
                    <ul class="factor-list">
                      <li v-for="(factor, i) in keyFactors" :key="i" class="factor-list__item">
                        <el-icon class="factor-list__icon"><Warning /></el-icon>
                        {{ factor }}
                      </li>
                    </ul>
                  </div>
                  <el-empty v-else description="暂无影响因素" :image-size="48" />
                </div>
              </el-collapse-item>
            </el-collapse>

            <el-empty
              v-else
              description="暂无预测数据，可能原因：气象数据缺失/模型计算中"
              :image-size="80"
            />
          </el-card>
        </el-col>

        <el-col :xs="24" :md="10">
          <el-card class="factor-card">
            <template #header><span style="font-weight:600;">关键影响因素</span></template>

            <ul v-if="keyFactors.length" class="factor-list">
              <li v-for="(factor, i) in keyFactors" :key="i" class="factor-list__item">
                <el-icon class="factor-list__icon"><Warning /></el-icon>
                {{ factor }}
              </li>
            </ul>
            <el-empty v-else description="暂无影响因素" :image-size="60" />

            <template v-if="displayData.suggestion">
              <el-divider />
              <div class="suggestion-block">
                <div class="suggestion-block__title">防治建议</div>
                <p class="suggestion-block__text">{{ displayData.suggestion }}</p>
              </div>
            </template>

            <el-divider />
            <div class="legend-block">
              <div class="legend-block__title">风险等级说明</div>
              <div v-for="(v, k) in riskLevelMap" :key="k" class="legend-block__row">
                <span class="legend-block__dot" :style="{ background: v.color }" />
                <span>{{ v.label }}</span>
                <span class="legend-block__range">({{ v.scoreRange }})</span>
              </div>
            </div>
          </el-card>
        </el-col>
      </el-row>
    </template>
  </div>
</template>

<style scoped>
.detail-row {
  margin-top: 0;
}

.prediction-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.day-collapse {
  border: none;
}

.day-collapse__title {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  width: 100%;
  padding-right: 8px;
}

.day-collapse__score {
  font-size: 13px;
  color: #4e5969;
}

.day-collapse__body {
  padding-top: 4px;
}

.day-factors {
  margin-top: 12px;
}

.day-factors__title {
  margin-bottom: 8px;
  font-size: 13px;
  font-weight: 600;
  color: #1d2129;
}

.factor-card {
  height: 100%;
}

.factor-list {
  padding-left: 0;
  margin: 0;
  list-style: none;
}

.factor-list__item {
  padding: 8px 0;
  border-bottom: 1px solid #f5f5f5;
  font-size: 14px;
  color: #1d2129;
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.factor-list__icon {
  color: #faad14;
  margin-top: 2px;
  flex-shrink: 0;
}

.suggestion-block__title {
  margin-bottom: 8px;
  font-weight: 600;
  color: #1d2129;
  font-size: 14px;
}

.suggestion-block__text {
  margin: 0;
  font-size: 14px;
  color: #4e5969;
  line-height: 1.6;
}

.legend-block {
  font-size: 13px;
  color: #86909c;
}

.legend-block__title {
  margin-bottom: 8px;
  font-weight: 600;
  color: #1d2129;
}

.legend-block__row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.legend-block__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.legend-block__range {
  color: #c0c4cc;
}

@media (max-width: 768px) {
  .factor-card {
    margin-top: 16px;
  }
}
</style>
