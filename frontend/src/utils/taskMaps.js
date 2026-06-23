/** 任务优先级 → Element Plus ElTag 合法 type */
export const priorityMap = {
  urgent: { label: '紧急', type: 'danger' },
  normal: { label: '普通', type: 'info' },
}

export function priorityMeta(priority) {
  return priorityMap[priority] || { label: priority || '未知', type: 'info' }
}

/** 工人档案 status → 展示标签 */
export const workerStatusMap = {
  idle: { label: '空闲', type: 'success' },
  busy: { label: '忙碌', type: 'warning' },
  offline: { label: '离线', type: 'info' },
}

export function workerStatusMeta(status) {
  return workerStatusMap[status] || { label: status || '未知', type: 'info' }
}

/** 管理端看板六列（与 US-TS-003-3 测试基线一致） */
export const kanbanColumns = [
  { status: 'pending',     label: '待分配', color: '#6B7280', bg: '#F3F4F6', icon: 'Clock' },
  { status: 'assigned',    label: '已分配', color: '#92400E', bg: '#FFFBEB', icon: 'User' },
  { status: 'confirmed',   label: '已确认', color: '#1D4ED8', bg: '#EFF6FF', icon: 'Select' },
  { status: 'in_progress', label: '进行中', color: '#5B21B6', bg: '#F5F3FF', icon: 'Loading' },
  { status: 'completed',   label: '已完成', color: '#15803D', bg: '#F0FDF4', icon: 'CircleCheck' },
  { status: 'rejected',    label: '已拒绝', color: '#B91C1C', bg: '#FEF2F2', icon: 'CircleClose' },
]
