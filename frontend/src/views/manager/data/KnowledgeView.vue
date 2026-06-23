<script setup>
import { ref, onMounted, reactive } from 'vue'
import {
  createKnowledge, deleteKnowledge, getKnowledge, updateKnowledge,
  listDocuments, uploadDocument, deleteDocument,
} from '../../../api/index.js'
import { ElMessage, ElMessageBox } from 'element-plus'
import { pestZhName } from '../../../utils/pestNames.js'

// ── Treatment tab ──────────────────────────────────────────────
const knowledge = ref([])
const loading = ref(false)
const saving = ref(false)
const showDialog = ref(false)
const isEdit = ref(false)
const formRef = ref(null)
const searchQuery = ref('')

const defaultForm = () => ({
  treatment_id: null,
  pest_type: '',
  recommended_drug: '',
  dosage: '',
  frequency: '',
  safety_tips: '',
  source: '',
})
const form = reactive(defaultForm())

const rules = {
  pest_type:        [{ required: true, message: '请填写虫害类型' }],
  recommended_drug: [{ required: true, message: '请填写推荐药剂' }],
  dosage:           [{ required: true, message: '请填写使用剂量' }],
  frequency:        [{ required: true, message: '请填写施药频次' }],
  safety_tips:      [{ required: true, message: '请填写安全提示' }],
  source:           [{ required: true, message: '请填写数据来源' }],
}

async function loadTreatments() {
  loading.value = true
  try {
    const keyword = searchQuery.value.trim()
    const res = await getKnowledge(keyword ? { keyword } : {})
    knowledge.value = res.data.items
  } catch (e) {
    ElMessage.error(e.message || '知识库列表加载失败')
  } finally {
    loading.value = false
  }
}

function openCreate() {
  Object.assign(form, defaultForm())
  isEdit.value = false
  showDialog.value = true
  formRef.value?.clearValidate()
}

function openEdit(row) {
  Object.assign(form, { ...row })
  isEdit.value = true
  showDialog.value = true
  formRef.value?.clearValidate()
}

function buildPayload() {
  return {
    pest_type: form.pest_type.trim(),
    recommended_drug: form.recommended_drug.trim(),
    dosage: form.dosage.trim(),
    frequency: form.frequency.trim(),
    safety_tips: form.safety_tips.trim(),
    source: form.source.trim(),
  }
}

async function handleSave() {
  await formRef.value.validate()
  saving.value = true
  try {
    const payload = buildPayload()
    if (isEdit.value) {
      await updateKnowledge(form.treatment_id, payload)
      ElMessage.success('更新成功')
    } else {
      await createKnowledge(payload)
      ElMessage.success('创建成功')
    }
    showDialog.value = false
    await loadTreatments()
  } catch (e) {
    ElMessage.error(e.message || (isEdit.value ? '更新失败' : '创建失败'))
  } finally {
    saving.value = false
  }
}

async function handleDeactivate(row) {
  try {
    await ElMessageBox.confirm(
      `确认停用「${pestZhName(row.pest_type)}」的防治方案吗？停用后默认列表和防治建议查询将不再展示该条目。`,
      '停用防治方案',
      { type: 'warning', confirmButtonText: '停用', cancelButtonText: '取消' }
    )
    await deleteKnowledge(row.treatment_id)
    ElMessage.success('已停用')
    await loadTreatments()
  } catch (e) {
    if (e === 'cancel' || e === 'close') return
    ElMessage.error(e.message || '停用失败')
  }
}

// ── Document tab ───────────────────────────────────────────────
const documents = ref([])
const docsLoading = ref(false)
const uploading = ref(false)
const uploadFileList = ref([])
const docSourceLabel = ref('')

async function loadDocuments() {
  docsLoading.value = true
  try {
    const res = await listDocuments()
    documents.value = res.data.items
  } catch (e) {
    ElMessage.error(e.message || '文档列表加载失败')
  } finally {
    docsLoading.value = false
  }
}

