import axios from 'axios'

const http = axios.create({
  baseURL: '/api/v1',
  timeout: 10000,
})

http.interceptors.request.use(config => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

http.interceptors.response.use(
  res => res.data,
  err => {
    const requestUrl = err.config?.url || ''
    if (err.response?.status === 401 && requestUrl !== '/auth/login') {
      localStorage.removeItem('access_token')
      localStorage.removeItem('user_role')
      localStorage.removeItem('user')
      if (window.location.pathname !== '/login') window.location.href = '/login'
    }
    return Promise.reject(err.response?.data || err)
  }
)

const USE_MOCK = import.meta.env.VITE_USE_MOCK === 'true'
const TASKS_MOCK = import.meta.env.VITE_TASKS_MOCK === 'true'
const LOGS_MOCK = import.meta.env.VITE_LOGS_MOCK === 'true'
const PREDICTION_MOCK = import.meta.env.VITE_PREDICTION_MOCK === 'true'

export function mock(data, delay = 400) {
  return new Promise(resolve => setTimeout(() => resolve({ code: 'OK', message: 'success', data }), delay))
}

function getCurrentUser() {
  try {
    return JSON.parse(localStorage.getItem('user') || 'null')
  } catch {
    return null
  }
}

function setCurrentUser(nextUser) {
  if (!nextUser) {
    localStorage.removeItem('user')
    localStorage.removeItem('user_role')
    return
  }
  localStorage.setItem('user', JSON.stringify(nextUser))
  localStorage.setItem('user_role', nextUser.role || '')
}

const MOCK = import.meta.env.DEV ? {
  users: {
    farmer01: { user_id: 1, username: 'farmer01', name: '张三', role: 'farmer', phone: '13800000001', status: 'active', password: '123456' },
    manager01: { user_id: 2, username: 'manager01', name: '王经理', role: 'manager', phone: '13800000002', status: 'active', password: '123456' },
    worker01: { user_id: 3, username: 'worker01', name: '李四', role: 'worker', phone: '13800000003', status: 'active', password: '123456' },
  },
  fields: [
    { field_id: 1, field_name: '一号水稻田', crop_type: '水稻', location: '东区一块', area_mu: 12.5 },
    { field_id: 2, field_name: '二号棉花田', crop_type: '棉花', location: '西区三块', area_mu: 8.0 },
    { field_id: 3, field_name: '三号玉米地', crop_type: '玉米', location: '南区二块', area_mu: 15.3 },
  ],
  workers: [
    { worker_id: 1, user_id: 3, username: 'worker01', name: '李四', skill_tags: ['水稻', '棉花'], status: 'idle', active_tasks: 1, area: '东区' },
    { worker_id: 2, user_id: 4, username: 'worker02', name: '王五', skill_tags: ['玉米', '蔬菜'], status: 'busy', active_tasks: 3, area: '南区' },
    { worker_id: 3, user_id: 5, username: 'worker03', name: '赵六', skill_tags: ['水稻'], status: 'idle', active_tasks: 0, area: '西区' },
  ],
  knowledge: [
    {
      treatment_id: 1,
      pest_type: '稻飞虱',
      recommended_drug: '吡虫啉',
      dosage: '按标签推荐剂量兑水喷雾',
      frequency: '7-10天复查一次',
      safety_tips: '佩戴防护用品，避开高温时段',
      source: '《水稻病虫害防治》第3章',
      sources: [
        {
          source: '《水稻病虫害防治》第3章',
          pest_type: '稻飞虱',
          score: 0.92,
          excerpt: '稻飞虱是水稻主要害虫，推荐按标签剂量兑水喷雾，并在7-10天后复查。',
        },
      ],
    },
    {
      treatment_id: 2,
      pest_type: '棉铃虫',
      recommended_drug: '甲维盐',
      dosage: '15-20ml/亩兑水30kg',
      frequency: '每5-7天喷一次',
      safety_tips: '避免在花期施药',
      source: '《棉花综合防治手册》',
      sources: [
        {
          source: '《棉花综合防治手册》',
          pest_type: '棉铃虫',
          score: 0.88,
          excerpt: '棉铃虫发生期需关注幼虫密度，按推荐剂量施药并避开棉花盛花期。',
        },
      ],
    },
    {
      treatment_id: 3,
      pest_type: '玉米螟',
      recommended_drug: '氯虫苯甲酰胺',
      dosage: '10ml/亩',
      frequency: '幼虫期施药一次',
      safety_tips: '远离水源施药',
      source: '《玉米病虫害图谱》第2章',
      sources: [
        {
          source: '《玉米病虫害图谱》第2章',
          pest_type: '玉米螟',
          score: 0.86,
          excerpt: '玉米螟幼虫期是防治关键窗口，应避免药液污染水源并做好人员防护。',
        },
      ],
    },
    {
      treatment_id: 4,
      pest_type: '蚜虫',
      recommended_drug: '啶虫脒',
      dosage: '3%啶虫脒乳油1500-2000倍液喷雾',
      frequency: '发生初期施药，5-7天后复查',
      safety_tips: '避开高温和花期施药，注意保护蜜蜂等授粉昆虫',
      source: '《蚜虫综合防治技术手册》',
      sources: [
        {
          source: '《蚜虫综合防治技术手册》',
          pest_type: '蚜虫',
          score: 0.9,
          excerpt: '蚜虫发生初期可选用啶虫脒等药剂，注意避开花期并保护天敌。',
        },
      ],
    },
    {
      treatment_id: 5,
      pest_type: '二化螟',
      recommended_drug: '氯虫苯甲酰胺',
      dosage: '20%氯虫苯甲酰胺悬浮剂10ml/亩兑水30kg喷雾',
      frequency: '卵孵化高峰期施药一次，必要时7天后补施',
      safety_tips: '施药时远离水源，穿戴防护用品',
      source: '《水稻二化螟防治技术》',
      sources: [
        {
          source: '《水稻二化螟防治技术》',
          pest_type: '二化螟',
          score: 0.89,
          excerpt: '二化螟防治宜抓住卵孵化高峰期，按推荐剂量均匀喷雾。',
        },
      ],
    },
    {
      treatment_id: 6,
      pest_type: '稻纵卷叶螟',
      recommended_drug: '甲维盐',
      dosage: '5%甲维盐水分散粒剂10-15g/亩兑水喷雾',
      frequency: '每代初发期施药，必要时7天后复施',
      safety_tips: '避开水稻扬花期，施药后短期内避免人员进入田间',
      source: '《水稻病虫害综合防治技术》',
      sources: [
        {
          source: '《水稻病虫害综合防治技术》',
          pest_type: '稻纵卷叶螟',
          score: 0.87,
          excerpt: '稻纵卷叶螟应在低龄幼虫期及时防治，重点喷施水稻上部叶片。',
        },
      ],
    },
  ],
  tasks: [
    { task_id: 1, field: { field_id: 1, field_name: '一号水稻田' }, pest_type: '稻飞虱', priority: 'urgent', status: 'assigned', worker: { user_id: 3, name: '李四' }, create_time: '2026-06-09T10:00:00+08:00', note: '优先处理靠近水渠的区域' },
    { task_id: 2, field: { field_id: 2, field_name: '二号棉花田' }, pest_type: '棉铃虫', priority: 'normal', status: 'confirmed', worker: { user_id: 5, name: '赵六' }, create_time: '2026-06-09T09:00:00+08:00', note: '' },
    { task_id: 3, field: { field_id: 3, field_name: '三号玉米地' }, pest_type: '玉米螟', priority: 'normal', status: 'in_progress', worker: { user_id: 4, name: '王五' }, create_time: '2026-06-08T15:00:00+08:00', note: '' },
    { task_id: 4, field: { field_id: 1, field_name: '一号水稻田' }, pest_type: '二化螟', priority: 'normal', status: 'completed', worker: { user_id: 3, name: '李四' }, create_time: '2026-06-07T14:00:00+08:00', note: '' },
    { task_id: 5, field: { field_id: 2, field_name: '二号棉花田' }, pest_type: '蚜虫', priority: 'urgent', status: 'pending', worker: null, create_time: '2026-06-10T08:00:00+08:00', note: '待分配工人' },
    { task_id: 6, field: { field_id: 3, field_name: '三号玉米地' }, pest_type: '地老虎', priority: 'normal', status: 'rejected', worker: { user_id: 4, name: '王五' }, create_time: '2026-06-09T11:00:00+08:00', reject_reason: '当天已有其他紧急任务', note: '工人：当天已有其他紧急任务' },
  ],
  logs: [
    { log_id: 1, task_id: 4, field_name: '一号水稻田', worker_name: '李四', pest_type: '二化螟', drug_used: '氯虫苯甲酰胺', dosage_actual: '10ml/亩', photos: ['https://example.com/tasks/4/photo1.jpg'], operation_time: '2026-06-07T16:30:00+08:00', note: '喷雾作业完成，天气晴好' },
    { log_id: 2, task_id: 7, field_name: '三号玉米地', worker_name: '王五', pest_type: '玉米螟', drug_used: '甲维盐', dosage_actual: '15ml/亩', photos: ['https://example.com/tasks/7/photo1.jpg'], operation_time: '2026-06-06T14:00:00+08:00', note: '' },
  ],
  prediction: {
    field_id: 1,
    field_name: '一号水稻田',
    pest_type: '稻飞虱',
    days: 7,
    risk_levels: [
      { date: '2026-06-10', risk_level: 'medium', score: 52 },
      { date: '2026-06-11', risk_level: 'medium', score: 61 },
      { date: '2026-06-12', risk_level: 'high', score: 74 },
      { date: '2026-06-13', risk_level: 'high', score: 79 },
      { date: '2026-06-14', risk_level: 'critical', score: 88 },
      { date: '2026-06-15', risk_level: 'high', score: 71 },
      { date: '2026-06-16', risk_level: 'medium', score: 55 },
    ],
    trend: '上升',
    key_factors: ['近30天检测到稻飞虱3次', '连续降雨后湿度持续偏高（>85%）', '温度20-28℃，适宜虫害繁殖'],
    suggestion: '建议提前安排稻飞虱防治，可创建防治任务',
    data_warnings: [],
  },
  predictions: {
    1: {
      field_id: 1, field_name: '一号水稻田', days: 7,
      risk_levels: [
        { date: '2026-06-10', risk_level: 'medium', score: 52 },
        { date: '2026-06-11', risk_level: 'medium', score: 61 },
        { date: '2026-06-12', risk_level: 'high', score: 74 },
        { date: '2026-06-13', risk_level: 'high', score: 79 },
        { date: '2026-06-14', risk_level: 'critical', score: 88 },
        { date: '2026-06-15', risk_level: 'high', score: 71 },
        { date: '2026-06-16', risk_level: 'medium', score: 55 },
      ],
      trend: '上升',
      key_factors: ['近30天检测到稻飞虱3次', '连续降雨后湿度持续偏高（>85%）', '温度20-28℃，适宜虫害繁殖'],
      suggestion: '建议提前安排稻飞虱防治，可创建防治任务',
      data_warnings: [],
    },
    2: {
      field_id: 2, field_name: '二号棉花田', days: 7,
      risk_levels: [
        { date: '2026-06-10', risk_level: 'low', score: 18 },
        { date: '2026-06-11', risk_level: 'low', score: 22 },
        { date: '2026-06-12', risk_level: 'medium', score: 35 },
        { date: '2026-06-13', risk_level: 'medium', score: 41 },
        { date: '2026-06-14', risk_level: 'medium', score: 38 },
        { date: '2026-06-15', risk_level: 'low', score: 27 },
        { date: '2026-06-16', risk_level: 'low', score: 20 },
      ],
      trend: '平稳',
      key_factors: ['棉铃虫种群密度处于低位', '近期气温偏低不利于虫卵孵化', '上周已完成一次预防性喷药'],
      suggestion: '当前风险较低，保持日常监测即可',
      data_warnings: [],
    },
    3: {
      field_id: 3, field_name: '三号玉米地', days: 7,
      risk_levels: [
        { date: '2026-06-10', risk_level: 'high', score: 67 },
        { date: '2026-06-11', risk_level: 'high', score: 63 },
        { date: '2026-06-12', risk_level: 'medium', score: 58 },
        { date: '2026-06-13', risk_level: 'medium', score: 49 },
        { date: '2026-06-14', risk_level: 'medium', score: 43 },
        { date: '2026-06-15', risk_level: 'low', score: 31 },
        { date: '2026-06-16', risk_level: 'low', score: 25 },
      ],
      trend: '下降',
      key_factors: ['玉米螟已进入末代，活跃度下降', '前期防治效果良好', '近期气温逐渐降低'],
      suggestion: '风险持续下降，可暂缓防治，密切关注后续天气变化',
      data_warnings: [],
    },
  },
} : { users: {}, fields: [], workers: [], knowledge: [], tasks: [], logs: [], prediction: {}, predictions: {} }

const MOCK_ADMIN_USERS = import.meta.env.DEV ? [
  { id: 1, username: 'farmer01', name: '张三', role: 'farmer', phone: '13800000001', status: 'active' },
  { id: 2, username: 'manager01', name: '王经理', role: 'manager', phone: '13800000002', status: 'active' },
  { id: 3, username: 'worker01', name: '李四', role: 'worker', phone: '13800000003', status: 'active' },
  { id: 4, username: 'worker02', name: '王五', role: 'worker', phone: '13800000004', status: 'active' },
  { id: 5, username: 'worker03', name: '赵六', role: 'worker', phone: '13800000005', status: 'active' },
] : []

function mockAdminOk(data, message = 'success', delay = 400) {
  return new Promise(resolve => setTimeout(() => resolve({ code: 0, message, data }), delay))
}

function mockAdminErr(code, message, delay = 400) {
  return new Promise((_, reject) => setTimeout(() => reject({ code, message, data: null }), delay))
}

const MOCK_AUDIT_RECORDS = import.meta.env.DEV ? [
  {
    record_id: 1,
    record_type: 'recommendation',
    action_type: 'worker_recommendation',
    actor: { user_id: 2, username: 'manager01', name: '王经理', role: 'manager' },
    target: { type: 'field', id: 1, label: '一号水稻田' },
    summary: '王经理查询工人推荐，共返回 2 人',
    detail: {
      field_id: 1,
      field_name: '一号水稻田',
      pest_type: '稻飞虱',
      recommended: { user_id: 3, name: '李四', status: 'idle', active_tasks: 1, match_score: 0.92 },
      workers: [
        { user_id: 3, name: '李四', status: 'idle', active_tasks: 1, skill_tags: ['水稻', '棉花'], area: '东区', match_score: 0.92 },
        { user_id: 5, name: '赵六', status: 'idle', active_tasks: 0, skill_tags: ['水稻'], area: '西区', match_score: 0.78 },
      ],
      total: 2,
    },
    created_at: '2026-06-16T09:18:00+08:00',
  },
  {
    record_id: 2,
    record_type: 'operation',
    action_type: 'task_status_change',
    actor: { user_id: 2, username: 'manager01', name: '王经理', role: 'manager' },
    target: { type: 'task', id: 12, label: 'task#12 稻飞虱' },
    summary: '任务 #12 状态从 pending 变更为 assigned',
    detail: {
      task_id: 12,
      field_id: 1,
      field_name: '一号水稻田',
      pest_type: '稻飞虱',
      from_status: 'pending',
      to_status: 'assigned',
      note: '优先派工',
    },
    created_at: '2026-06-16T08:45:00+08:00',
  },
  {
    record_id: 3,
    record_type: 'operation',
    action_type: 'login',
    actor: { user_id: 2, username: 'manager01', name: '王经理', role: 'manager' },
    target: { type: 'auth_session', id: 2, label: '王经理(manager01)' },
    summary: '王经理(manager01) 登录系统',
    detail: { entry: 'web' },
    created_at: '2026-06-16T08:30:00+08:00',
  },
] : []

function nextMockAdminUserId() {
  return MOCK_ADMIN_USERS.reduce((max, user) => Math.max(max, user.id), 0) + 1
}

function nextMockWorkerId() {
  return MOCK.workers.reduce((max, worker) => Math.max(max, worker.worker_id), 0) + 1
}

function nextMockAuditRecordId() {
  return MOCK_AUDIT_RECORDS.reduce((max, record) => Math.max(max, record.record_id), 0) + 1
}

function findMockAdminUserById(id) {
  return MOCK_ADMIN_USERS.find(user => user.id === Number(id))
}

function findMockAdminUserByUsername(username) {
  return MOCK_ADMIN_USERS.find(user => user.username === username)
}

function findMockWorkerByUserId(userId) {
  return MOCK.workers.find(worker => worker.user_id === Number(userId))
}

function findMockWorkerById(workerId) {
  return MOCK.workers.find(worker => worker.worker_id === Number(workerId))
}

function normalizeMockWorker(worker) {
  if (!worker) return worker
  const adminUser = worker.user_id ? findMockAdminUserById(worker.user_id) : null
  return {
    ...worker,
    username: adminUser?.username || worker.username || '',
    name: adminUser?.name || worker.name,
    role: adminUser?.role || worker.role || '',
    profile_status: adminUser?.status || worker.profile_status || 'active',
    is_active: adminUser ? adminUser.status !== 'disabled' : worker.is_active,
  }
}

function isAssignableWorker(worker) {
  return Boolean(
    worker?.user_id &&
    worker.role === 'worker' &&
    worker.profile_status === 'active' &&
    worker.is_active !== false,
  )
}

function findAssignableMockWorkerByUserId(userId) {
  const worker = MOCK.workers
    .map(item => normalizeMockWorker(item))
    .find(item => item.user_id === Number(userId))
  return isAssignableWorker(worker) ? worker : null
}

function serializeMockAdminUser(user) {
  return { ...user }
}

function serializeMockCurrentUser(adminUser) {
  return {
    user_id: adminUser.id,
    username: adminUser.username,
    name: adminUser.name,
    role: adminUser.role,
    phone: adminUser.phone || '',
    status: adminUser.status || 'active',
    permissions: [],
  }
}

function serializeMockAuditActor(user) {
  if (!user) return null
  return {
    user_id: user.id ?? user.user_id,
    username: user.username || '',
    name: user.name || user.username || '',
    role: user.role || '',
  }
}

function appendMockAuditRecord({
  record_type,
  action_type,
  actor,
  target,
  summary,
  detail = {},
  created_at = new Date().toISOString(),
}) {
  const record = {
    record_id: nextMockAuditRecordId(),
    record_type,
    action_type,
    actor: serializeMockAuditActor(actor),
    target: target || { type: '', id: null, label: '' },
    summary,
    detail,
    created_at,
  }
  MOCK_AUDIT_RECORDS.unshift(record)
  return record
}

function getCurrentMockAdminUser() {
  const currentUser = getCurrentUser()
  if (!currentUser?.user_id) return null
  return findMockAdminUserById(currentUser.user_id) || currentUser
}

function filterMockAuditRecords(params = {}) {
  let items = [...MOCK_AUDIT_RECORDS]

  if (params.start_date) {
    items = items.filter(item => item.created_at.slice(0, 10) >= params.start_date)
  }
  if (params.end_date) {
    items = items.filter(item => item.created_at.slice(0, 10) <= params.end_date)
  }
  if (params.record_type) {
    items = items.filter(item => item.record_type === params.record_type)
  }
  if (params.action_type) {
    items = items.filter(item => item.action_type === params.action_type)
  }

  return items
}

function filterMockLogs(params = {}) {
  let items = [...MOCK.logs]
  if (params.pest_type) items = items.filter(item => item.pest_type?.includes(params.pest_type))
  if (params.field_id) items = items.filter(item => item.field_id === Number(params.field_id))
  if (params.worker_id) items = items.filter(item => item.worker_id === Number(params.worker_id))
  if (params.start_date) items = items.filter(item => item.operation_time?.slice(0, 10) >= params.start_date)
  if (params.end_date) items = items.filter(item => item.operation_time?.slice(0, 10) <= params.end_date)
  return items
}

function syncMockLoginUser(adminUser, password) {
  const existingEntry = Object.entries(MOCK.users).find(([, value]) => value.user_id === adminUser.id)
  const currentPassword = password ?? existingEntry?.[1]?.password ?? '123456'
  if (existingEntry && existingEntry[0] !== adminUser.username) {
    delete MOCK.users[existingEntry[0]]
  }
  MOCK.users[adminUser.username] = {
    user_id: adminUser.id,
    username: adminUser.username,
    name: adminUser.name,
    role: adminUser.role,
    phone: adminUser.phone || '',
    status: adminUser.status || 'active',
    password: currentPassword,
  }
  syncMockStoredCurrentUser(adminUser)
}

function syncMockStoredCurrentUser(adminUser) {
  const currentUser = getCurrentUser()
  if (!currentUser || currentUser.user_id !== adminUser.id) return
  setCurrentUser(serializeMockCurrentUser(adminUser))
}

function ensureMockWorkerArchive(adminUser, overrides = {}) {
  if (adminUser.role !== 'worker') return null
  let worker = findMockWorkerByUserId(adminUser.id)
  if (!worker) {
    worker = {
      worker_id: nextMockWorkerId(),
      user_id: adminUser.id,
      username: adminUser.username,
      name: adminUser.name,
      skill_tags: [],
      status: 'offline',
      active_tasks: 0,
      area: '',
    }
    MOCK.workers.push(worker)
  }
  Object.assign(worker, overrides, {
    user_id: adminUser.id,
    username: adminUser.username,
    name: adminUser.name,
  })
  return worker
}

function removeMockWorkerArchive(userId) {
  const idx = MOCK.workers.findIndex(worker => worker.user_id === Number(userId))
  if (idx !== -1) MOCK.workers.splice(idx, 1)
}

if (import.meta.env.DEV) {
  MOCK_ADMIN_USERS.forEach(user => {
    syncMockLoginUser(user)
    if (user.role === 'worker') ensureMockWorkerArchive(user)
  })
}

export function login(username, password) {
  if (USE_MOCK) {
    const u = MOCK.users[username]
    if (!u || u.password !== password) {
      return Promise.reject({ code: 'INVALID_CREDENTIALS', message: '账号或密码错误', data: null })
    }
    const token = `mock-token-${u.user_id}-${Date.now()}`
    const adminUser = findMockAdminUserById(u.user_id) || findMockAdminUserByUsername(username)
    if (adminUser) {
      appendMockAuditRecord({
        record_type: 'operation',
        action_type: 'login',
        actor: adminUser,
        target: { type: 'auth_session', id: adminUser.id, label: `${adminUser.name}(${adminUser.username})` },
        summary: `${adminUser.name}(${adminUser.username}) 登录系统`,
        detail: { entry: 'web' },
      })
    }
    return mock({
      access_token: token,
      token_type: 'Bearer',
      expires_in: 7200,
      user: {
        user_id: u.user_id,
        username: adminUser?.username || u.username,
        name: adminUser?.name || u.name,
        role: adminUser?.role || u.role,
        phone: adminUser?.phone || '',
        status: adminUser?.status || 'active',
      },
    })
  }
  return http.post('/auth/login', { username, password })
}

export function logout() {
  if (USE_MOCK) {
    const currentUser = getCurrentMockAdminUser()
    if (currentUser) {
      appendMockAuditRecord({
        record_type: 'operation',
        action_type: 'logout',
        actor: currentUser,
        target: { type: 'auth_session', id: currentUser.id, label: `${currentUser.name}(${currentUser.username})` },
        summary: `${currentUser.name}(${currentUser.username}) 退出系统`,
        detail: {},
      })
    }
    return mock(null, 200)
  }
  return http.post('/auth/logout')
}

export function getMe() {
  if (USE_MOCK) {
    const token = localStorage.getItem('access_token')
    const currentUser = getCurrentUser()
    const role = currentUser?.role || localStorage.getItem('user_role')
    if (!token || !role || !token.startsWith('mock-token-')) {
      return Promise.reject({ code: 'UNAUTHORIZED', message: '请先登录', data: null })
    }
    const adminUser = findMockAdminUserById(currentUser?.user_id) || findMockAdminUserByUsername(currentUser?.username)
    if (!adminUser) return Promise.reject({ code: 'UNAUTHORIZED', message: '请先登录', data: null })
    return mock(serializeMockCurrentUser(adminUser))
  }
  return http.get('/auth/me')
}

export function getFields(params = {}) {
  if (USE_MOCK) {
    const status = params.status || 'active'
    let items = MOCK.fields.map(field => ({ status: 'active', task_count: 0, ...field }))
    if (status !== 'all') {
      items = items.filter(field => (field.status || 'active') === status)
    }
    return mock({ items, page: 1, page_size: 20, total: items.length })
  }
  return http.get('/fields/', { params })
}

export function createField(data) {
  if (USE_MOCK) {
    const field = { field_id: Date.now(), ...data }
    MOCK.fields.push(field)
    return mock(field)
  }
  return http.post('/fields/', data)
}

export function updateField(id, data) {
  if (USE_MOCK) {
    const idx = MOCK.fields.findIndex(field => field.field_id === id)
    if (idx >= 0) MOCK.fields[idx] = { ...MOCK.fields[idx], ...data }
    return mock(MOCK.fields[idx])
  }
  return http.put(`/fields/${id}/`, data)
}

export function disableField(id) {
  if (USE_MOCK) {
    const field = MOCK.fields.find(item => item.field_id === Number(id))
    if (field) field.status = 'disabled'
    return mock(field)
  }
  return http.patch(`/fields/${id}/disable/`)
}

export function enableField(id) {
  if (USE_MOCK) {
    const field = MOCK.fields.find(item => item.field_id === Number(id))
    if (field) field.status = 'active'
    return mock(field)
  }
  return http.patch(`/fields/${id}/enable/`)
}

export function getWorkers(params = {}) {
  if (USE_MOCK) {
    const items = MOCK.workers.map(worker => normalizeMockWorker(worker)).filter(isAssignableWorker)
    return mock({ items, page: 1, page_size: 20, total: items.length })
  }
  return http.get('/workers/', { params })
}

export function getRecommendWorkers({ field_id, pest_type }) {
  if (TASKS_MOCK) {
    const field = MOCK.fields.find(item => item.field_id === field_id)
    const cropType = field?.crop_type || ''

    const scored = MOCK.workers
      .map(worker => normalizeMockWorker(worker))
      .filter(isAssignableWorker)
      .filter(worker => worker.status !== 'offline')
      .map(worker => {
        let score = 0
        const reasons = []

        if (worker.skill_tags.includes(pest_type) || worker.skill_tags.includes(cropType)) {
          score += 0.4
          const matched = worker.skill_tags.includes(cropType) ? cropType : pest_type
          reasons.push(`技能匹配${matched}`)
        }

        score += 0.3 * (1 - Math.min(worker.active_tasks, 10) / 10)
        if (worker.active_tasks <= 1) reasons.push(`低负载(${worker.active_tasks}项)`)
        else if (worker.active_tasks <= 3) reasons.push(`中等负载(${worker.active_tasks}项)`)

        if (worker.status === 'idle') {
          score += 0.2
          reasons.push('空闲')
        } else if (worker.status === 'busy') {
          score += 0.1
          reasons.push('忙碌中')
        }

        if (worker.area && field?.location && field.location.includes(worker.area)) {
          score += 0.1
          reasons.push('区域覆盖')
        }

        return {
          user_id: worker.user_id,
          name: worker.name,
          skill_tags: worker.skill_tags,
          status: worker.status,
          active_tasks: worker.active_tasks,
          area: worker.area,
          match_score: Number(score.toFixed(2)),
          match_reason: reasons.length ? reasons.join(' + ') : '无匹配项',
        }
      })
      .sort((a, b) => b.match_score - a.match_score || a.active_tasks - b.active_tasks)

    const result = {
      workers: scored,
      items: scored,
      recommended: scored[0] || null,
      total: scored.length,
    }
    const currentUser = getCurrentMockAdminUser()
    if (currentUser && field) {
      appendMockAuditRecord({
        record_type: 'recommendation',
        action_type: 'worker_recommendation',
        actor: currentUser,
        target: { type: 'field', id: field.field_id, label: field.field_name },
        summary: `${currentUser.name}查询工人推荐，共返回 ${result.total} 人`,
        detail: {
          field_id: field.field_id,
          field_name: field.field_name,
          pest_type: pest_type || '',
          recommended: result.recommended,
          workers: result.workers,
          total: result.total,
        },
      })
    }
    return mock(result)
  }
  return http.get('/tasks/recommend-workers', { params: { field_id, pest_type } })
}

export function createWorker(data) {
  if (USE_MOCK) {
    if (findMockAdminUserByUsername(data.username)) {
      return mockAdminErr(400, 'username: 用户名已存在')
    }
    const user = {
      id: nextMockAdminUserId(),
      username: data.username,
      name: data.name || data.username,
      role: 'worker',
      phone: '',
      status: 'active',
    }
    MOCK_ADMIN_USERS.push(user)
    syncMockLoginUser(user, data.password)
    const worker = {
      worker_id: nextMockWorkerId(),
      user_id: user.id,
      username: user.username,
      name: user.name,
      skill_tags: data.skill_tags || [],
      status: data.status,
      area: data.area || '',
      active_tasks: 0,
    }
    MOCK.workers.push(worker)
    return mock(normalizeMockWorker(worker))
  }
  return http.post('/workers/', data)
}

export function updateWorker(id, data) {
  if (USE_MOCK) {
    const idx = MOCK.workers.findIndex(worker => worker.worker_id === Number(id))
    if (idx === -1) return mockAdminErr(404, '工人不存在')
    MOCK.workers[idx] = { ...MOCK.workers[idx], ...data }
    const worker = MOCK.workers[idx]
    if (worker.user_id) {
      const adminUser = findMockAdminUserById(worker.user_id)
      if (adminUser) {
        adminUser.name = worker.name
        syncMockLoginUser(adminUser)
      }
    }
    return mock(normalizeMockWorker(worker))
  }
  return http.put(`/workers/${id}/`, data)
}

export function deleteWorker(id) {
  if (USE_MOCK) {
    const idx = MOCK.workers.findIndex(worker => worker.worker_id === Number(id))
    if (idx !== -1) MOCK.workers.splice(idx, 1)
    return mock(null)
  }
  return http.delete(`/workers/${id}/`)
}

function withTreatmentSources(item) {
  if (Array.isArray(item.sources) && item.sources.length) return item
  return {
    ...item,
    sources: item.source
      ? [{
          source: item.source,
          pest_type: item.pest_type,
          score: null,
          excerpt: `${item.pest_type}推荐使用${item.recommended_drug}，剂量为${item.dosage}，频率为${item.frequency}。`,
        }]
      : [],
  }
}

export function getKnowledge(params = {}) {
  if (USE_MOCK) {
    let items = MOCK.knowledge.filter(item => item.is_active !== false)
    if (params.keyword) {
      const keyword = String(params.keyword).trim()
      items = items.filter(item =>
        item.pest_type.includes(keyword) || item.recommended_drug.includes(keyword)
      )
    }
    return mock({ items, page: 1, page_size: 20, total: items.length })
  }
  return http.get('/knowledge', { params })
}

export function createKnowledge(data) {
  if (USE_MOCK) {
    const item = { ...data, treatment_id: Date.now(), is_active: true }
    MOCK.knowledge.push(item)
    return mock(item)
  }
  return http.post('/knowledge', data)
}

export function updateKnowledge(id, data) {
  if (USE_MOCK) {
    const idx = MOCK.knowledge.findIndex(item => item.treatment_id === id)
    if (idx !== -1) Object.assign(MOCK.knowledge[idx], data)
    return mock(MOCK.knowledge[idx])
  }
  return http.put(`/knowledge/${id}`, data)
}

export function deleteKnowledge(id) {
  if (USE_MOCK) {
    const idx = MOCK.knowledge.findIndex(item => item.treatment_id === id)
    if (idx !== -1) MOCK.knowledge[idx].is_active = false
    return mock(null)
  }
  return http.delete(`/knowledge/${id}`)
}

export function listDocuments() {
  return http.get('/knowledge/documents')
}

export function uploadDocument(formData) {
  return http.post('/knowledge/documents', formData, { timeout: 60000 })
}

export function deleteDocument(docId) {
  return http.delete(`/knowledge/documents/${docId}`)
}

export function getTreatment(pestType, resultId) {
  if (import.meta.env.VITE_RECOGNITION_MOCK === 'true') {
    const normalizedPestType = normalizeTreatmentPestType(pestType)
    const knowledge = MOCK.knowledge.find(item => item.pest_type === normalizedPestType)
    if (!knowledge) {
      return Promise.reject({ code: 'TREATMENT_NOT_FOUND', message: '暂无该虫害的可靠防治方案，建议咨询当地农技站' })
    }
    return mock(withTreatmentSources(knowledge))
  }
  const params = resultId != null ? { result_id: resultId } : {}
  return http.get(`/treatment/${encodeURIComponent(pestType)}`, { params, timeout: 60000 })
}

const MOCK_PESTS = ['稻飞虱', '棉铃虫', '玉米螟', '蚜虫', '二化螟']
const TREATMENT_PEST_ALIASES = {
  'brown plant hopper': '稻飞虱',
  'corn borer': '玉米螟',
  aphids: '蚜虫',
  'yellow rice borer': '二化螟',
  'rice leaf roller': '稻纵卷叶螟',
}
function normalizeTreatmentPestType(pestType) {
  const key = String(pestType || '').trim()
  return TREATMENT_PEST_ALIASES[key] || key
}
const DEMO_RECOGNITION_RESULTS = {
  'agriguard-demo-brown-plant-hopper.jpg': { pest_type: '稻飞虱', confidence: 0.9432 },
  'agriguard-demo-corn-borer.jpg': { pest_type: '玉米螟', confidence: 0.9278 },
  'agriguard-demo-aphids.jpg': { pest_type: '蚜虫', confidence: 0.9185 },
  'agriguard-demo-yellow-rice-borer.jpg': { pest_type: '二化螟', confidence: 0.9064 },
  'agriguard-demo-rice-leaf-roller.jpg': { pest_type: '稻纵卷叶螟', confidence: 0.8891 },
}
const MOCK_RECOGNITION_HISTORY = [
  { image_id: 101, result_id: 201, pest_type: '稻飞虱', confidence: 0.9321, recommendation_needed: true, manual_review_required: false, model_version: 'yolov8n-pest-v1', recognition_time: '2026-06-09T10:30:08+08:00', status: 'completed', upload_time: '2026-06-09T10:30:00+08:00', field_id: 1, field_name: null, image_url: null },
  { image_id: 100, result_id: 200, pest_type: null, confidence: 0.31, recommendation_needed: false, manual_review_required: false, model_version: 'yolov8n-pest-v1', recognition_time: '2026-06-08T14:20:09+08:00', status: 'completed', upload_time: '2026-06-08T14:20:00+08:00', field_id: 2, field_name: null, image_url: null },
  { image_id: 99, result_id: 199, pest_type: '棉铃虫', confidence: 0.8812, recommendation_needed: true, manual_review_required: false, model_version: 'yolov8n-pest-v1', recognition_time: '2026-06-07T09:10:07+08:00', status: 'completed', upload_time: '2026-06-07T09:10:00+08:00', field_id: 2, field_name: null, image_url: null },
]

export function uploadRecognition(formData) {
  if (USE_MOCK) {
    const imageFileName = String(formData.get('image')?.name || '').toLowerCase()
    const demoResult = DEMO_RECOGNITION_RESULTS[imageFileName]
    const pest = demoResult?.pest_type || MOCK_PESTS[Math.floor(Math.random() * MOCK_PESTS.length)]
    const confidence = demoResult?.confidence || (0.72 + Math.random() * 0.26)
    const now = Date.now()
    const recognitionTime = new Date().toISOString()
    const record = {
      image_id: now,
      result_id: now + 1,
      pest_type: pest,
      confidence: Number(confidence.toFixed(4)),
      recommendation_needed: confidence >= 0.8,
      manual_review_required: confidence >= 0.5 && confidence < 0.8,
      model_version: demoResult ? 'yolov8n-pest-v1-demo' : 'yolov8n-pest-v1',
      recognition_time: recognitionTime,
      status: 'completed',
      upload_time: recognitionTime,
      field_id: Number(formData.get('field_id')) || null,
      field_name: null,
      image_url: null,
    }
    MOCK_RECOGNITION_HISTORY.unshift(record)
    return mock({
      image_id: record.image_id,
      result_id: record.result_id,
      pest_type: record.pest_type,
      confidence: record.confidence,
      recommendation_needed: record.recommendation_needed,
      manual_review_required: record.manual_review_required,
      model_version: record.model_version,
      recognition_time: record.recognition_time,
    }, 1800)
  }
  return http.post('/recognition', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 120000,
  })
}

