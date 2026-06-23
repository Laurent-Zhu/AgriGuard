<script setup>
import { ref, onMounted, reactive } from 'vue'
import { getFields, createField, updateField, disableField, enableField } from '../../../api/index.js'
import { ElMessage, ElMessageBox } from 'element-plus'
import { CROP_TYPES } from '../../../utils/cropTypes.js'

const fields = ref([])
const loading = ref(false)
const showDialog = ref(false)
const isEdit = ref(false)
const formRef = ref(null)

const statusMap = {
  active: { label: '正常', type: 'success' },
  disabled: { label: '已停用', type: 'info' },
}

const defaultForm = () => ({ field_id: null, field_name: '', crop_type: '', location: '', area_mu: null })
const form = reactive(defaultForm())

const rules = {
  field_name: [{ required: true, message: '请填写地块名称' }],
  crop_type:  [{ required: true, message: '请填写作物类型' }],
  location:   [{ required: true, message: '请填写位置信息' }],
  area_mu:    [{ required: true, message: '请填写面积' }],
}

const commonCrops = CROP_TYPES

onMounted(load)

async function load() {
  loading.value = true
  try {
    const res = await getFields({ status: 'all' })
    fields.value = res.data.items
  } catch (error) {
    ElMessage.error(error?.message || '加载地块列表失败')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  Object.assign(form, defaultForm())
  isEdit.value = false
  showDialog.value = true
}

function openEdit(row) {
  Object.assign(form, { ...row })
  isEdit.value = true
  showDialog.value = true
}

async function handleSave() {
  await formRef.value.validate()
  const fn = isEdit.value ? updateField : createField
  const arg = isEdit.value ? [form.field_id, form] : [form]
  await fn(...arg)
  ElMessage.success(isEdit.value ? '更新成功' : '创建成功')
  showDialog.value = false
  load()
}

async function handleDisable(row) {
  if ((row.task_count || 0) > 0) {
    ElMessage.warning(`该地块仍有 ${row.task_count} 个进行中的任务，请先取消或处理后再停用`)
    return
  }

  try {
    await ElMessageBox.confirm(
      `确认停用地块「${row.field_name}」吗？停用后新建任务、识别上传等功能将无法选择该地块，历史记录仍会保留。`,
      '停用地块',
      { type: 'warning', confirmButtonText: '停用', cancelButtonText: '取消' }
    )
    await disableField(row.field_id)
    ElMessage.success('地块已停用')
    await load()
  } catch (e) {
    if (e === 'cancel' || e === 'close') return
    ElMessage.error(e?.message || e?.detail || '停用失败')
  }
}

async function handleEnable(row) {
  try {
    await ElMessageBox.confirm(
      `确认启用地块「${row.field_name}」吗？启用后可重新用于任务创建和识别上传。`,
      '启用地块',
      { type: 'info', confirmButtonText: '启用', cancelButtonText: '取消' }
    )
    await enableField(row.field_id)
    ElMessage.success('地块已启用')
    await load()
  } catch (e) {
    if (e === 'cancel' || e === 'close') return
    ElMessage.error(e?.message || e?.detail || '启用失败')
  }
}
</script>

<template>
  <div>
    <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:20px;">
      <div class="page-header" style="margin:0;">
        <h2>地块管理</h2>
        <p>管理农场地块信息，支持停用与启用（历史记录保留）</p>
      </div>
      <el-button type="primary" @click="openCreate">
        <el-icon><Plus /></el-icon> 新增地块
      </el-button>
    </div>

    <el-card>
      <el-table :data="fields" v-loading="loading" border stripe style="width:100%;">
        <el-table-column prop="field_id" label="ID" width="60" />
        <el-table-column prop="field_name" label="地块名称" min-width="140" />
        <el-table-column label="作物类型" width="100">
          <template #default="{ row }">
            <el-tag type="success" size="small">{{ row.crop_type }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="location" label="位置" min-width="140" />
        <el-table-column prop="area_mu" label="面积（亩）" width="110" />
        <el-table-column label="进行中任务" width="100" align="center">
          <template #default="{ row }">
            <span v-if="row.task_count > 0">{{ row.task_count }}</span>
            <span v-else style="color:#c0c4cc;">-</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="statusMap[row.status]?.type || 'info'" size="small">
              {{ statusMap[row.status]?.label || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" class="ag-link-button-on-primary" size="small" @click="openEdit(row)">编辑</el-button>
            <el-tooltip
              v-if="row.status === 'active' && row.task_count > 0"
              content="该地块有进行中的任务，请先取消或处理后再停用"
            >
              <el-button link type="danger" size="small" disabled>停用</el-button>
            </el-tooltip>
            <el-button
              v-else-if="row.status === 'active'"
              link
              type="danger"
              size="small"
              @click="handleDisable(row)"
            >
              停用
            </el-button>
            <el-button
              v-else
              link
              type="success"
              size="small"
              @click="handleEnable(row)"
            >
              启用
            </el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-dialog v-model="showDialog" :title="isEdit ? '编辑地块' : '新增地块'" width="480px">
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="地块名称" prop="field_name">
          <el-input v-model="form.field_name" placeholder="如：一号水稻田" />
        </el-form-item>
        <el-form-item label="作物类型" prop="crop_type">
          <el-input v-model="form.crop_type" placeholder="如：水稻" />
          <div style="margin-top:8px;display:flex;flex-wrap:wrap;gap:6px;">
            <el-tag v-for="c in commonCrops" :key="c" size="small" style="cursor:pointer;" @click="form.crop_type = c">{{ c }}</el-tag>
          </div>
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="16">
            <el-form-item label="位置" prop="location">
              <el-input v-model="form.location" placeholder="如：东区一块" />
            </el-form-item>
          </el-col>
          <el-col :span="8">
            <el-form-item label="面积（亩）" prop="area_mu">
              <el-input-number v-model="form.area_mu" :min="0.1" :precision="1" style="width:100%;" />
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">取消</el-button>
        <el-button type="primary" @click="handleSave">{{ isEdit ? '保存' : '创建' }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>
