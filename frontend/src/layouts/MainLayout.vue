<script setup>
import { computed } from 'vue'
import { ElMessage } from 'element-plus'
import { useRoute, useRouter } from 'vue-router'

import { useAuthStore } from '../stores/auth.js'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const menus = computed(() => {
  if (auth.isManager) {
    return [
      { path: '/manager/dashboard', label: '总览', icon: 'Odometer' },
      { path: '/manager/tasks', label: '任务看板', icon: 'Calendar' },
      { path: '/manager/logs', label: '作业日志', icon: 'Document' },
      { path: '/manager/audit-records', label: '操作记录', icon: 'Tickets' },
      { path: '/manager/prediction', label: '风险预测', icon: 'DataLine' },
      { type: 'group', label: '基础数据' },
      { path: '/manager/data/fields', label: '地块管理', icon: 'Location' },
      { path: '/manager/data/workers', label: '工人档案', icon: 'User' },
      { path: '/manager/data/knowledge', label: '防治知识库', icon: 'Collection' },
      { path: '/manager/data/users', label: '用户管理', icon: 'UserFilled' },
    ]
  }

  if (auth.isFarmer) {
    return [
      { path: '/farmer/recognition', label: '虫害识别', icon: 'Search' },
      { path: '/farmer/history', label: '识别历史', icon: 'Clock' },
    ]
  }

  if (auth.isWorker) {
    return [
      { path: '/worker/tasks', label: '我的任务', icon: 'List' },
    ]
  }

  return []
})

const activeMenu = computed(() => route.path)

const roleLabel = computed(() => {
  if (auth.isManager) return { text: '管理员', color: '#F59E0B', bg: 'rgba(245, 158, 11, 0.15)' }
  if (auth.isFarmer) return { text: '农户', color: '#22C55E', bg: 'rgba(34, 197, 94, 0.15)' }
  return { text: '工人', color: '#60A5FA', bg: 'rgba(96, 165, 250, 0.15)' }
})

const settingsPath = computed(() => {
  if (auth.isManager) return '/manager/settings'
  if (auth.isFarmer) return '/farmer/settings'
  if (auth.isWorker) return '/worker/settings'
  return '/login'
})

function handleGoToSettings() {
  if (route.path !== settingsPath.value) router.push(settingsPath.value)
}

async function handleLogout() {
  const result = await auth.logout()
  if (!result.success && result.remoteError) {
    ElMessage.warning(result.remoteError.message || '登出接口调用失败，已清除本地登录状态')
  }
  router.push('/login')
}
</script>

<template>
  <el-container style="height: 100dvh;">
    <el-aside width="220px" class="ag-sidebar">
      <div class="ag-sidebar-logo">
        <div class="ag-logo-icon">
          <img src="/AgriGuard_icon.png" alt="AgriGuard" class="ag-logo-img" />
        </div>
        <div>
          <div class="ag-logo-name">AgriGuard</div>
          <div class="ag-logo-sub">智慧农业防治平台</div>
        </div>
      </div>

      <el-menu
        :default-active="activeMenu"
        background-color="transparent"
        text-color="rgba(255,255,255,0.68)"
        active-text-color="#ffffff"
        router
        class="ag-nav-menu"
      >
        <template v-for="item in menus" :key="item.path || item.label">
          <div v-if="item.type === 'group'" class="ag-menu-group">{{ item.label }}</div>
          <el-menu-item v-else :index="item.path" class="ag-menu-item">
            <el-icon><component :is="item.icon" /></el-icon>
            <span>{{ item.label }}</span>
          </el-menu-item>
        </template>
      </el-menu>

      <div class="ag-sidebar-footer">
        <div class="ag-user-chip">
          <div class="ag-user-avatar">{{ auth.user?.name?.[0] || 'U' }}</div>
          <div class="ag-user-info">
            <div class="ag-user-name">{{ auth.user?.name }}</div>
            <div class="ag-user-role" :style="{ color: roleLabel.color }">{{ roleLabel.text }}</div>
          </div>
        </div>
        <el-button link class="ag-logout-btn" @click="handleLogout">
          <el-icon><SwitchButton /></el-icon>
        </el-button>
      </div>
    </el-aside>

    <el-container direction="vertical">
      <el-header class="ag-header">
        <el-breadcrumb separator="/">
          <el-breadcrumb-item><span class="ag-breadcrumb-root">AgriGuard</span></el-breadcrumb-item>
          <el-breadcrumb-item>{{ route.meta.label || route.name }}</el-breadcrumb-item>
        </el-breadcrumb>

        <div class="ag-header-right">
          <el-button link class="ag-settings-btn" @click="handleGoToSettings">账号设置</el-button>
          <div class="ag-role-badge" :style="{ color: roleLabel.color, background: roleLabel.bg }">
            {{ roleLabel.text }}
          </div>
          <div class="ag-header-user">{{ auth.user?.name }}</div>
        </div>
      </el-header>

      <el-main class="ag-main">
        <RouterView />
      </el-main>
    </el-container>
  </el-container>