export function getRecognitionHistory(params = {}) {
  if (USE_MOCK) {
    let items = [...MOCK_RECOGNITION_HISTORY]
    if (params.pest_type) items = items.filter(item => item.pest_type?.toLowerCase().includes(params.pest_type.toLowerCase()))
    if (params.status) items = items.filter(item => item.status === params.status)
    if (params.field_id) items = items.filter(item => item.field_id === Number(params.field_id))
    if (params.start_date) items = items.filter(item => new Date(item.upload_time) >= new Date(params.start_date))
    if (params.end_date) items = items.filter(item => new Date(item.upload_time) <= new Date(params.end_date))
    const page = params.page || 1
    const page_size = params.page_size || 20
    const total = items.length
    const sliced = items.slice((page - 1) * page_size, page * page_size)
    return mock({ items: sliced, page, page_size, total })
  }
  return http.get('/recognition', { params })
}

export function deleteRecognition(imageId) {
  if (USE_MOCK) {
    const idx = MOCK_RECOGNITION_HISTORY.findIndex(item => item.image_id === Number(imageId))
    if (idx === -1) return Promise.reject({ code: 'RECOGNITION_NOT_FOUND', message: '识别记录不存在', data: null })
    MOCK_RECOGNITION_HISTORY.splice(idx, 1)
    return mock(null, 200)
  }
  return http.delete(`/recognition/${imageId}`)
}