function beforeUpload(file) {
  const suffix = file.name.split('.').pop().toLowerCase()
  if (!['pdf', 'txt', 'md'].includes(suffix)) {
    ElMessage.error('仅支持 PDF / TXT / MD 文件')
    return false
  }
  return true
}

async function handleUpload() {
  if (!uploadFileList.value.length) {
    ElMessage.warning('请先选择文件')
    return
  }
  const fd = new FormData()
  uploadFileList.value.forEach(f => fd.append('file', f.raw))
  if (docSourceLabel.value.trim()) fd.append('source_label', docSourceLabel.value.trim())

  uploading.value = true
  try {
    const res = await uploadDocument(fd)
    const { items, errors } = res.data
    ElMessage.success(`成功导入 ${items.length} 个文档，向量索引将在下次查询时重建`)
    if (errors?.length) {
      errors.forEach(msg => ElMessage.warning(msg))
    }
    uploadFileList.value = []
    docSourceLabel.value = ''
    await loadDocuments()
  } catch (e) {
    ElMessage.error(e.message || '上传失败')
  } finally {
    uploading.value = false
  }
}

async function handleDeleteDoc(doc) {
  try {
    await ElMessageBox.confirm(
      `确认删除文档「${doc.title}」？删除后相关分块将从向量索引中移除。`,
      '删除文档',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' }
    )
    await deleteDocument(doc.doc_id)
    ElMessage.success('已删除')
    await loadDocuments()
  } catch (e) {
    if (e === 'cancel' || e === 'close') return
    ElMessage.error(e.message || '删除失败')
  }
}

function formatSize(bytes) {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}

// ── Lifecycle ──────────────────────────────────────────────────
onMounted(() => {
  loadTreatments()
  loadDocuments()
})
</script>

