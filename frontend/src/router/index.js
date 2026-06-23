import { createRouter, createWebHistory } from 'vue-router'

import { useAuthStore } from '../stores/auth.js'

export const roleHomePathMap = {
  farmer: '/farmer/recognition',
  manager: '/manager/dashboard',
  worker: '/worker/tasks',
}

const accountSettingsView = () => import('../views/AccountSettingsView.vue')

const routes = [
  { path: '/', redirect: '/login' },
  { path: '/login', name: 'Login', component: () => import('../views/LoginView.vue'), meta: { public: true, label: '登录' } },
  {
    path: '/farmer',
    component: () => import('../layouts/MainLayout.vue'),
    meta: { role: 'farmer' },
    children: [
      { path: '', redirect: '/farmer/recognition' },
      { path: 'recognition', name: 'FarmerRecognition', component: () => import('../views/farmer/RecognitionView.vue'), meta: { label: '虫害识别' } },
      { path: 'history', name: 'FarmerHistory', component: () => import('../views/farmer/HistoryView.vue'), meta: { label: '识别历史' } },
      { path: 'history/:image_id', name: 'FarmerHistoryDetail', component: () => import('../views/farmer/HistoryDetailView.vue'), meta: { label: '历史详情' } },
      { path: 'settings', name: 'FarmerSettings', component: accountSettingsView, meta: { label: '账号设置' } },
    ],
  },
  {
    path: '/manager',
    component: () => import('../layouts/MainLayout.vue'),
    meta: { role: 'manager' },
    children: [
      { path: '', redirect: '/manager/dashboard' },
      { path: 'dashboard', name: 'ManagerDashboard', component: () => import('../views/manager/DashboardView.vue'), meta: { label: '总览' } },
      { path: 'tasks', name: 'ManagerTasks', component: () => import('../views/manager/TaskBoardView.vue'), meta: { label: '任务看板' } },
      { path: 'tasks/create', name: 'TaskCreate', component: () => import('../views/manager/TaskCreateView.vue'), meta: { label: '创建任务' } },
      { path: 'tasks/:id', name: 'TaskDetail', component: () => import('../views/manager/TaskDetailView.vue'), meta: { label: '任务详情' } },
      { path: 'logs', name: 'ManagerLogs', component: () => import('../views/manager/LogsView.vue'), meta: { label: '作业日志' } },
      { path: 'audit-records', name: 'ManagerAuditRecords', component: () => import('../views/manager/AuditRecordsView.vue'), meta: { label: '操作记录' } },
      { path: 'prediction', name: 'ManagerPrediction', component: () => import('../views/manager/PredictionView.vue'), meta: { label: '风险预测' } },
      { path: 'data/fields', name: 'ManagerFields', component: () => import('../views/manager/data/FieldsView.vue'), meta: { label: '地块管理' } },
      { path: 'data/workers', name: 'ManagerWorkers', component: () => import('../views/manager/data/WorkersView.vue'), meta: { label: '工人档案' } },
      { path: 'data/knowledge', name: 'ManagerKnowledge', component: () => import('../views/manager/data/KnowledgeView.vue'), meta: { label: '防治知识库' } },
      { path: 'data/users', name: 'ManagerUsers', component: () => import('../views/manager/data/UsersView.vue'), meta: { label: '用户管理' } },
      { path: 'settings', name: 'ManagerSettings', component: accountSettingsView, meta: { label: '账号设置' } },
    ],
  },
  {
    path: '/worker',
    component: () => import('../layouts/MainLayout.vue'),
    meta: { role: 'worker' },
    children: [
      { path: '', redirect: '/worker/tasks' },
      { path: 'tasks', name: 'WorkerTasks', component: () => import('../views/worker/TaskListView.vue'), meta: { label: '我的任务' } },
      { path: 'tasks/:id', name: 'WorkerTaskDetail', component: () => import('../views/worker/TaskDetailView.vue'), meta: { label: '任务详情' } },
      { path: 'settings', name: 'WorkerSettings', component: accountSettingsView, meta: { label: '账号设置' } },
    ],
  },
  { path: '/:pathMatch(.*)*', redirect: '/login' },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async to => {
  const auth = useAuthStore()

  if (auth.token && !auth.initialized) {
    try {
      await auth.restoreSession()
    } catch {
      return { path: '/login', query: to.path === '/login' ? {} : { redirect: to.fullPath } }
    }
  }

  if (to.meta.public) {
    if (auth.isLoggedIn) return roleHomePathMap[auth.role] || '/'
    return true
  }

  if (!auth.token) return { path: '/login', query: { redirect: to.fullPath } }

  if (!auth.user) {
    try {
      await auth.restoreSession()
    } catch {
      return { path: '/login', query: { redirect: to.fullPath } }
    }
  }

  if (to.meta.role && to.meta.role !== auth.role) {
    return roleHomePathMap[auth.role] || '/login'
  }

  return true
})

export default router