function applyTaskFilters(items, params) {
  let result = [...items]

  if (params.status) {
    const statusList = String(params.status).split(',').map(item => item.trim()).filter(Boolean)
    if (statusList.length) result = result.filter(task => statusList.includes(task.status))
  }

  if (params.worker_id != null && params.worker_id !== '') {
    const workerId = Number(params.worker_id)
    if (!Number.isNaN(workerId)) {
      result = result.filter(task => {
        const taskWorkerId = task.worker?.user_id ?? task.worker?.worker_id
        return taskWorkerId === workerId
      })
    }
  }

  if (params.field_id != null && params.field_id !== '') {
    const fieldId = Number(params.field_id)
    if (!Number.isNaN(fieldId)) result = result.filter(task => task.field?.field_id === fieldId)
  }

  if (params.pest_type) {
    const keyword = String(params.pest_type).trim().toLowerCase()
    if (keyword) result = result.filter(task => String(task.pest_type || '').toLowerCase().includes(keyword))
  }

  if (params.priority) result = result.filter(task => task.priority === params.priority)

  if (params.start_date) {
    const start = new Date(params.start_date)
    if (!Number.isNaN(start.getTime())) result = result.filter(task => new Date(task.create_time) >= start)
  }

  if (params.end_date) {
    const end = new Date(params.end_date)
    if (!Number.isNaN(end.getTime())) result = result.filter(task => new Date(task.create_time) <= end)
  }

  result.sort((a, b) => {
    const priorityA = a.priority === 'urgent' ? 0 : 1
    const priorityB = b.priority === 'urgent' ? 0 : 1
    if (priorityA !== priorityB) return priorityA - priorityB
    return new Date(b.create_time || 0) - new Date(a.create_time || 0)
  })

  return result
}