</template>

<style scoped>
.ag-sidebar {
  background: linear-gradient(180deg, #1b5e35 0%, #154d2b 100%);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  border-right: none;
  box-shadow: 2px 0 16px rgba(15, 61, 33, 0.28);
}

.ag-sidebar-logo {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 20px 18px 18px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  flex-shrink: 0;
}

.ag-logo-icon {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: #ffffff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  overflow: hidden;
}

.ag-logo-img {
  width: 30px;
  height: 30px;
  object-fit: contain;
}

.ag-logo-name {
  color: #fff;
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0.5px;
  line-height: 1.2;
}

.ag-logo-sub {
  color: rgba(255, 255, 255, 0.45);
  font-size: 11px;
  margin-top: 2px;
  letter-spacing: 0.3px;
}

.ag-nav-menu {
  border: none !important;
  flex: 1;
  padding: 8px 0;
  overflow-y: auto;
}

.ag-menu-group {
  padding: 16px 18px 6px;
  font-size: 11px;
  font-weight: 600;
  color: rgba(255, 255, 255, 0.3);
  text-transform: uppercase;
  letter-spacing: 0.8px;
}

.ag-menu-item {
  margin: 2px 8px;
  border-radius: 8px !important;
  height: 42px !important;
  line-height: 42px !important;
}

.ag-menu-item:hover {
  background: rgba(255, 255, 255, 0.08) !important;
  color: rgba(255, 255, 255, 0.9) !important;
}

:deep(.el-menu-item.is-active) {
  background: rgba(34, 197, 94, 0.18) !important;
  color: #ffffff !important;
  font-weight: 600;
}

:deep(.el-menu-item.is-active::before) {
  content: '';
  position: absolute;
  left: -8px;
  top: 50%;
  transform: translateY(-50%);
  width: 3px;
  height: 20px;
  background: #22c55e;
  border-radius: 0 3px 3px 0;
}

.ag-sidebar-footer {
  flex-shrink: 0;
  padding: 14px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
  display: flex;
  align-items: center;
  gap: 8px;
}

.ag-user-chip {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: 1;
  min-width: 0;
}

.ag-user-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: rgba(34, 197, 94, 0.2);
  border: 1px solid rgba(34, 197, 94, 0.4);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #22c55e;
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
}

.ag-user-info {
  min-width: 0;
}

.ag-user-name {
  color: rgba(255, 255, 255, 0.9);
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ag-user-role {
  font-size: 11px;
  margin-top: 1px;
}

.ag-logout-btn {
  color: rgba(255, 255, 255, 0.4) !important;
  flex-shrink: 0;
  padding: 6px !important;
}

.ag-logout-btn:hover {
  color: rgba(255, 255, 255, 0.8) !important;
}

.ag-header {
  background: #fff;
  border-bottom: 1px solid #f3f4f6;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 28px;
  height: 56px !important;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
  flex-shrink: 0;
}

.ag-breadcrumb-root {
  color: #9ca3af;
}

.ag-header-right {
  display: flex;
  align-items: center;
  gap: 14px;
}

.ag-settings-btn {
  color: #1b5e35 !important;
  font-weight: 600;
}

.ag-role-badge {
  font-size: 12px;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 20px;
  letter-spacing: 0.3px;
}

.ag-header-user {
  font-size: 14px;
  font-weight: 500;
  color: #111827;
}

.ag-main {
  background: #f0f7f3;
  overflow-y: auto;
  padding: 24px 28px;
}
</style>
