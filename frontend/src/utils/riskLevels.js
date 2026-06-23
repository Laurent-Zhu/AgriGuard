/** 风险等级四档映射（与 SRS / GET /prediction 契约一致） */
export const riskLevelMap = {
  low:      { label: '低风险',   color: '#fadb14', bg: '#fffbe6', border: '#ffe58f', scoreRange: '< 30' },
  medium:   { label: '中风险',   color: '#fa8c16', bg: '#fff7e6', border: '#ffd591', scoreRange: '30–60' },
  high:     { label: '高风险',   color: '#f5222d', bg: '#fff1f0', border: '#ffa39e', scoreRange: '60–80' },
  critical: { label: '极高风险', color: '#cf1322', bg: '#fff1f0', border: '#a8071a', scoreRange: '> 80' },
}

export function riskLevelMeta(level) {
  return riskLevelMap[level] || {
    label: level || '未知',
    color: '#86909c',
    bg: '#f5f5f5',
    border: '#e5e7eb',
    scoreRange: '',
  }
}

export function riskLevelColor(level) {
  return riskLevelMeta(level).color
}

/**
 * 趋势展示元数据（SRS / 现有页面中文值：上升、下降、平稳、未知）
 */
const TREND_ALIASES = {
  rising: 'rising',
  上升: 'rising',
  declining: 'declining',
  下降: 'declining',
  stable: 'stable',
  平稳: 'stable',
  稳定: 'stable',
  持平: 'stable',
  unknown: 'unknown',
  未知: 'unknown',
}

const trendStyleMap = {
  rising:    { label: '上升', icon: 'Top',    iconChar: '↑', color: '#f5222d' },
  stable:    { label: '平稳', icon: 'Minus',  iconChar: '→', color: '#faad14' },
  declining: { label: '下降', icon: 'Bottom', iconChar: '↓', color: '#52c41a' },
  unknown:   { label: '未知', icon: 'Minus',  iconChar: '—', color: '#6B7280' },
}

export function trendMeta(trend) {
  const key = TREND_ALIASES[trend] || TREND_ALIASES[String(trend || '').toLowerCase()] || 'unknown'
  const style = trendStyleMap[key]
  return { ...style, raw: trend }
}