function paginateItems(items, params) {
  const page = Math.max(1, parseInt(params.page, 10) || 1)
  const pageSize = Math.min(100, Math.max(1, parseInt(params.page_size, 10) || 20))
  const total = items.length
  const offset = (page - 1) * pageSize
  const sliced = items.slice(offset, offset + pageSize)
  return { items: sliced, page, page_size: pageSize, total }
}

export function getTasks(params = {}) {
  if (TASKS_MOCK) {
    const filtered = applyTaskFilters(MOCK.tasks, params)
    return mock(paginateItems(filtered, params))
  }
  return http.get('/tasks', { params })
}

export function getTask(taskId) {
  if (TASKS_MOCK) {
    const task = MOCK.tasks.find(item => item.task_id === taskId)
    if (!task) return Promise.reject({ code: 'TASK_NOT_FOUND' })
    const treatment = MOCK.knowledge.find(item => item.pest_type === task.pest_type)
    return mock({ ...task, treatment: treatment || null })
  }
  return http.get(`/tasks/${taskId}`)
}

export function getWorkerTasks(params = {}) {
  if (TASKS_MOCK) {
    const currentUser = getCurrentUser()
    const workerId = currentUser?.user_id
    if (!workerId) return Promise.reject({ code: 'UNAUTHORIZED', message: '请先登录', data: null })

    let items = [...MOCK.tasks].filter(task => {
      const assignedWorkerId = task.worker?.user_id ?? task.worker?.worker_id
      return assignedWorkerId === workerId
    })

    items = applyTaskFilters(items, params)
    return mock(paginateItems(items, params))
  }
  return http.get('/tasks', { params })
}

