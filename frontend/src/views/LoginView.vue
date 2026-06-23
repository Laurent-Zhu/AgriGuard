<script setup>
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth.js'
import { roleHomePathMap } from '../router/index.js'

const router = useRouter()
const auth = useAuthStore()

const form = reactive({ username: '', password: '' })
const errorMsg = ref('')

const quickAccounts = [
  { label: '农户', username: 'farmer01', type: 'farmer' },
  { label: '管理员', username: 'manager01', type: 'manager' },
  { label: '现场工人', username: 'worker01', type: 'worker' },
]

async function handleLogin() {
  if (auth.loading) return
  if (!form.username || !form.password) {
    errorMsg.value = '请输入账号和密码'
    return
  }
  errorMsg.value = ''
  try {
    const user = await auth.login(form.username, form.password)
    const redirect = typeof router.currentRoute.value.query.redirect === 'string'
      ? router.currentRoute.value.query.redirect
      : ''
    router.push(redirect || roleHomePathMap[user.role] || '/')
  } catch (e) {
    errorMsg.value = e.message || '登录失败，请检查账号密码'
  }
}

function quickLogin(account) {
  if (auth.loading) return
  form.username = account.username
  form.password = '123456'
  handleLogin()
}
</script>

<template>
  <div class="login-page">
    <!-- Left hero panel -->
    <div class="login-hero">
      <div class="hero-content">
        <!-- Decorative background shapes -->
        <div class="hero-blob hero-blob-1"></div>
        <div class="hero-blob hero-blob-2"></div>

        <!-- Brand -->
        <div class="hero-brand">
          <div class="hero-brand-icon">
            <img src="/AgriGuard_icon.png" alt="AgriGuard" class="hero-brand-img" />
          </div>
          <div>
            <div class="hero-brand-name">AgriGuard</div>
            <div class="hero-brand-sub">智慧农业防治管理平台</div>
          </div>
        </div>

        <!-- Tagline -->
        <div class="hero-tagline">
          <h1 class="hero-heading">守护每一片<br /><span class="hero-accent">绿色田野</span></h1>
          <p class="hero-desc">AI 驱动的病虫害智能识别与防治调度系统，让现代农业管理更精准、更高效。</p>
        </div>

        <!-- Feature pills -->
        <div class="hero-pills">
          <div class="hero-pill">
            <el-icon><DataLine /></el-icon>风险预测分析
          </div>
          <div class="hero-pill">
            <el-icon><Camera /></el-icon>AI 虫害识别
          </div>
          <div class="hero-pill">
            <el-icon><List /></el-icon>任务调度看板
          </div>
        </div>
      </div>
    </div>

    <!-- Right login panel -->
    <div class="login-panel">
      <div class="login-card">
        <!-- Card header -->
        <div class="login-card-header">
          <div class="login-card-logo">
            <img src="/AgriGuard_icon.png" alt="AgriGuard" class="login-card-logo-img" />
          </div>
          <h2 class="login-card-title">账号登录</h2>
          <p class="login-card-desc">登录后开始管理您的农业防治任务</p>
        </div>

        <!-- Error alert -->
        <div v-if="errorMsg" class="login-error">
          <el-icon><WarningFilled /></el-icon>
          {{ errorMsg }}
        </div>

        <!-- Form -->
        <el-form @submit.prevent="handleLogin" class="login-form">
          <div class="form-field">
            <label class="form-label">账号</label>
            <el-input
              v-model="form.username"
              placeholder="请输入账号"
              size="large"
              prefix-icon="User"
              @keyup.enter="handleLogin"
            />
          </div>
          <div class="form-field">
            <label class="form-label">密码</label>
            <el-input
              v-model="form.password"
              type="password"
              placeholder="请输入密码"
              size="large"
              prefix-icon="Lock"
              show-password
              @keyup.enter="handleLogin"
            />
          </div>
          <button
            type="button"
            class="login-btn"
            :disabled="auth.loading"
            @click="handleLogin"
          >
            <span v-if="!auth.loading">登 录</span>
            <span v-else class="login-btn-loading">
              <el-icon class="is-loading"><Loading /></el-icon>
              登录中...
            </span>
          </button>
        </el-form>

        <!-- Quick login divider -->
        <div class="quick-login-divider">
          <span class="divider-line"></span>
          <span class="divider-text">演示快速登录</span>
          <span class="divider-line"></span>
        </div>

        <!-- Quick login buttons -->
        <div class="quick-login-row">
          <button
            v-for="acc in quickAccounts"
            :key="acc.username"
            class="quick-btn"
            :class="`quick-btn--${acc.type}`"
            :disabled="auth.loading"
            @click="quickLogin(acc)"
          >{{ acc.label }}</button>
        </div>
        <p class="quick-login-hint">演示密码均为 123456</p>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100dvh;
  display: flex;
}

