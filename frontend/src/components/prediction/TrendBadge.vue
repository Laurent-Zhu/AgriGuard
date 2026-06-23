<script setup>
import { computed } from 'vue'
import { Top, Bottom, Minus } from '@element-plus/icons-vue'
import { trendMeta } from '../../utils/riskLevels.js'

const props = defineProps({
  trend: { type: String, default: '' },
})

const meta = computed(() => trendMeta(props.trend))

const iconComponent = computed(() => {
  if (meta.value.icon === 'Top') return Top
  if (meta.value.icon === 'Bottom') return Bottom
  return Minus
})
</script>

<template>
  <span class="trend-badge" :style="{ color: meta.color }">
    <el-icon :size="16"><component :is="iconComponent" /></el-icon>
    <span>{{ meta.raw || meta.label }}</span>
  </span>
</template>

<style scoped>
.trend-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
  font-weight: 500;
}
</style>