export function getWorkerTask(taskId) {
  if (TASKS_MOCK) {
    const currentUser = getCurrentUser()
    const workerId = currentUser?.user_id
    if (!workerId) return Promise.reject({ code: 'UNAUTHORIZED', message: '请先登录', data: null })

    const task = MOCK.tasks.find(item => String(item.task_id) === String(taskId))
    if (!task) return Promise.reject({ code: 'TASK_NOT_FOUND', message: '任务不存在', data: null })

    const assignedWorkerId = task.worker?.user_id ?? task.worker?.worker_id
    if (assignedWorkerId !== workerId) {
      return Promise.reject({ code: 'FORBIDDEN', message: '当前账号无权查看该任务', data: null })
    }

    const treatment = MOCK.knowledge.find(item => item.pest_type === task.pest_type)
    return mock({ ...task, treatment: treatment || null })
  }
  return http.get(`/tasks/${taskId}`)
}

function buildMockTask(data) {
  const field = MOCK.fields.find(item => item.field_id === data.field_id)
  const worker = data.worker_id ? findAssignableMockWorkerByUserId(data.worker_id) : null
  return {
    task_id: Date.now(),
    field: { field_id: field?.field_id, field_name: field?.field_name },
    pest_type: data.pest_type,
    priority: data.priority,
    status: worker ? 'assigned' : 'pending',
    worker: worker ? { user_id: worker.user_id, name: worker.name } : null,
    create_time: new Date().toISOString(),
    pesticide_name: data.pesticide_name || '',
    treatment_requirement: data.treatment_requirement || '',
    deadline: data.deadline || null,
    note: data.note || '',
    version: 0,
  }
}

