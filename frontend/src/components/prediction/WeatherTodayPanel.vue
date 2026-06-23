<script setup>
import { computed } from 'vue'
import { Cloudy, Drizzling, Sunny } from '@element-plus/icons-vue'

const props = defineProps({
  weather: { type: Object, default: null },
  date: { type: String, default: '' },
  loading: { type: Boolean, default: false },
})

const hasWeather = computed(() => {
  const w = props.weather
  return w && w.date != null && w.temp_avg != null
})

const sourceLabel = computed(() => {
  if (!props.weather?.source) return ''
  return props.weather.source === 'mock' ? '模拟气象' : 'Open-Meteo'
})

const weatherIcon = computed(() => {
  if (!hasWeather.value) return Cloudy
  const rain = props.weather.rainfall_mm ?? 0
  const humidity = props.weather.humidity ?? 0
  if (rain >= 8) return Drizzling
  if (humidity >= 80) return Cloudy
  return Sunny
})

const summaryText = computed(() => {
  if (props.loading) return '正在加载气象数据…'
  if (!hasWeather.value) return '暂无气象数据'
  const { temp_avg, humidity, rainfall_mm } = props.weather
  return `${temp_avg}°C · 湿度 ${humidity}% · 降水 ${rainfall_mm}mm`
})

const displayDate = computed(() => props.date || props.weather?.date || '—')
</script>

<template>
  <div class="weather-panel">
    <div class="weather-panel__title">
      <span>当日气象</span>
      <el-tag v-if="sourceLabel" size="small" type="info" effect="plain">{{ sourceLabel }}</el-tag>
    </div>
    <div class="weather-panel__body">
      <el-icon class="weather-panel__icon" :size="28"><component :is="weatherIcon" /></el-icon>
      <div class="weather-panel__info">
        <div class="weather-panel__date">{{ displayDate }}</div>
        <div class="weather-panel__summary" :class="{ 'weather-panel__summary--empty': !hasWeather }">
          {{ summaryText }}
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.weather-panel {
  min-width: 220px;
  padding: 12px 16px;
  border: 1px solid #e5e7eb;
  border-radius: 12px;
  background: linear-gradient(135deg, #f8fbff 0%, #f6ffed 100%);
}

.weather-panel__title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
  font-size: 12px;
  font-weight: 600;
  color: #4e5969;
}

.weather-panel__body {
  display: flex;
  align-items: center;
  gap: 12px;
}

.weather-panel__icon {
  color: #1b5e35;
  flex-shrink: 0;
}

.weather-panel__date {
  font-size: 13px;
  font-weight: 600;
  color: #1d2129;
}

.weather-panel__summary {
  margin-top: 4px;
  font-size: 13px;
  color: #4e5969;
  line-height: 1.4;
}

.weather-panel__summary--empty {
  color: #faad14;
}
</style>
