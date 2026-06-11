<template>
  <el-dialog
    :model-value="show"
    title="新增植物"
    width="560px"
    @close="$emit('close')"
    append-to-body
    :close-on-click-modal="false"
  >
    <div class="add-plant-container">
      <!-- 步骤指示器 -->
      <div class="step-indicator">
        <div class="step-row">
          <span class="step-dot" :class="{ active: step >= 0, current: step === 0 }" />
          <span class="step-line" :class="{ active: step >= 1 }" />
          <span class="step-dot" :class="{ active: step >= 1, current: step === 1 }" />
        </div>
        <div class="step-labels">
          <span class="step-label" :class="{ current: step === 0 }">{{ step === 0 ? '📷 选择识别方式' : '✅ 已选择' }}</span>
          <span class="step-label" :class="{ current: step === 1 }">📋 确认信息</span>
        </div>
      </div>

      <!-- ==================== 步骤0：选择识别方式 ==================== -->
      <div v-if="step === 0" class="step-content">
        <p class="step-desc">请选择一种方式添加植物，AI 将自动识别并填充信息</p>

        <div class="identify-options">
          <!-- 拍照识别 -->
          <div class="identify-card" @click="openCamera">
            <div class="identify-card-icon">📷</div>
            <div class="identify-card-title">拍照识别</div>
            <div class="identify-card-desc">使用摄像头拍摄植物照片</div>
            <el-button type="primary" size="large" :loading="cameraOpening" class="identify-card-btn">
              打开相机
            </el-button>
          </div>

          <!-- 上传图片识别 -->
          <div class="identify-card" @click="triggerUpload">
            <div class="identify-card-icon">📤</div>
            <div class="identify-card-title">上传图片识别</div>
            <div class="identify-card-desc">从相册或文件中选择图片</div>
            <input ref="fileInput" type="file" accept="image/*" style="display:none" @change="onFileChange" />
            <el-button type="primary" size="large" class="identify-card-btn">
              选择图片
            </el-button>
          </div>
        </div>
      </div>

      <!-- 摄像头拍照弹窗 -->
      <el-dialog v-model="cameraVisible" title="拍照识别" width="520px" append-to-body :close-on-click-modal="false" @closed="closeCamera">
        <div class="camera-container">
          <video ref="cameraVideo" autoplay playsinline class="camera-video" v-show="!capturedImage" />
          <img v-if="capturedImage" :src="capturedImage" class="camera-preview" />
        </div>
        <template #footer>
          <div class="camera-footer">
            <el-button @click="closeCamera">取消</el-button>
            <el-button v-if="!capturedImage" type="primary" @click="takePhoto">拍照</el-button>
            <el-button v-if="capturedImage" @click="retakePhoto">重拍</el-button>
            <el-button v-if="capturedImage" type="primary" :loading="identifying" @click="identifyFromCamera">
              识别并填写信息
            </el-button>
          </div>
        </template>
      </el-dialog>

      <!-- AI 识别 loading -->
      <div v-if="step === 0 && aiLoading" class="ai-loading-overlay">
        <div class="ai-loading-card">
          <div class="ai-loading-spinner">
            <el-icon class="is-loading" :size="48"><component :is="'Loading'" /></el-icon>
          </div>
          <div class="ai-loading-text">AI 正在识别植物...</div>
          <div class="ai-loading-hint">正在分析图片中的植物特征</div>
        </div>
      </div>

      <!-- ==================== 步骤1：确认信息 ==================== -->
      <div v-if="step === 1" class="step-content review-step">
        <div class="review-layout">
          <!-- 左侧：图片预览 -->
          <div class="review-image-section">
            <div class="review-image-label">植物图片</div>
            <div class="review-image-box">
              <img v-if="form.image" :src="form.image" class="review-preview" />
              <div v-else class="review-no-image">暂无图片</div>
            </div>
            <div class="review-confidence" v-if="form.confidence">
              识别置信度: <strong>{{ form.confidence }}%</strong>
            </div>
          </div>

          <!-- 右侧：信息表单 -->
          <div class="review-form-section">
            <!-- 植物名称 -->
            <div class="form-group">
              <label>🌿 植物名称</label>
              <el-input v-model="form.name" placeholder="植物名称" size="default" />
            </div>

            <!-- 一级分类 -->
            <div class="form-group">
              <label>📂 一级分类</label>
              <el-select v-model="form.category1" placeholder="选择分类" size="default" style="width:100%">
                <el-option v-for="c in catOptions1" :key="c" :label="c" :value="c" />
              </el-select>
            </div>

            <!-- 二级分类 -->
            <div class="form-group">
              <label>📁 二级分类</label>
              <el-select v-model="form.category2" placeholder="选择子分类" size="default" style="width:100%">
                <el-option v-for="c in cat2Options" :key="c" :label="c" :value="c" />
              </el-select>
            </div>

            <!-- 摆放位置 -->
            <div class="form-group">
              <label>📍 摆放位置</label>
              <el-input v-model="form.location" placeholder="如：客厅、阳台" size="default">
                <template #prefix>📍</template>
              </el-input>
              <div class="location-quick">
                <el-button
                  v-for="loc in ['客厅','阳台','卧室','洗手间','书房','窗台']"
                  :key="loc"
                  :type="form.location === loc ? 'primary' : 'default'"
                  size="small"
                  @click="form.location = loc"
                >{{ loc }}</el-button>
              </div>
            </div>

            <!-- 养护任务 -->
            <div class="form-group">
              <label>📋 养护计划</label>
              <div v-if="form.tasks.length === 0" class="no-tasks-hint">暂无养护任务，可手动添加</div>
              <div v-for="(t, idx) in form.tasks" :key="idx" class="task-row">
                <el-select v-model="t.type" size="small" style="width:80px">
                  <el-option label="浇水" value="water" />
                  <el-option label="施肥" value="fertilize" />
                  <el-option label="换盆" value="repot" />
                  <el-option label="喷雾" value="mist" />
                  <el-option label="通风" value="ventilate" />
                </el-select>
                <el-input v-model="t.frequency" size="small" placeholder="频率" style="width:80px" />
                <el-input v-model="t.nextTime" size="small" type="datetime-local" style="flex:1" />
                <el-button size="small" type="danger" circle @click="form.tasks.splice(idx, 1)">✕</el-button>
              </div>
              <el-button type="primary" size="small" plain @click="addLocalTask" style="margin-top:6px">+ 添加任务</el-button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <template #footer>
      <div class="step-footer">
        <el-button v-if="step === 0" @click="$emit('close')">取消</el-button>
        <el-button v-if="step === 1" @click="step = 0" :disabled="aiLoading">上一步</el-button>
        <el-button v-if="step === 1" type="primary" @click="$emit('submit')" size="large">✅ 确认添加</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { Loading } from '@element-plus/icons-vue'