function syncMockWorkerStatus(workerId) {
  const worker = findMockWorkerByUserId(workerId)
  if (!worker) return
  if (worker.status === 'offline') return

  const hasOpenTasks = MOCK.tasks.some(task => {
    const assignedWorkerId = task.worker?.user_id ?? task.worker?.worker_id
    return assignedWorkerId === workerId && ['pending', 'assigned', 'confirmed', 'in_progress'].includes(task.status)
  })
  worker.status = hasOpenTasks ? 'busy' : 'idle'
}

function serializeMockTask(task) {
  return {
    task_id: task.task_id,
    field: task.field,
    pest_type: task.pest_type,
    priority: task.priority,
    status: task.status,
    worker: task.worker,
    create_time: task.create_time,
    pesticide_name: task.pesticide_name,
    treatment_requirement: task.treatment_requirement,
    deadline: task.deadline,
    note: task.note,
    version: task.version,
  }
}

export function createTask(data) {
  if (TASKS_MOCK) {
    if (data.worker_id && !findAssignableMockWorkerByUserId(data.worker_id)) {
      return Promise.reject({ code: 'VALIDATION_ERROR', message: 'worker_id must belong to an active worker' })
    }
    const task = buildMockTask(data)
    MOCK.tasks.unshift(task)
    syncMockWorkerStatus(task.worker?.user_id)
    return mock(serializeMockTask(task))
  }
  return http.post('/tasks', data, { headers: { 'Idempotency-Key': crypto.randomUUID() } })
}

