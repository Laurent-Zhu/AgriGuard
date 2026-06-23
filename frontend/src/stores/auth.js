import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

import { getMe, login as apiLogin, logout as apiLogout } from '../api/index.js'

function normalizeUserPayload(data, fallback = {}) {
  return {
    user_id: data.user_id ?? data.id ?? fallback.user_id ?? null,
    username: data.username ?? fallback.username ?? '',
    name: data.name ?? fallback.name ?? '',
    role: data.role ?? fallback.role ?? '',
    phone: data.phone ?? fallback.phone ?? '',
    status: data.status ?? fallback.status ?? 'active',
  }
}

export const useAuthStore = defineStore('auth', () => {
  const user = ref(JSON.parse(localStorage.getItem('user') || 'null'))
  const token = ref(localStorage.getItem('access_token') || '')
  const loading = ref(false)
  const error = ref('')
  const initialized = ref(false)

  const isLoggedIn = computed(() => !!token.value && !!user.value)
  const role = computed(() => user.value?.role || '')
  const isFarmer = computed(() => role.value === 'farmer')
  const isManager = computed(() => role.value === 'manager')
  const isWorker = computed(() => role.value === 'worker')

  function saveAuth(nextToken, nextUser) {
    token.value = nextToken || ''
    user.value = nextUser || null

    if (token.value) localStorage.setItem('access_token', token.value)
    else localStorage.removeItem('access_token')

    if (user.value) {
      localStorage.setItem('user_role', user.value.role)
      localStorage.setItem('user', JSON.stringify(user.value))
    } else {
      localStorage.removeItem('user_role')
      localStorage.removeItem('user')
    }
  }

  function clearAuth() {
    saveAuth('', null)
  }

  function updateCurrentUser(nextFields) {
    if (!user.value) return
    saveAuth(token.value, { ...user.value, ...nextFields })
  }

  async function login(username, password) {
    loading.value = true
    error.value = ''
    try {
      const res = await apiLogin(username, password)
      const nextUser = normalizeUserPayload(res.data.user || {}, {
        username,
        name: username,
      })
      saveAuth(res.data.access_token, nextUser)
      return user.value
    } catch (e) {
      error.value = e.message || '登录失败，请检查账号密码'
      throw e
    } finally {
      loading.value = false
    }
  }

  async function restoreSession() {
    if (!token.value) {
      initialized.value = true
      return null
    }

    try {
      const res = await getMe()
      saveAuth(token.value, normalizeUserPayload(res.data || {}, user.value || {}))
      initialized.value = true
      return user.value
    } catch (e) {
      clearAuth()
      initialized.value = true
      throw e
    }
  }

  async function logout() {
    const hadToken = !!token.value
    try {
      if (hadToken) await apiLogout()
      return { success: true, remoteError: null }
    } catch (e) {
      return { success: false, remoteError: e }
    } finally {
      clearAuth()
    }
  }

  return {
    user,
    token,
    loading,
    error,
    initialized,
    isLoggedIn,
    role,
    isFarmer,
    isManager,
    isWorker,
    login,
    restoreSession,
    updateCurrentUser,
    logout,
  }
})
