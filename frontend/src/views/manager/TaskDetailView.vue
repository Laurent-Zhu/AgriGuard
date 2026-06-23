<script setup>
import { computed, ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getTask, updateTaskStatus, getWorkers } from '../../api/index.js'
import { ElMessage } from 'element-plus'
import { pestZhName } from '../../utils/pestNames.js'

const route = useRoute()
const router = useRouter()
const task = ref(null)
const workers = ref([])
const loading = ref(false)
const reassignWorker = ref(null)
const showReassign = ref(false)
const showCancelDialog = ref(false)
const cancelReason = ref('')
const cancelLoading = ref(false)

const rejectedWorkerId = computed(() => task.value?.worker?.user_id)
const isFirstAssignment = computed(() => !task.value?.worker)
const assignmentActionText = computed(() => isFirstAssignment.value ? '分配' : '重新分配')
const assignmentDialogTitle = computed(() => `${assignmentActionText.value}工人`)
const emptyWorkerDescription = computed(() => `暂无可${assignmentActionText.value}的工人`)
const rejectionReason = computed(() => {
  if (!task.value || task.value.status !== 'rejected') return ''
  return task.value.reject_reason || task.value.note || ''
})
const availableReassignWorkers = computed(() => {
  const blockedUserId = rejectedWorkerId.value
  return workers.value.filter(worker => isAssignableWorker(worker) && worker.user_id !== blockedUserId)
})

function isAssignableWorker(worker) {
  return Boolean(
    worker?.user_id &&
    (worker.role == null || worker.role === '' || worker.role === 'worker') &&
    (worker.profile_status == null || worker.profile_status === 'active') &&
    (worker.status !== 'disabled') &&
    worker.is_active !== false,
  )
}

onMounted(async () => {
  const [t, w] = await Promise.all([getTask(Number(route.params.id)), getWorkers()])
  task.value = t.data
  workers.value = (w.data?.items || []).filter(isAssignableWorker)
})

async function doCancelConfirm() {
  cancelLoading.value = true
  try {
    await updateTaskStatus(task.value.task_id, { action: 'cancel', note: cancelReason.value, version: task.value.version ?? 0 })
    ElMessage.success('任务已取消')
    showCancelDialog.value = false
    cancelReason.value = ''
    const res = await getTask(task.value.task_id)
    task.value = res.data
  } catch (e) {
    ElMessage.error(e.message || '操作失败')
  } finally {
    cancelLoading.value = false
  }
}

async function doReassign() {
  if (!reassignWorker.value) { ElMessage.warning('请选择工人'); return }
  const actionText = assignmentActionText.value
  loading.value = true
  try {
    await updateTaskStatus(task.value.task_id, {
      action: 'reassign',
      worker_id: reassignWorker.value,
      version: task.value.version ?? 0,
    })
    ElMessage.success(`${actionText}成功`)
    showReassign.value = false
    reassignWorker.value = null
    const res = await getTask(task.value.task_id)
    task.value = res.data
  } catch (e) {
    ElMessage.error(e.message || '操作失败')
  } finally {
    loading.value = false }
}

const statusMap = {
  pending:    { label: '待分配', type: 'info', color: '#86909c' },
  assigned:   { label: '已分配', type: 'warning', color: '#faad14' },
  confirmed:  { label: '已确认', type: '', color: '#1677ff' },
  in_progress:{ label: '进行中', type: '', color: '#722ed1' },
  completed:  { label: '已完成', type: 'success', color: '#52c41a' },
  rejected:   { label: '已拒绝', type: 'danger', color: '#f5222d' },
  cancelled:  { label: '已取消', type: 'info', color: '#c0c4cc' },
}

function formatDate(value) {
  if (!value) return '未设置'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString('zh-CN')
}

function openReassignDialog() {
  reassignWorker.value = null
  showReassign.value = true
}
</script>