export function createManagerTask(data) {
  if (TASKS_MOCK) {
    if (data.worker_id && !findAssignableMockWorkerByUserId(data.worker_id)) {
      return Promise.reject({ code: 'VALIDATION_ERROR', message: 'worker_id must belong to an active worker' })
    }
    const task = buildMockTask(data)
    MOCK.tasks.unshift(task)
    syncMockWorkerStatus(task.worker?.user_id)
    return mock(serializeMockTask(task))
  }
  return http.post('/tasks', data, { headers: { 'Idempotency-Key': crypto.randomUUID() } })
}

export function updateTaskStatus(taskId, data) {
  if (TASKS_MOCK) {
    const task = MOCK.tasks.find(item => item.task_id === taskId)
    if (!task) return Promise.reject({ code: 'TASK_NOT_FOUND' })
    const statusMap = { confirm: 'confirmed', reject: 'rejected', start: 'in_progress', complete: 'completed', cancel: 'cancelled', reassign: 'assigned' }
    task.status = statusMap[data.action] || task.status
    task.version = (task.version ?? 0) + 1
    if (data.action === 'reject') {
      task.reject_reason = data.note || ''
      task.note = data.note || task.note
    }
    if (data.action === 'reassign') {
      const worker = findAssignableMockWorkerByUserId(data.worker_id)
      if (!worker) return Promise.reject({ code: 'VALIDATION_ERROR', message: 'worker_id must belong to an active worker' })
      const previousWorkerId = task.worker?.user_id ?? task.worker?.worker_id
      task.worker = { user_id: worker.user_id, name: worker.name }
      syncMockWorkerStatus(previousWorkerId)
      syncMockWorkerStatus(worker.user_id)
    }
    if (data.action === 'cancel' || data.action === 'complete' || data.action === 'reject') {
      const workerId = task.worker?.user_id ?? task.worker?.worker_id
      syncMockWorkerStatus(workerId)
    }
    return mock({ task_id: taskId, status: task.status, version: task.version, worker: task.worker, updated_at: new Date().toISOString() })
  }
  return http.put(`/tasks/${taskId}/status`, data)
}

export function updateWorkerTaskStatus(taskId, status, note = '') {
  const body = { status }
  if (note) body.note = note
  return http.patch(`/tasks/${taskId}/status`, body)
}

export function getLogs(params = {}) {
  if (LOGS_MOCK) {
    const items = filterMockLogs(params)
    const page = params.page || 1
    const page_size = params.page_size || 20
    const total = items.length
    const sliced = items.slice((page - 1) * page_size, page * page_size)
    return mock({ items: sliced, page, page_size, total })
  }
  return http.get('/logs', { params })
}

