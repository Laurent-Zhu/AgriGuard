<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { use } from 'echarts/core'
import { LineChart } from 'echarts/charts'
import { GridComponent, LegendComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import VChart from 'vue-echarts'
import { ElMessage } from 'element-plus'

import PredictionCard from '../../components/prediction/PredictionCard.vue'
import TrendBadge from '../../components/prediction/TrendBadge.vue'
import WeatherTodayPanel from '../../components/prediction/WeatherTodayPanel.vue'
import { getFields, getPrediction } from '../../api/index.js'
import { riskLevelColor, riskLevelMeta, trendMeta } from '../../utils/riskLevels.js'

use([CanvasRenderer, LineChart, GridComponent, TooltipComponent, LegendComponent, MarkLineComponent, MarkAreaComponent])

const router = useRouter()
const fields = ref([])
const selectedField = ref(null)
const prediction = ref(null)
const loading = ref(false)
const previewLoading = ref(false)
const fieldPreviews = ref([])
const selectedDate = ref(null)
const loadError = ref(null)

function getPeakRisk(item) {
  if (!item?.risk_levels?.length) return null
  return item.risk_levels.reduce((max, current) => (current.score > max.score ? current : max))
}

const peakRisk = computed(() => getPeakRisk(prediction.value))

const todayRisk = computed(() => {
  const levels = prediction.value?.risk_levels
  if (!Array.isArray(levels) || !levels.length) return null
  if (selectedDate.value) {
    return levels.find(item => item.date === selectedDate.value) || levels[0]
  }
  return levels[0]
})

const displayWeather = computed(() => {
  const data = prediction.value
  if (!data) return null

  const today = data.today_weather
  const daily = data.weather_daily
  const source = today?.source || 'open-meteo'

  if (selectedDate.value && Array.isArray(daily) && daily.length) {
    const matched = daily.find(item => item.date === selectedDate.value)
    if (matched) return { ...matched, source }
  }
  if (today) return today
  if (Array.isArray(daily) && daily.length) return { ...daily[0], source }
  return null
})

const displayWeatherDate = computed(() => displayWeather.value?.date || todayRisk.value?.date || '')

const hasHighRiskAlert = computed(() => {
  const level = peakRisk.value?.risk_level
  return level === 'high' || level === 'critical'
})

const warnings = computed(() => {
  const items = prediction.value?.data_warnings
  return Array.isArray(items) ? items.filter(Boolean) : []
})

const hasChartData = computed(() => {
  const levels = prediction.value?.risk_levels
  return Array.isArray(levels) && levels.length > 0
})

const chartEmptyHint = computed(() => {
  if (!prediction.value) return '请选择地块'
  if (warnings.value.some(w => w.includes('无历史') || w.includes('暂无'))) {
    return '暂无足够历史数据，已展示降级预测结果'
  }
  if (warnings.value.some(w => w.includes('气象'))) {
    return '气象数据缺失，图表基于历史识别特征推断'
  }
  return '暂无预测数据'
})

function formatTooltipFactors(factors) {
  if (!factors?.length) return '暂无影响因素'
  return factors.map(f => `• ${f}`).join('<br/>')
}

const chartOption = computed(() => {
  if (!hasChartData.value) return {}
  const days = prediction.value.risk_levels
  const factors = prediction.value.key_factors || []

  return {
    tooltip: {
      trigger: 'axis',
      formatter: params => {
        const item = days[params[0].dataIndex]
        if (!item) return ''
        const meta = riskLevelMeta(item.risk_level)
        return [
          `<b>${item.date}</b>`,
          `风险指数: <b>${item.score}</b>`,
          `等级: <b style="color:${meta.color}">${meta.label}</b>`,
          '关键因素:',
          formatTooltipFactors(factors),
        ].join('<br/>')
      },
    },
    grid: { left: 50, right: 20, top: 20, bottom: 40 },
    xAxis: {
      type: 'category',
      data: days.map(item => item.date.slice(5)),
      axisLabel: { fontSize: 12 },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 100,
      splitLine: { lineStyle: { type: 'dashed', color: '#f0f0f0' } },
    },
    series: [
      {
        name: '风险指数',
        type: 'line',
        smooth: true,
        data: days.map(item => ({
          value: item.score,
          itemStyle: { color: riskLevelColor(item.risk_level) },
        })),
        lineStyle: { width: 3, color: '#1677ff' },
        symbol: 'circle',
        symbolSize: 10,
        markLine: {
          silent: true,
          data: [
            { yAxis: 30, lineStyle: { color: '#52c41a', type: 'dashed' }, label: { formatter: '低风险线 30' } },
            { yAxis: 60, lineStyle: { color: '#faad14', type: 'dashed' }, label: { formatter: '中风险线 60' } },
            { yAxis: 80, lineStyle: { color: '#cf1322', type: 'dashed' }, label: { formatter: '极高风险线 80' } },
          ],
        },
      },
    ],
  }
})

function onChartClick(params) {
  const levels = prediction.value?.risk_levels
  if (!levels?.length || params?.dataIndex == null) return
  selectedDate.value = levels[params.dataIndex]?.date || null
}

async function loadPrediction(fieldId = selectedField.value) {
  if (!fieldId) return
  loading.value = true
  loadError.value = null
  try {
    const res = await getPrediction(fieldId, { days: 7 })
    const ok = res.code === 'OK' || res.code === 0
    if (!ok) {
      prediction.value = null
      loadError.value = res.message || '加载风险预测失败'
      ElMessage.error(loadError.value)
      return
    }

    prediction.value = res.data
    selectedDate.value = res.data?.risk_levels?.[0]?.date || null

    const previewIndex = fieldPreviews.value.findIndex(item => item.field_id === fieldId)
    if (previewIndex >= 0) {
      fieldPreviews.value[previewIndex] = res.data
    }
  } catch (error) {
    prediction.value = null
    loadError.value = error.message || '加载风险预测失败'
    ElMessage.error(loadError.value)
  } finally {
    loading.value = false
  }
}

async function loadPreviewCards() {
  if (!fields.value.length) return

  previewLoading.value = true
  try {
    const results = await Promise.all(
      fields.value.map(field => {
        if (prediction.value?.field_id === field.field_id) return Promise.resolve(prediction.value)
        return getPrediction(field.field_id, { days: 7 })
          .then(res => ((res.code === 'OK' || res.code === 0) ? res.data : null))
          .catch(() => null)
      }),
    )
    fieldPreviews.value = results.filter(Boolean)

    if (selectedField.value) {
      const selectedPreview = fieldPreviews.value.find(item => item.field_id === selectedField.value)
      if (selectedPreview) {
        prediction.value = selectedPreview
        selectedDate.value = selectedPreview.risk_levels?.[0]?.date || null
      }
    }
  } finally {
    previewLoading.value = false
  }
}

async function loadInitialPrediction() {
  if (!selectedField.value) return
  await loadPrediction(selectedField.value)
}

async function handleFieldChange(fieldId) {
  await loadPrediction(fieldId)
}

async function handlePreviewSelect(fieldId) {
  selectedField.value = fieldId
  const preview = fieldPreviews.value.find(item => item.field_id === fieldId)
  if (preview) {
    prediction.value = preview
    selectedDate.value = preview.risk_levels?.[0]?.date || null
    loadError.value = null
    return
  }
  await handleFieldChange(fieldId)
}

async function handleCreateTask() {
  if (!prediction.value?.field_id) return
  await router.push({
    name: 'TaskCreate',
    query: {
      field_id: String(prediction.value.field_id),
    },
  })
}

onMounted(async () => {
  try {
    const res = await getFields()
    fields.value = res.data.items || []
    if (!fields.value.length) return

    selectedField.value = fields.value[0].field_id
    await loadInitialPrediction()
    loadPreviewCards()
  } catch (error) {
    ElMessage.error(error.message || '加载地块列表失败')
  }
})
</script>

<template>
  <div class="prediction-page">
    <div class="prediction-page__header">
      <div class="prediction-page__header-main">
        <h2>虫害风险预测</h2>
        <p>基于历史数据与气象趋势展示未来 7 日风险变化</p>
      </div>
      <WeatherTodayPanel
        v-if="prediction"
        :weather="displayWeather"
        :date="displayWeatherDate"
        :loading="loading"
        class="prediction-page__header-weather"
      />
    </div>

    <div class="field-cards" v-loading="previewLoading" element-loading-background="transparent">
      <div
        v-for="item in fieldPreviews"
        :key="item.field_id"
        class="field-card"
        :class="{ 'field-card--active': item.field_id === selectedField }"
        @click="handlePreviewSelect(item.field_id)"
      >
        <div class="field-card-name">{{ item.field_name }}</div>
        <div class="field-card-meta">
          <span
            class="field-risk-badge"
            :style="{
              color: riskLevelMeta(getPeakRisk(item)?.risk_level).color,
              background: riskLevelMeta(getPeakRisk(item)?.risk_level).bg,
              borderColor: riskLevelMeta(getPeakRisk(item)?.risk_level).border,
            }"
          >
            {{ riskLevelMeta(getPeakRisk(item)?.risk_level).label }}
          </span>
          <span class="field-trend" :style="{ color: trendMeta(item.trend).color }">
            {{ trendMeta(item.trend).iconChar }} {{ trendMeta(item.trend).label }}
          </span>
        </div>
      </div>
    </div>

    <el-row :gutter="16" class="toolbar-row">
      <el-col :xs="24" :sm="8" :md="6">
        <el-select v-model="selectedField" placeholder="选择地块" style="width: 100%;" @change="handleFieldChange">
          <el-option v-for="field in fields" :key="field.field_id" :label="field.field_name" :value="field.field_id" />
        </el-select>
      </el-col>
    </el-row>

    <div v-if="prediction" class="mobile-summary">
      <div class="mobile-summary__item">
        <span class="mobile-summary__label">当日风险</span>
        <el-tag
          v-if="todayRisk"
          size="small"
          :color="riskLevelMeta(todayRisk.risk_level).bg"
          :style="{ color: riskLevelMeta(todayRisk.risk_level).color, border: `1px solid ${riskLevelMeta(todayRisk.risk_level).color}` }"
        >
          {{ todayRisk.date }} · {{ riskLevelMeta(todayRisk.risk_level).label }} ({{ todayRisk.score }})
        </el-tag>
      </div>
      <div class="mobile-summary__item">
        <span class="mobile-summary__label">趋势</span>
        <TrendBadge v-if="prediction.trend" :trend="prediction.trend" />
      </div>
      <div v-if="prediction.suggestion" class="mobile-summary__item mobile-summary__item--wide">
        <span class="mobile-summary__label">建议</span>
        <span class="mobile-summary__suggestion">{{ prediction.suggestion }}</span>
      </div>
      <el-button
        v-if="hasHighRiskAlert"
        type="danger"
        size="small"
        class="mobile-summary__action"
        @click="handleCreateTask"
      >
        创建紧急防治任务
      </el-button>
    </div>

    <el-alert
      v-for="(warn, index) in warnings"
      :key="index"
      :title="warn"
      type="warning"
      show-icon
      :closable="false"
      class="data-warning-banner"
    />

    <el-card v-loading="loading" class="chart-card">
      <template #header>
        <div class="chart-card__header">
          <span class="card-title">7 日风险指数趋势</span>
          <TrendBadge v-if="prediction?.trend" :trend="prediction.trend" />
        </div>
      </template>

      <div v-if="loadError" class="chart-empty">
        <el-empty :description="loadError" :image-size="80" />
      </div>
      <div v-else-if="hasChartData" class="chart-scroll-wrap">
        <v-chart
          :option="chartOption"
          class="risk-chart"
          autoresize
          @click="onChartClick"
        />
      </div>
      <div v-else class="chart-empty">
        <el-empty :description="chartEmptyHint" :image-size="80" />
      </div>
    </el-card>

    <PredictionCard
      v-if="prediction"
      :prediction="prediction"
      :selected-date="selectedDate"
      @retry="loadPrediction"
      @select-date="selectedDate = $event"
    />
  </div>