import { API_BASE_URL } from '../config.js'

const props = defineProps({
  show: Boolean,
  step: Number,
  form: Object,
})

const emit = defineEmits(['close', 'nextStep', 'prevStep', 'submit', 'updateForm'])

// 分类选项
const catOptions1 = ['食虫植物', '微景观/雨林缸', '兰花/蕨类', '多肉/块根', '秋海棠', '天南星科', '非洲堇/苦苣苔', '设备', '其他']
const catOptions2Map = {
  '食虫植物': ['狸藻', '猪笼草', '捕蝇草', '茅膏菜', '瓶子草'],
  '微景观/雨林缸': ['植物瓶', '雨林缸', '苔藓瓶'],
  '兰花/蕨类': ['蝴蝶兰', '石斛', '蕨类'],
  '多肉/块根': ['景天', '十二卷', '仙人掌', '块根'],
  '天南星科': ['蔓绿绒', '花烛', '龟背竹', '海芋'],
}
const cat2Options = computed(() => catOptions2Map[props.form?.category1] || [])

// 状态
const fileInput = ref(null)
const cameraVideo = ref(null)
const cameraVisible = ref(false)
const cameraOpening = ref(false)
const capturedImage = ref(null)
const identifying = ref(false)
const aiLoading = ref(false)
let cameraStream = null

// ========== 上传图片 ==========
function triggerUpload() {
  fileInput.value?.click()
}

function onFileChange(e) {
  const file = e.target.files[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = ev => {
    identifyImage(ev.target.result)
  }
  reader.readAsDataURL(file)
}

// ========== 拍照 ==========
async function openCamera() {
  cameraOpening.value = true
  try {
    cameraStream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: 'environment', width: { ideal: 1280 }, height: { ideal: 720 } }
    })
    cameraVisible.value = true
    capturedImage.value = null
    setTimeout(() => {
      if (cameraVideo.value) cameraVideo.value.srcObject = cameraStream
    }, 100)
  } catch (err) {
    ElMessage.error('无法访问摄像头，请检查权限设置')
  } finally {
    cameraOpening.value = false
  }
}

function takePhoto() {
  if (!cameraVideo.value) return
  const video = cameraVideo.value
  const canvas = document.createElement('canvas')
  canvas.width = video.videoWidth || 640
  canvas.height = video.videoHeight || 480
  const ctx = canvas.getContext('2d')
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
  capturedImage.value = canvas.toDataURL('image/jpeg', 0.85)
  if (cameraStream) {
    cameraStream.getTracks().forEach(t => t.stop())
    cameraStream = null
  }
}

function retakePhoto() {
  capturedImage.value = null
  openCamera()
}

function closeCamera() {
  capturedImage.value = null
  if (cameraStream) {
    cameraStream.getTracks().forEach(t => t.stop())
    cameraStream = null
  }
  cameraVisible.value = false
}

async function identifyFromCamera() {
  if (!capturedImage.value) return
  closeCamera()
  await identifyImage(capturedImage.value)
}