/* ── Hero (left 55%) ──────────────────────────────── */
.login-hero {
  flex: 0 0 55%;
  background: linear-gradient(148deg, #0c3319 0%, #1B5E35 48%, #2a7048 100%);
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.hero-blob {
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
}
.hero-blob-1 {
  width: 560px;
  height: 560px;
  background: radial-gradient(circle, rgba(34,197,94,0.09) 0%, transparent 68%);
  top: -130px;
  right: -110px;
}
.hero-blob-2 {
  width: 400px;
  height: 400px;
  background: radial-gradient(circle, rgba(245,158,11,0.07) 0%, transparent 68%);
  bottom: -100px;
  left: -80px;
}

.hero-content {
  position: relative;
  z-index: 1;
  padding: 48px;
  max-width: 500px;
  width: 100%;
}

.hero-brand {
  display: flex;
  align-items: center;
  gap: 14px;
  margin-bottom: 64px;
  animation: heroIn 0.65s 0.05s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.hero-brand-icon {
  width: 52px;
  height: 52px;
  background: #fff;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.18);
  flex-shrink: 0;
}
.hero-brand-img {
  width: 40px;
  height: 40px;
  object-fit: contain;
}
.hero-brand-name {
  color: #fff;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: 0.3px;
  line-height: 1.2;
}
.hero-brand-sub {
  color: rgba(255,255,255,0.45);
  font-size: 12.5px;
  margin-top: 3px;
  letter-spacing: 0.2px;
}

.hero-tagline {
  animation: heroIn 0.65s 0.18s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.hero-heading {
  color: #fff;
  font-size: 52px;
  font-weight: 700;
  line-height: 1.18;
  margin: 0 0 22px;
  letter-spacing: -1px;
}
.hero-accent {
  color: #4ADE80;
}
.hero-desc {
  color: rgba(255,255,255,0.58);
  font-size: 15px;
  line-height: 1.85;
  margin: 0 0 52px;
  max-width: 360px;
}

.hero-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  animation: heroIn 0.65s 0.32s cubic-bezier(0.16, 1, 0.3, 1) both;
}
.hero-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  background: rgba(255,255,255,0.08);
  border: 1px solid rgba(255,255,255,0.13);
  color: rgba(255,255,255,0.80);
  font-size: 13px;
  font-weight: 500;
  padding: 8px 16px;
  border-radius: 99px;
  backdrop-filter: blur(6px);
  transition: background 0.2s, border-color 0.2s;
}
.hero-pill:hover {
  background: rgba(255,255,255,0.13);
  border-color: rgba(255,255,255,0.22);
}

/* ── Login panel (right 45%) ─────────────────────── */
.login-panel {
  flex: 1;
  background: #F3F8F5;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px 32px;
}

.login-card {
  width: 100%;
  max-width: 400px;
  background: #fff;
  border-radius: 16px;
  border: 1px solid #E3E8E5;
  box-shadow:
    0 1px 2px rgba(27,94,53,0.04),
    0 4px 16px rgba(27,94,53,0.07),
    0 12px 40px rgba(27,94,53,0.06);
  padding: 36px 36px 32px;
  animation: cardIn 0.55s 0.08s cubic-bezier(0.16, 1, 0.3, 1) both;
}

.login-card-header {
  text-align: center;
  margin-bottom: 28px;
}

.login-card-logo {
  width: 52px;
  height: 52px;
  background: #F0F7F3;
  border-radius: 12px;
  border: 1px solid rgba(27,94,53,0.14);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
  overflow: hidden;
  box-shadow: 0 2px 8px rgba(27,94,53,0.10);
}
.login-card-logo-img {
  width: 40px;
  height: 40px;
  object-fit: contain;
}

.login-card-title {
  font-size: 22px;
  font-weight: 700;
  color: #0F1F14;
  margin: 0 0 6px;
  letter-spacing: -0.4px;
}
.login-card-desc {
  font-size: 13px;
  color: #9CA3AF;
  margin: 0;
  line-height: 1.5;
}

.login-error {
  background: #FEF2F2;
  border: 1px solid #FECACA;
  border-radius: 8px;
  color: #B91C1C;
  font-size: 13px;
  padding: 10px 14px;
  margin-bottom: 20px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.login-form { display: flex; flex-direction: column; gap: 16px; }

.form-field { display: flex; flex-direction: column; gap: 6px; }
.form-label {
  font-size: 13px;
  font-weight: 500;
  color: #374151;
}

.login-btn {
  margin-top: 8px;
  width: 100%;
  height: 46px;
  background: linear-gradient(135deg, #1B5E35 0%, #2E7D52 100%);
  color: #fff;
  border: none;
  border-radius: 8px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.2s, transform 0.15s, box-shadow 0.2s;
  letter-spacing: 2px;
  font-family: inherit;
  box-shadow: 0 2px 8px rgba(27,94,53,0.30);
}
.login-btn:hover:not(:disabled) {
  opacity: 0.93;
  transform: translateY(-1px);
  box-shadow: 0 4px 16px rgba(27,94,53,0.35);
}
.login-btn:active:not(:disabled) {
  transform: translateY(1px) scale(0.99);
  opacity: 0.88;
  box-shadow: 0 1px 4px rgba(27,94,53,0.20);
}
.login-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
  box-shadow: none;
}
.login-btn-loading {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.quick-login-divider {
  display: flex;
  align-items: center;
  gap: 12px;
  margin: 28px 0 14px;
}
.divider-line {
  flex: 1;
  height: 1px;
  background: #EAECEE;
}
.divider-text {
  font-size: 12px;
  color: #AAAFB5;
  white-space: nowrap;
  font-weight: 500;
}

.quick-login-row {
  display: flex;
  gap: 8px;
}
.quick-btn {
  flex: 1;
  height: 38px;
  border-radius: 8px;
  border: 1px solid #E5E7EB;
  background: #F9FAFB;
  font-size: 13px;
  font-weight: 500;
  color: #374151;
  cursor: pointer;
  transition: all 0.15s;
  font-family: inherit;
}
.quick-btn:hover:not(:disabled) {
  border-color: #1B5E35;
  color: #1B5E35;
  background: #EAF4EC;
}
.quick-btn:active:not(:disabled) {
  transform: scale(0.97);
}
.quick-btn--manager:hover:not(:disabled) {
  border-color: #D97706;
  color: #92400E;
  background: #FFFBEB;
}
.quick-btn--worker:hover:not(:disabled) {
  border-color: #3B82F6;
  color: #1D4ED8;
  background: #EFF6FF;
}
.quick-btn:disabled { opacity: 0.5; cursor: not-allowed; }

.quick-login-hint {
  text-align: center;
  font-size: 12px;
  color: #C0C4CC;
  margin: 10px 0 0;
}

/* ── Animations ──────────────────────────────────── */
@keyframes heroIn {
  from { opacity: 0; transform: translateY(20px); }
  to   { opacity: 1; transform: translateY(0); }
}
@keyframes cardIn {
  from { opacity: 0; transform: translateY(16px); }
  to   { opacity: 1; transform: translateY(0); }
}

@media (prefers-reduced-motion: reduce) {
  .hero-brand,
  .hero-tagline,
  .hero-pills,
  .login-card { animation: none; }
}

/* ── Responsive ──────────────────────────────────── */
@media (max-width: 768px) {
  .login-page { flex-direction: column; }
  .login-hero {
    flex: none;
    min-height: 240px;
  }
  .hero-content { padding: 32px 24px; }
  .hero-brand { margin-bottom: 20px; }
  .hero-heading { font-size: 30px; letter-spacing: -0.5px; }
  .hero-desc { display: none; }
  .hero-pills { display: none; }
  .login-panel { padding: 24px 16px; }
  .login-card { padding: 28px 24px; border-radius: 12px; }
}
</style>