</template>

<style scoped>
.prediction-page__header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}

.prediction-page__header-main {
  flex: 1;
  min-width: 0;
}

.prediction-page__header-main h2 {
  font-size: 22px;
  font-weight: 700;
  color: #1d2129;
  margin: 0 0 4px;
}

.prediction-page__header-main p {
  margin: 0;
  font-size: 14px;
  color: #86909c;
}

.prediction-page__header-weather {
  flex-shrink: 0;
}

.field-cards {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 16px;
  min-height: 72px;
}

.field-card {
  background: #fff;
  border: 2px solid #e5e7eb;
  border-radius: 12px;
  padding: 12px 16px;
  cursor: pointer;
  transition: all 0.18s;
  min-width: 140px;
  flex: 1;
  max-width: 200px;
}

.field-card:hover {
  border-color: #1b5e35;
  box-shadow: 0 4px 12px rgba(27, 94, 53, 0.1);
}

.field-card--active {
  border-color: #1b5e35;
  background: #f0f7f3;
  box-shadow: 0 4px 12px rgba(27, 94, 53, 0.12);
}

.field-card-name {
  font-size: 13px;
  font-weight: 600;
  color: #111827;
  margin-bottom: 8px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.field-card-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.field-risk-badge {
  display: inline-block;
  font-size: 11px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 20px;
  border: 1px solid transparent;
  white-space: nowrap;
}

.field-trend {
  font-size: 11px;
  font-weight: 600;
}

.toolbar-row {
  margin-bottom: 16px;
  align-items: center;
}

.mobile-summary {
  display: flex;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 12px 16px;
  margin-bottom: 16px;
  padding: 14px 16px;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
}

.mobile-summary__item {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  min-width: 0;
}

.mobile-summary__item--wide {
  flex: 1 1 220px;
  align-items: flex-start;
}

.mobile-summary__label {
  font-size: 12px;
  color: #6b7280;
  white-space: nowrap;
}

.mobile-summary__suggestion {
  font-size: 13px;
  color: #1d2129;
  line-height: 1.5;
}

.mobile-summary__action {
  flex-shrink: 0;
}

.data-warning-banner {
  margin-bottom: 12px;
}

.chart-card {
  margin-bottom: 16px;
}

.chart-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.card-title {
  font-weight: 600;
}

.chart-scroll-wrap {
  overflow-x: auto;
  -webkit-overflow-scrolling: touch;
}

.risk-chart {
  height: 320px;
  min-width: 520px;
}

.chart-empty {
  min-height: 200px;
  display: flex;
  align-items: center;
  justify-content: center;
}

@media (max-width: 768px) {
  .prediction-page__header {
    flex-direction: column;
  }

  .prediction-page__header-weather {
    width: 100%;
  }

  .field-card {
    max-width: none;
    flex: 1 1 calc(50% - 12px);
  }

  .risk-chart {
    min-width: 480px;
  }
}
</style>