// ========== AI 识别核心 ==========
async function identifyImage(base64Image) {
  aiLoading.value = true
  try {
    const base64Data = base64Image.split(',')[1] || base64Image
    const byteStr = atob(base64Data)
    const ab = new ArrayBuffer(byteStr.length)
    const ia = new Uint8Array(ab)
    for (let i = 0; i < byteStr.length; i++) ia[i] = byteStr.charCodeAt(i)
    const blob = new Blob([ab], { type: 'image/jpeg' })
    const fd = new FormData()
    fd.append('file', blob, 'plant.jpg')
    const res = await axios.post(`${API_BASE_URL}/api/plant/identify`, fd)
    const data = res.data

    // 自动填充表单
    props.form.image = base64Image
    props.form.name = data.name || ''
    props.form.confidence = data.confidence || 0
    props.form.category1 = data.suggestedCategory1 || ''
    props.form.category2 = data.suggestedCategory2 || ''
    props.form.location = ''
    props.form.tasks = data.suggestedTasks || []

    ElMessage.success('识别成功: ' + (data.name || '未知植物'))
    emit('nextStep')
  } catch (err) {
    ElMessage.error('AI 识别失败，请重试或检查网络连接')
  } finally {
    aiLoading.value = false
  }
}

function addLocalTask() {
  props.form.tasks.push({ type: 'water', frequency: '7天', nextTime: '' })
}
</script>

<style scoped>
.add-plant-container {
  padding: 4px 0;
}

/* ===== 步骤指示器 ===== */
.step-indicator {
  margin-bottom: 32px;
}

.step-row {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0;
}

.step-dot {
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--border-light);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  flex-shrink: 0;
}

.step-dot.active {
  background: var(--primary-color);
}

.step-dot.current {
  background: var(--primary-color);
  transform: scale(1.5);
  box-shadow: 0 0 0 5px rgba(45, 90, 39, 0.18);
}

.step-line {
  width: 120px;
  height: 2px;
  background: var(--border-light);
  transition: background 0.3s;
}

.step-line.active {
  background: var(--primary-color);
}

.step-labels {
  display: flex;
  justify-content: space-between;
  margin-top: 10px;
  padding: 0 40px;
}

.step-label {
  font-size: 12px;
  color: #c0c4cc;
  transition: color 0.3s;
  font-weight: 500;
}

.step-label.current {
  color: var(--text-primary);
  font-weight: 700;
}

/* ===== 步骤0：选择识别方式 ===== */
.step-content {
  min-height: 200px;
}

.step-desc {
  text-align: center;
  color: var(--text-muted);
  font-size: 14px;
  margin: 0 0 28px 0;
  line-height: 1.5;
}

.identify-options {
  display: flex;
  gap: 20px;
  justify-content: center;
}

.identify-card {
  flex: 1;
  max-width: 220px;
  border: 2px dashed var(--border-medium);
  border-radius: 16px;
  padding: 28px 20px;
  text-align: center;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  background: linear-gradient(135deg, #fafbfc 0%, #f5f7fa 100%);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
}

.identify-card:hover {
  border-color: var(--primary-color);
  background: linear-gradient(135deg, #f0fdf4 0%, #e8f5e9 100%);
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(45, 90, 39, 0.1);
}

.identify-card-icon {
  font-size: 48px;
  margin-bottom: 4px;
}

.identify-card-title {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
}

.identify-card-desc {
  font-size: 13px;
  color: var(--text-muted);
  line-height: 1.5;
}

.identify-card-btn {
  margin-top: 8px;
  pointer-events: none;
}

/* ===== 摄像头 ===== */
.camera-container {
  width: 100%;
  background: #000;
  border-radius: 12px;
  overflow: hidden;
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 280px;
}

.camera-video {
  width: 100%;
  max-height: 400px;
  object-fit: contain;
}

.camera-preview {
  max-width: 100%;
  max-height: 400px;
  object-fit: contain;
}

.camera-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

/* ===== AI 加载遮罩 ===== */
.ai-loading-overlay {
  position: absolute;
  inset: 0;
  background: rgba(255, 255, 255, 0.85);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 10;
  border-radius: 12px;
}

.ai-loading-card {
  text-align: center;
}

.ai-loading-spinner {
  margin-bottom: 16px;
  color: var(--primary-color);
}

.ai-loading-text {
  font-size: 18px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.ai-loading-hint {
  font-size: 13px;
  color: var(--text-muted);
}

/* ===== 步骤1：确认信息 ===== */
.review-step {
  min-height: 380px;
}

.review-layout {
  display: flex;
  gap: 24px;
}

.review-image-section {
  width: 180px;
  flex-shrink: 0;
  text-align: center;
}

.review-image-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-muted);
  margin-bottom: 8px;
}

.review-image-box {
  width: 180px;
  height: 180px;
  border-radius: 12px;
  overflow: hidden;
  background: #f5f7fa;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--border-light);
}

.review-preview {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.review-no-image {
  color: #c0c4cc;
  font-size: 13px;
}

.review-confidence {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 8px;
}

.review-confidence strong {
  color: var(--primary-color);
}

.review-form-section {
  flex: 1;
  min-width: 0;
}

.form-group {
  margin-bottom: 14px;
}

.form-group label {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-regular);
  margin-bottom: 6px;
}

.location-quick {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  margin-top: 8px;
}

.no-tasks-hint {
  font-size: 13px;
  color: #c0c4cc;
  padding: 8px 0;
}

.task-row {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 8px;
}

.step-footer {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