export function exportLogs(params = {}) {
  const ext = params.format === 'pdf' ? 'pdf' : 'xlsx'
  if (LOGS_MOCK) {
    const currentUser = getCurrentMockAdminUser()
    const filteredItems = filterMockLogs(params)
    if (currentUser) {
      appendMockAuditRecord({
        record_type: 'operation',
        action_type: 'log_export',
        actor: currentUser,
        target: { type: 'log_export', id: null, label: `${ext} export` },
        summary: `${currentUser.name}导出作业日志 ${filteredItems.length} 条`,
        detail: {
          format: ext,
          item_count: filteredItems.length,
          filters: { ...params, format: ext },
        },
      })
    }
    const ts = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '').replace(/(\d{8})(\d{6})/, '$1_$2')
    const type = ext === 'pdf'
      ? 'application/pdf'
      : 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    const blob = new Blob([`AgriGuard mock export (${ext}) - ${JSON.stringify(params)}`], { type })
    return new Promise(resolve => setTimeout(() => resolve({
      data: blob,
      headers: { 'content-disposition': `attachment; filename="logs_${ts}.${ext}"` },
    }), 400))
  }
  const token = localStorage.getItem('access_token')
  return axios.get(`${http.defaults.baseURL}/logs/export`, {
    params,
    responseType: 'blob',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
}

export function getPrediction(fieldId, { days = 7 } = {}) {
  if (PREDICTION_MOCK) {
    const data = MOCK.predictions[fieldId] ?? { ...Object.values(MOCK.predictions)[0], field_id: fieldId, days }
    return mock({ ...data, days })
  }
  return http.get(`/prediction/${fieldId}`, { params: { days } })
}

export function getAdminUsers() {
  if (USE_MOCK) return mockAdminOk(MOCK_ADMIN_USERS.map(serializeMockAdminUser))
  return http.get('/admin/users/')
}

export function createAdminUser(data) {
  if (USE_MOCK) {
    if (findMockAdminUserByUsername(data.username)) {
      return mockAdminErr(400, 'username: 用户名已存在')
    }
    const user = {
      id: nextMockAdminUserId(),
      username: data.username,
      name: data.name || data.username,
      role: data.role,
      phone: data.phone || '',
      status: 'active',
    }
    MOCK_ADMIN_USERS.push(user)
    syncMockLoginUser(user, data.password)
    if (user.role === 'worker') ensureMockWorkerArchive(user)
    const currentUser = getCurrentMockAdminUser()
    if (currentUser) {
      appendMockAuditRecord({
        record_type: 'operation',
        action_type: 'account_change',
        actor: currentUser,
        target: { type: 'user', id: user.id, label: `${user.name}(${user.username})` },
        summary: `${currentUser.name}执行账号变更: create`,
        detail: {
          change_kind: 'create',
          target_user_id: user.id,
          target_username: user.username,
          role: user.role,
          status: user.status,
        },
      })
    }
    return mockAdminOk(serializeMockAdminUser(user), '用户创建成功')
  }
  return http.post('/admin/users/', data)
}

export function updateAdminUser(id, data) {
  if (USE_MOCK) {
    const user = findMockAdminUserById(id)
    if (!user) return mockAdminErr(404, '用户不存在')
    if (data.username && MOCK_ADMIN_USERS.some(item => item.username === data.username && item.id !== user.id)) {
      return mockAdminErr(400, 'username: 用户名已存在')
    }
    const previousRole = user.role
    user.username = data.username
    user.name = data.name
    user.phone = data.phone || ''
    user.role = data.role
    syncMockLoginUser(user, data.password)
    if (user.role === 'worker') ensureMockWorkerArchive(user)
    else if (previousRole === 'worker') removeMockWorkerArchive(user.id)
    const currentUser = getCurrentMockAdminUser()
    if (currentUser) {
      const changeKind = previousRole !== user.role ? 'role_change' : 'update'
      appendMockAuditRecord({
        record_type: 'operation',
        action_type: 'account_change',
        actor: currentUser,
        target: { type: 'user', id: user.id, label: `${user.name}(${user.username})` },
        summary: `${currentUser.name}执行账号变更: ${changeKind}`,
        detail: {
          change_kind: changeKind,
          target_user_id: user.id,
          target_username: user.username,
          previous_role: previousRole,
          target_role: user.role,
          status: user.status,
        },
      })
    }
    return mockAdminOk(serializeMockAdminUser(user), '用户更新成功')
  }
  return http.patch(`/admin/users/${id}/`, data)
}

export function disableAdminUser(id) {
  if (USE_MOCK) {
    const user = findMockAdminUserById(id)
    if (!user) return mockAdminErr(404, '用户不存在')
    user.status = 'disabled'
    if (MOCK.users[user.username]) MOCK.users[user.username].status = 'disabled'
    syncMockStoredCurrentUser(user)
    const currentUser = getCurrentMockAdminUser()
    if (currentUser) {
      appendMockAuditRecord({
        record_type: 'operation',
        action_type: 'account_change',
        actor: currentUser,
        target: { type: 'user', id: user.id, label: `${user.name}(${user.username})` },
        summary: `${currentUser.name}执行账号变更: disable`,
        detail: {
          change_kind: 'disable',
          target_user_id: user.id,
          target_username: user.username,
          status: user.status,
        },
      })
    }
    return mockAdminOk({ id: user.id, username: user.username, status: 'disabled' }, '用户已停用')
  }
  return http.patch(`/admin/users/${id}/disable/`)
}

export function enableAdminUser(id) {
  if (USE_MOCK) {
    const user = findMockAdminUserById(id)
    if (!user) return mockAdminErr(404, 'user not found')
    user.status = 'active'
    if (MOCK.users[user.username]) MOCK.users[user.username].status = 'active'
    syncMockLoginUser(user)
    if (user.role === 'worker') ensureMockWorkerArchive(user)
    const currentUser = getCurrentMockAdminUser()
    if (currentUser) {
      appendMockAuditRecord({
        record_type: 'operation',
        action_type: 'account_change',
        actor: currentUser,
        target: { type: 'user', id: user.id, label: `${user.name}(${user.username})` },
        summary: `${currentUser.name}鎵ц璐﹀彿鍙樻洿: enable`,
        detail: {
          change_kind: 'enable',
          target_user_id: user.id,
          target_username: user.username,
          status: user.status,
        },
      })
    }
    return mockAdminOk(serializeMockAdminUser(user), 'user enabled')
  }
  return http.patch(`/admin/users/${id}/enable/`)
}

export function updateMe(data) {
  if (USE_MOCK) {
    const currentUser = getCurrentUser()
    if (!currentUser?.user_id) return mockAdminErr(401, '请先登录')
    const user = findMockAdminUserById(currentUser.user_id)
    if (!user) return mockAdminErr(401, '请先登录')
    user.name = data.name
    user.phone = data.phone || ''
    syncMockLoginUser(user)
    if (user.role === 'worker') ensureMockWorkerArchive(user)
    return mock(serializeMockCurrentUser(user))
  }
  return http.patch('/auth/me', data)
}

export function updateMyPassword(data) {
  if (USE_MOCK) {
    const currentUser = getCurrentUser()
    if (!currentUser?.user_id) return mockAdminErr(401, '请先登录')
    const user = findMockAdminUserById(currentUser.user_id)
    const loginUser = user ? MOCK.users[user.username] : null
    if (!user || !loginUser) return mockAdminErr(401, '请先登录')
    if (loginUser.password !== data.current_password) {
      return mockAdminErr(400, 'current_password: 当前密码错误')
    }
    loginUser.password = data.new_password
    return mock(null)
  }
  return http.patch('/auth/me/password', data)
}

export function createWorkerAccount(workerId, data) {
  if (USE_MOCK) {
    const worker = findMockWorkerById(workerId)
    if (!worker) return mockAdminErr(404, '工人不存在')
    if (worker.user_id) return mockAdminErr(400, 'worker: 该工人已有关联账号')
    if (findMockAdminUserByUsername(data.username)) return mockAdminErr(400, 'username: 用户名已存在')

    const user = {
      id: nextMockAdminUserId(),
      username: data.username,
      name: worker.name,
      role: 'worker',
      phone: '',
      status: 'active',
    }
    MOCK_ADMIN_USERS.push(user)
    syncMockLoginUser(user, data.password)
    worker.user_id = user.id
    worker.username = user.username
    worker.name = user.name
    return mock(normalizeMockWorker(worker))
  }
  return http.post(`/workers/${workerId}/account/`, data)
}

export function getAuditRecords(params = {}) {
  if (USE_MOCK) {
    const filtered = filterMockAuditRecords(params)
    const page = Math.max(1, parseInt(params.page, 10) || 1)
    const pageSize = Math.min(100, Math.max(1, parseInt(params.page_size, 10) || 20))
    const total = filtered.length
    const start = (page - 1) * pageSize
    const items = filtered.slice(start, start + pageSize)
    return mock({ items, page, page_size: pageSize, total })
  }
  return http.get('/audit-records', { params })
}

export function exportAuditRecords(params = {}) {
  const ext = params.format === 'pdf' ? 'pdf' : 'xlsx'
  if (USE_MOCK) {
    const filteredItems = filterMockAuditRecords(params)
    const currentUser = getCurrentMockAdminUser()
    if (currentUser) {
      appendMockAuditRecord({
        record_type: 'operation',
        action_type: 'log_export',
        actor: currentUser,
        target: { type: 'audit_record_export', id: null, label: `${ext} export` },
        summary: `${currentUser.name}导出审计记录 ${filteredItems.length} 条`,
        detail: {
          format: ext,
          item_count: filteredItems.length,
          filters: { ...params, format: ext },
        },
      })
    }

    const ts = new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '').replace(/(\d{8})(\d{6})/, '$1_$2')
    const type = ext === 'pdf'
      ? 'application/pdf'
      : 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    const blob = new Blob([`AgriGuard mock audit records export (${ext}) - ${JSON.stringify(params)}`], { type })
    return new Promise(resolve => setTimeout(() => resolve({
      data: blob,
      headers: { 'content-disposition': `attachment; filename="audit_records_${ts}.${ext}"` },
    }), 400))
  }

  const token = localStorage.getItem('access_token')
  return axios.get(`${http.defaults.baseURL}/audit-records/export`, {
    params,
    responseType: 'blob',
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  })
}

export function getDashboardStats() {
  return http.get('/stats/dashboard')
}