<template>
  <div>
    <div class="page-header" style="margin-bottom:20px;">
      <h2>防治知识库</h2>
      <p>管理防治方案与知识文档</p>
    </div>

    <el-tabs type="border-card">
      <!-- ── Tab 1: 防治方案 ── -->
      <el-tab-pane label="防治方案">
        <div style="display:flex;justify-content:flex-end;margin-bottom:16px;">
          <el-button type="primary" @click="openCreate">
            <el-icon><Plus /></el-icon> 新增方案
          </el-button>
        </div>

        <el-card style="margin-bottom:16px;">
          <el-form inline @submit.prevent>
            <el-form-item>
              <el-input
                v-model="searchQuery"
                placeholder="虫害类型 / 药剂类型"
                clearable
                style="width:240px;"
                @keyup.enter="loadTreatments"
                @clear="loadTreatments"
              >
                <template #prefix>
                  <el-icon><Search /></el-icon>
                </template>
              </el-input>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="loading" @click="loadTreatments">
                <el-icon><Search /></el-icon> 搜索
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <el-row v-loading="loading" :gutter="16" style="min-height:120px;">
          <el-col v-for="item in knowledge" :key="item.treatment_id" :span="8" style="margin-bottom:16px;">
            <el-card :body-style="{ padding: '20px' }">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:12px;">
                <el-tag type="danger" size="large" style="font-size:14px;">{{ pestZhName(item.pest_type) }}</el-tag>
                <div>
                  <el-button link size="small" @click="openEdit(item)"><el-icon><Edit /></el-icon></el-button>
                  <el-button link type="danger" size="small" @click="handleDeactivate(item)"><el-icon><Delete /></el-icon></el-button>
                </div>
              </div>
              <el-descriptions :column="1" size="small" border>
                <el-descriptions-item label="推荐药剂">
                  <span style="font-weight:600;color:#1677ff;">{{ item.recommended_drug }}</span>
                </el-descriptions-item>
                <el-descriptions-item label="使用剂量">{{ item.dosage }}</el-descriptions-item>
                <el-descriptions-item label="施药频次">{{ item.frequency }}</el-descriptions-item>
                <el-descriptions-item label="安全提示">
                  <span style="color:#fa8c16;">{{ item.safety_tips }}</span>
                </el-descriptions-item>
                <el-descriptions-item label="来源">
                  <span style="font-size:12px;color:#86909c;">{{ item.source }}</span>
                </el-descriptions-item>
              </el-descriptions>
            </el-card>
          </el-col>
        </el-row>

        <el-empty v-if="!knowledge.length && !loading" description="暂无数据" />
      </el-tab-pane>

      <!-- ── Tab 2: 知识文档 ── -->
      <el-tab-pane label="知识文档">
        <el-card style="margin-bottom:20px;">
          <template #header><span>上传知识文档</span></template>
          <el-form label-position="top">
            <el-row :gutter="16">
              <el-col :span="8">
                <el-form-item label="来源标注（引用时显示，适用于本批所有文件）">
                  <el-input v-model="docSourceLabel" placeholder="如：农业部2023年防治指南" clearable />
                </el-form-item>
              </el-col>
            </el-row>
            <el-form-item label="选择文件（PDF / TXT / MD，可多选）">
              <el-upload
                v-model:file-list="uploadFileList"
                :auto-upload="false"
                :before-upload="beforeUpload"
                multiple
                drag
                accept=".pdf,.txt,.md"
              >
                <el-icon style="font-size:48px;color:#c0c4cc;"><UploadFilled /></el-icon>
                <div style="margin-top:8px;">拖拽文件到此处，或 <em>点击上传</em></div>
                <template #tip>
                  <div style="color:#909399;font-size:12px;">支持 PDF、TXT、MD，单文件最大 20 MB</div>
                </template>
              </el-upload>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="uploading" @click="handleUpload">
                <el-icon><Upload /></el-icon> 导入文档
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <el-card>
          <template #header>
            <div style="display:flex;justify-content:space-between;align-items:center;">
              <span>已导入文档</span>
              <el-button link :loading="docsLoading" @click="loadDocuments">
                <el-icon><Refresh /></el-icon> 刷新
              </el-button>
            </div>
          </template>
          <el-table v-loading="docsLoading" :data="documents" style="width:100%;" empty-text="暂无导入文档">
            <el-table-column prop="title" label="文档标题" min-width="200" show-overflow-tooltip />
            <el-table-column prop="source_label" label="来源标注" min-width="160" show-overflow-tooltip />
            <el-table-column label="文件大小" width="110">
              <template #default="{ row }">{{ formatSize(row.file_size) }}</template>
            </el-table-column>
            <el-table-column prop="chunk_count" label="分块数" width="90" align="center" />
            <el-table-column label="导入时间" width="180">
              <template #default="{ row }">{{ new Date(row.created_at).toLocaleString('zh-CN') }}</template>
            </el-table-column>
            <el-table-column label="操作" width="80" align="center">
              <template #default="{ row }">
                <el-button link type="danger" size="small" @click="handleDeleteDoc(row)">
                  <el-icon><Delete /></el-icon>
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>
    </el-tabs>

    <!-- ── Dialog: 新增/编辑防治方案 ── -->
    <el-dialog v-model="showDialog" :title="isEdit ? '编辑防治方案' : '新增防治方案'" width="560px">
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top">
        <el-form-item label="虫害类型" prop="pest_type">
          <el-input v-model="form.pest_type" placeholder="如：稻飞虱" />
        </el-form-item>
        <el-row :gutter="12">
          <el-col :span="12">
            <el-form-item label="推荐药剂" prop="recommended_drug">
              <el-input v-model="form.recommended_drug" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="使用剂量" prop="dosage">
              <el-input v-model="form.dosage" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="施药频次" prop="frequency">
          <el-input v-model="form.frequency" />
        </el-form-item>
        <el-form-item label="安全提示" prop="safety_tips">
          <el-input v-model="form.safety_tips" type="textarea" :rows="2" />
        </el-form-item>
        <el-form-item label="数据来源" prop="source">
          <el-input v-model="form.source" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button :disabled="saving" @click="showDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="handleSave">{{ isEdit ? '保存' : '创建' }}</el-button>
      </template>
    </el-dialog>
  </div>
</template>