<template>
  <div style="max-width:800px;">
    <div style="display:flex;align-items:center;gap:12px;margin-bottom:20px;">
      <el-button @click="router.back()" circle size="small"><el-icon><ArrowLeft /></el-icon></el-button>
      <h2 style="margin:0;font-size:20px;font-weight:600;">任务详情</h2>
    </div>

    <el-skeleton v-if="!task" :rows="8" animated />

    <template v-else>
      <!-- Status bar -->
      <el-card style="margin-bottom:16px;">
        <div style="display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:12px;">
          <div style="display:flex;align-items:center;gap:16px;">
            <div>
              <span style="font-size:13px;color:#86909c;">任务编号</span>
              <div style="font-size:20px;font-weight:700;color:#1d2129;">#{{ task.task_id }}</div>
            </div>
            <el-divider direction="vertical" style="height:40px;" />
            <div>
              <span style="font-size:13px;color:#86909c;">当前状态</span>
              <div style="margin-top:4px;">
                <el-tag :type="statusMap[task.status]?.type" size="large">
                  {{ statusMap[task.status]?.label }}
                </el-tag>
              </div>
            </div>
            <el-divider direction="vertical" style="height:40px;" />
            <div>
              <span style="font-size:13px;color:#86909c;">优先级</span>
              <div style="margin-top:4px;">
                <el-tag :type="task.priority === 'urgent' ? 'danger' : 'info'" size="large">
                  {{ task.priority === 'urgent' ? '紧急' : '普通' }}
                </el-tag>
              </div>
            </div>
          </div>

          <!-- Actions -->
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <el-button
              v-if="['pending', 'assigned', 'confirmed', 'in_progress'].includes(task.status)"
              type="danger"
              plain
              size="small"
              @click="showCancelDialog = true"
            >取消任务</el-button>
            <el-button
              v-if="['pending', 'rejected', 'cancelled'].includes(task.status) || !task.worker"
              type="primary"
              size="small"
              @click="openReassignDialog"
            >{{ assignmentActionText }}</el-button>
          </div>
        </div>
      </el-card>

      <el-alert
        v-if="task.status === 'rejected'"
        :title="`拒绝原因：${rejectionReason || '未填写'}`"
        type="error"
        :closable="false"
        show-icon
        style="margin-bottom:16px;"
      />

      <el-row :gutter="16">
        <el-col :span="14">
          <el-card>
            <template #header><span style="font-weight:600;">任务信息</span></template>
            <el-descriptions :column="1" border size="small">
              <el-descriptions-item label="虫害类型">
                <el-tag type="danger">{{ pestZhName(task.pest_type) }}</el-tag>
              </el-descriptions-item>
              <el-descriptions-item label="关联地块">{{ task.field?.field_name }}</el-descriptions-item>
              <el-descriptions-item label="执行工人">{{ task.worker?.name || '待分配' }}</el-descriptions-item>
              <el-descriptions-item v-if="task.status === 'rejected'" label="拒绝原因">
                <span style="color:#f5222d;">{{ rejectionReason || '未填写' }}</span>
              </el-descriptions-item>
              <el-descriptions-item label="创建时间">{{ formatDate(task.create_time) }}</el-descriptions-item>
              <el-descriptions-item label="指定药剂">{{ task.pesticide_name || '未指定' }}</el-descriptions-item>
              <el-descriptions-item label="防治要求">{{ task.treatment_requirement || '暂无' }}</el-descriptions-item>
              <el-descriptions-item label="截止时间">{{ formatDate(task.deadline) }}</el-descriptions-item>
              <el-descriptions-item label="备注">{{ task.note || '-' }}</el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>

        <el-col :span="10">
          <el-card v-if="task.treatment">
            <template #header><span style="font-weight:600;">防治建议</span></template>
            <el-descriptions :column="1" size="small">
              <el-descriptions-item label="推荐药剂">{{ task.treatment.recommended_drug }}</el-descriptions-item>
              <el-descriptions-item label="使用剂量">{{ task.treatment.dosage }}</el-descriptions-item>
              <el-descriptions-item label="安全提示">
                <span style="color:#fa8c16;">{{ task.treatment.safety_tips }}</span>
              </el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>
      </el-row>

      <!-- Status flow -->
      <el-card style="margin-top:16px;">
        <template #header><span style="font-weight:600;">状态流转</span></template>
        <el-steps :active="['pending','assigned','confirmed','in_progress','completed'].indexOf(task.status)" finish-status="success">
          <el-step title="待分配" />
          <el-step title="已分配" />
          <el-step title="已确认" />
          <el-step title="进行中" />
          <el-step title="已完成" />
        </el-steps>
      </el-card>
    </template>

    <!-- Cancel task dialog -->
    <el-dialog v-model="showCancelDialog" title="取消任务" width="420px" :close-on-click-modal="false">
      <el-alert
        title="确认取消此任务？此操作不可撤销"
        type="warning"
        :closable="false"
        show-icon
        style="margin-bottom:16px;"
      />
      <el-form>
        <el-form-item label="取消原因" label-width="80px">
          <el-input
            v-model="cancelReason"
            type="textarea"
            :rows="3"
            placeholder="请输入取消原因（选填，最多 500 字）"
            maxlength="500"
            show-word-limit
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCancelDialog = false; cancelReason = ''">返回</el-button>
        <el-button type="danger" :loading="cancelLoading" @click="doCancelConfirm">确认取消</el-button>
      </template>
    </el-dialog>

    <!-- Reassign dialog -->
    <el-dialog v-model="showReassign" :title="assignmentDialogTitle" width="400px">
      <el-alert
        v-if="task?.status === 'rejected'"
        :title="`原工人拒绝原因：${rejectionReason || '未填写'}`"
        type="warning"
        :closable="false"
        show-icon
        style="margin-bottom:12px;"
      />
      <el-select v-model="reassignWorker" placeholder="请选择工人" style="width:100%;">
        <el-option v-for="w in availableReassignWorkers" :key="w.user_id" :label="w.name" :value="w.user_id">
          <span>{{ w.name }}</span>
          <el-tag :type="w.status === 'idle' ? 'success' : 'warning'" size="small" style="margin-left:8px;">{{ w.status === 'idle' ? '空闲' : '忙碌' }}</el-tag>
        </el-option>
      </el-select>
      <el-empty v-if="availableReassignWorkers.length === 0" :description="emptyWorkerDescription" :image-size="72" />
      <template #footer>
        <el-button @click="showReassign = false">取消</el-button>
        <el-button type="primary" :loading="loading" :disabled="availableReassignWorkers.length === 0" @click="doReassign">确认分配</el-button>
      </template>
    </el-dialog>
  </div>
</template>
