<template>
  <div class="chat-layout">
    <el-aside width="300px" class="chat-aside">
      <PlantSidebar
        :deviceId="deviceStore.deviceId"
        :sessions="sessions"
        :currentSessionId="currentSessionId"
        :plants="plantStore.plants"
        :defaultAvatarUrl="DEFAULT_AVATAR_URL"
        :showReminders="showReminders"
        :pendingReminders="pendingReminders"
        :reminderLoading="reminderLoading"
        :showLtm="showLtm"
        :ltmTab="ltmTab"
        :feedbackMemories="feedbackMemories"
        :memoryIndexContent="memoryIndexContent"
        :memoryIndexLoading="memoryIndexLoading"
        :dailyLogs="dailyLogs"
        :dailyLogsLoading="dailyLogsLoading"
        :reminderTab="reminderTab"
        :reminderHistory="reminderHistory"
        :reminderHistoryLoading="reminderHistoryLoading"
        :showAlertsPanel="showAlertsPanel"
        :activeAlerts="activeSmartAlerts"
        :alertLoading="smartAlertLoading"
        @selectPlant="onSelectPlant"
        @editPlant="openEditDialog"
        @deletePlant="onDeletePlant"
        @diagnosePlant="onDiagnosePlantFromSidebar"
        @newSession="onCreateNewSession"
        @switchSession="onSwitchToSession"
        @deleteSession="onDeleteSession"
        @toggleReminders="onToggleReminderPanel"
        @checkReminders="onCheckReminders"
        @markReminderDone="onMarkReminderDone"
        @markReminderDismissed="onMarkReminderDismissed"
        @toggleLtm="toggleLtmPanel"
        @updateLtmTab="ltmTab = $event"
        @showAddFeedback="showAddFeedback = true"
        @toggleReminderTab="onToggleReminderTab"
        @toggleAlerts="toggleAlertPanel"
        @detectAlerts="onDetectAlerts"
        @resolveAlert="onResolveAlert"
      />
    </el-aside>
    <el-main>
      <div class="weather-bar" :class="{ 'weather-bar-impact': weatherStore.weatherImpact?.impactLevel === 'moderate', 'weather-bar-urgent': weatherStore.weatherImpact?.impactLevel === 'urgent' }">
        <div class="weather-bar-inner" v-if="weatherStore.weatherNow?.weather">
          <span class="weather-bar-city">📍 {{ weatherStore.weatherNow.city || '' }}</span>
          <span class="weather-bar-sep">|</span>
          <span class="weather-bar-text">{{ weatherStore.weatherNow.weather.text }}</span>
          <span class="weather-bar-temp">{{ weatherStore.weatherNow.weather.temp }}°C</span>
          <span class="weather-bar-sep">|</span>
          <span class="weather-bar-humidity">💧 湿度 {{ weatherStore.weatherNow.weather.humidity }}%</span>
          <span class="weather-bar-wind">🌬 {{ weatherStore.weatherNow.weather.windDir }} {{ weatherStore.weatherNow.weather.windScale }}级</span>
          <span class="weather-bar-sep" v-if="weatherStore.weatherNow.airQuality">|</span>
          <span v-if="weatherStore.weatherNow.airQuality" class="aqi-badge-inline" :class="'aqi-' + getAqiLevel(weatherStore.weatherNow.airQuality.aqi)">
            AQI {{ weatherStore.weatherNow.airQuality.aqi }} {{ weatherStore.weatherNow.airQuality.category }}
          </span>
        </div>
        <div class="weather-bar-inner weather-bar-placeholder" v-else-if="!weatherStore.weatherLoading">
          <span>📍 未设置城市 — 在对话中说"我在广州"即可获取本地天气</span>
        </div>
        <div class="weather-bar-inner weather-bar-placeholder" v-else>
          <span>⏳ 正在获取天气...</span>
        </div>
        <div class="weather-impact-summary" v-if="weatherStore.impactLoading">
          <span class="impact-summary-icon">⏳</span>
          <span class="impact-summary-text">正在评估天气对植物养护的影响...</span>
        </div>
        <div class="weather-impact-summary" v-else-if="weatherStore.weatherImpact?.impactLevel === 'moderate'">
          <span class="impact-summary-icon">⚠️</span>
          <span class="impact-summary-text">{{ weatherStore.weatherImpact.summary }}</span>
          <span class="impact-summary-count" v-if="weatherStore.weatherImpact.plantImpacts"> · {{ weatherStore.weatherImpact.plantImpacts.length }}条建议</span>
          <el-button size="small" text type="warning" @click="showWeatherImpactDetail = true">查看详情 →</el-button>
        </div>
        <div class="weather-impact-summary weather-impact-urgent" v-else-if="weatherStore.weatherImpact?.impactLevel === 'urgent'">
          <span class="impact-summary-icon">🔴</span>
          <span class="impact-summary-text">紧急预警</span>
          <span class="impact-summary-count" v-if="weatherStore.weatherImpact.plantImpacts"> · {{ weatherStore.weatherImpact.plantImpacts.length }}条建议</span>
          <el-button size="small" text type="danger" @click="showWeatherImpactDetail = true">立即查看 →</el-button>
        </div>
        <div class="weather-impact-summary weather-impact-idle" v-else-if="weatherStore.weatherNow?.weather && !weatherStore.impactLoading">
          <span class="impact-summary-icon">🌿</span>
          <span class="impact-summary-text">天气养护提醒每{{ weatherImpactInterval }}小时自动评估</span>
        </div>
      </div>
      <WeatherImpactDetail v-model="showWeatherImpactDetail" :impact="weatherStore.weatherImpact" :deviceId="deviceStore.deviceId" @adjusted="onWeatherImpactAdjusted" />
      <div class="chat-container">
        <div class="messages" ref="messagesContainer">
          <div v-for="(message, index) in messages" :key="index" :class="['message', message.role]">
            <div class="message-content">
              <div v-if="message.image" class="message-image">
                <img :src="message.image" alt="植物图片" />
              </div>
              <div v-if="message.plantInfo" class="plant-info-card">
                <h4>{{ message.plantInfo.name }}</h4>
                <p v-if="message.plantInfo.confidence">置信度: {{ message.plantInfo.confidence }}%</p>
                <div v-if="message.plantInfo.family || message.plantInfo.genusC" class="taxonomy-info">
                  <span v-if="message.plantInfo.family" class="taxonomy-tag">科: {{ message.plantInfo.family }}</span>
                  <span v-if="message.plantInfo.genusC" class="taxonomy-tag">属: {{ message.plantInfo.genusC }}</span>
                </div>
                <div class="care-tips" v-html="message.plantInfo.careTips"></div>
                <div v-if="message.plantInfo.awaitingPlanConfirmation && !message.carePlan" class="plan-confirm-area">
                  <el-button type="primary" size="small" :loading="message._generatingPlan" :disabled="message._generatingPlan" @click="confirmGeneratePlan(message)">{{ message._generatingPlan ? '生成中...' : '生成个性化养护计划' }}</el-button>
                </div>
              </div>
              <div v-if="message.carePlan" class="plan-card">
                <h4>{{ message.carePlan.plantName ? message.carePlan.plantName + '的' : '' }}个性化养护计划</h4>
                <p>浇水周期: 每 {{ message.carePlan.waterEveryDays }} 天</p>
                <p>施肥周期: 每 {{ message.carePlan.fertilizeEveryDays }} 天</p>
                <p>下次浇水: {{ formatTime(message.carePlan.nextWaterAt) }}</p>
                <p>下次施肥: {{ formatTime(message.carePlan.nextFertilizeAt) }}</p>
                <p>光照建议: {{ message.carePlan.light }}</p>
                <p>温度建议: {{ message.carePlan.temperature }}</p>
                <div class="plan-card-actions">
                  <el-button v-if="!message._syncedToCalendar" type="primary" size="small" :loading="message._syncingToCalendar" :disabled="message._syncingToCalendar" @click="syncCarePlanToCalendar(message)">同步到日历</el-button>
                  <span v-else class="sync-success-tip">已同步到日历</span>
                </div>
              </div>
              <div v-if="message.weatherInfo" class="weather-card">
                <h4>天气与空气质量</h4>
                <div v-if="message.weatherInfo.weather" class="weather-detail">
                  <span class="weather-item">{{ message.weatherInfo.weather.text }} {{ message.weatherInfo.weather.temp }}°C</span>
                  <span class="weather-item">体感 {{ message.weatherInfo.weather.feelsLike }}°C</span>
                  <span class="weather-item">湿度 {{ message.weatherInfo.weather.humidity }}%</span>
                  <span class="weather-item">{{ message.weatherInfo.weather.windDir }} {{ message.weatherInfo.weather.windScale }}级</span>
                </div>
                <div v-if="message.weatherInfo.airQuality" class="air-detail">
                  <span class="aqi-badge" :class="'aqi-' + getAqiLevel(message.weatherInfo.airQuality.aqi)">AQI {{ message.weatherInfo.airQuality.aqi }} {{ message.weatherInfo.airQuality.category }}</span>
                </div>
              </div>
              <DiagnosisCard
                v-if="message.diagnosis"
                :plantName="message.diagnosis.plant?.name || ''"
                :plantId="message.diagnosis.plant?.id || ''"
                :diagnosis="message.diagnosis.diagnosis || {}"
                :archived="message.diagnosis.snapshot != null"
                :mode="message.diagnosis.mode || 'final'"
                :preliminaryFindings="message.diagnosis.preliminaryFindings || ''"
                :followupQuestions="message.diagnosis.followupQuestions || []"
                :envData="message.diagnosis.envData || []"
                @archive="onArchiveDiagnosis"
                @addToAlbum="onAddDiagnosisToAlbum"
                @answerFollowup="onAnswerFollowup"
              />
              <!-- 植物选择器（诊断归属不明确时） -->
              <div v-if="message.diagnosis?.needConfirm && !message.diagnosis?._confirmed" class="diagnosis-plant-selector">
                <p>🤔 诊断结果属于哪株植物？</p>
                <el-radio-group v-model="diagnosisSelectedPlantId">
                  <el-radio v-for="p in plantStore.plants" :key="p.id" :value="p.id">{{ p.name }}</el-radio>
                  <el-radio value="__new__">新植物</el-radio>
                </el-radio-group>
                <el-button size="small" type="primary" @click="confirmDiagnosisPlant(message)" style="margin-top:8px;">确认</el-button>
              </div>
              <p v-if="!message.plantInfo && !message.carePlan && !message.weatherInfo && !message.diagnosis">{{ message.content }}</p>
              <div v-if="message.weatherImpact && !message.weatherImpact._handled" class="weather-impact-push-actions">
                <el-button v-if="message.weatherImpact.hasScheduleChange" size="small" type="primary" :loading="message._confirmingImpact" @click="confirmWeatherImpactPush(message)">确认调整</el-button>
                <el-button v-if="message.weatherImpact.hasScheduleChange" size="small" @click="dismissWeatherImpactPush(message)">保持原计划</el-button>
                <el-button size="small" @click="showWeatherImpactDetail = true">查看详情</el-button>
                <el-button size="small" text @click="dismissWeatherImpactPush(message)">知道了</el-button>
              </div>
              <el-tag v-else-if="message.weatherImpact?._handled" size="small" type="info" style="margin-top:8px">已处理</el-tag>
              <!-- TTS 语音播放按钮（仅 AI 消息） -->
              <div v-if="message.role === 'assistant' && message.content" class="tts-play-btn" @click.stop="playTTS(message)" :title="message._ttsPlaying ? '播放中...' : '朗读'">
                <span v-if="!message._ttsPlaying">🔊</span>
                <span v-else class="tts-playing">⏳</span>
              </div>
            </div>
          </div>
          <div v-if="loading || diagnosing" class="message assistant loading">
            <div class="message-content">
              <el-icon class="is-loading"><Loading /></el-icon>
              <span>{{ diagnosing ? '正在分析照片，请稍候（约需30–90秒）…' : '思考中...' }}</span>
            </div>
          </div>
        </div>
        <div class="input-area">
          <el-dropdown split-button :type="photoMode === 'diagnose' ? 'warning' : 'primary'" @click="triggerPhotoUpload">
            {{ photoMode === 'identify' ? '📷 识别植物' : '🏥 诊断病害' }}
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="switchPhotoMode('identify')">
                  {{ photoMode === 'identify' ? '✓ ' : '  ' }}📷 识别植物
                </el-dropdown-item>
                <el-dropdown-item @click="switchPhotoMode('diagnose')">
                  {{ photoMode === 'diagnose' ? '✓ ' : '  ' }}🏥 诊断病害
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
          <input type="file" ref="photoInputRef" accept="image/*" @change="onPhotoFileSelected" style="display:none" />
          <el-button
            :type="voiceListening ? 'danger' : 'default'"
            :icon="voiceListening ? 'Microphone' : 'Microphone'"
            @click="toggleVoiceInput"
            :class="['voice-btn', { 'voice-active': voiceListening }]"
            :title="voiceListening ? '正在聆听...点击停止' : '语音输入'"
          >
            {{ voiceListening ? '聆听中...' : '语音' }}
          </el-button>
          <el-input v-model="userInput" placeholder="输入消息或描述植物症状..." @keyup.enter="sendMessage" class="message-input">
            <template #append>
              <el-button type="primary" @click="sendMessage" :disabled="!userInput || loading">发送</el-button>
            </template>
          </el-input>
        </div>
        <div class="scroll-buttons-group" v-if="messages.length > 0">
          <button class="scroll-btn" @click="scrollToTop" title="滚动到顶部"><el-icon><ArrowUp /></el-icon></button>
          <button class="scroll-btn" @click="scrollToBottom" title="滚动到底部"><el-icon><ArrowDown /></el-icon></button>
        </div>
      </div>
    </el-main>
  </div>

  <!-- 编辑植物 -->
  <el-dialog v-model="showEditDialog" :title="'编辑 ' + (editingPlant?.name || '植物')" width="400px" append-to-body>
    <el-form label-width="80px" size="small">
      <el-form-item label="植物名称">
        <el-input v-model="editForm.name" placeholder="请输入植物名称" />
      </el-form-item>
      <el-form-item label="植物头像">
        <div class="avatar-uploader">
          <el-upload :show-file-list="false" :before-upload="handleAvatarUpload" accept="image/*">
            <img :src="editForm.image || DEFAULT_AVATAR_URL" :alt="editForm.name" class="avatar-preview" />
            <div class="avatar-upload-overlay"><el-icon><Camera /></el-icon><span>更换头像</span></div>
          </el-upload>
        </div>
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="showEditDialog = false">取消</el-button>
      <el-button type="primary" @click="onSavePlantEdit">保存</el-button>
    </template>
  </el-dialog>

  <!-- 添加反馈 -->
  <el-dialog v-model="showAddFeedback" title="添加养护经验" width="400px" append-to-body>
    <el-form label-width="80px" size="small">
      <el-form-item label="规则"><el-input v-model="newFeedback.rule" placeholder="如：绿萝不需要每天浇水" /></el-form-item>
      <el-form-item label="原因(Why)"><el-input v-model="newFeedback.why" type="textarea" :rows="2" placeholder="如：浇水过多导致烂根" /></el-form-item>
      <el-form-item label="应用场景"><el-input v-model="newFeedback.howToApply" type="textarea" :rows="2" placeholder="如：当用户询问绿萝浇水频率时" /></el-form-item>
      <el-form-item label="关联植物"><el-input v-model="newFeedback.plantName" placeholder="可选，如：绿萝" /></el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="showAddFeedback = false">取消</el-button>
      <el-button type="primary" @click="onSubmitFeedback">保存</el-button>
    </template>
  </el-dialog>

  <!-- 健康检测 -->
  <el-dialog v-model="showHealthCheck" :title="`健康检测 - ${healthCheckPlant?.name || ''}`" width="400px" append-to-body>
    <div v-if="!healthCheckResult">
      <p>上传一张植物照片，AI将分析其健康状态</p>
      <input type="file" accept="image/*" @change="onHealthCheckUpload" :disabled="healthCheckLoading" />
      <div v-if="healthCheckLoading" style="margin-top:12px;text-align:center"><el-icon class="is-loading"><Loading /></el-icon> 正在分析...</div>
    </div>
    <div v-else class="health-result">
      <div class="health-score-row">
        <span class="health-score-label">健康评分</span>
        <span class="health-score-value" :class="healthCheckResult.healthStatus">{{ healthCheckResult.healthScore }}</span>
      </div>
      <div v-if="healthCheckResult.suggestions?.length" class="health-suggestions">
        <h4>养护建议</h4>
        <ul><li v-for="s in healthCheckResult.suggestions" :key="s">{{ s }}</li></ul>
      </div>
    </div>
    <template #footer>
      <el-button @click="showHealthCheck = false">关闭</el-button>
      <el-button v-if="healthCheckResult" type="primary" @click="healthCheckResult = null">再次检测</el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Camera, Loading, Bell, ArrowRight, ArrowUp, ArrowDown, Microphone } from '@element-plus/icons-vue'
import PlantSidebar from '../components/PlantSidebar.vue'
import WeatherImpactDetail from '../components/WeatherImpactDetail.vue'
import DiagnosisCard from '../components/DiagnosisCard.vue'
import { useDeviceStore } from '../stores/device.js'
import { usePlantStore } from '../stores/plants.js'
import { useWeatherStore } from '../stores/weather.js'
import { useMemory } from '../composables/useMemory.js'
import { useChat } from '../composables/useChat.js'
import { useReminders, requestNotificationPermission } from '../composables/useReminders.js'
import { useLtm } from '../composables/useLtm.js'
import { useSmartAlert } from '../composables/useSmartAlert.js'
import { formatTime, getAqiLevel } from '../composables/useUtils.js'
import http from '../api/http.js'

const DEFAULT_AVATAR_URL = 'https://trae-api-cn.mchost.guru/api/ide/v1/text_to_image?prompt=green%20plant%20icon%20simple%20style&image_size=square'

const deviceStore = useDeviceStore()
const plantStore = usePlantStore()
const weatherStore = useWeatherStore()

const {
  sessions, currentSessionId, messages, messagesContainer,
  showEditDialog, editingPlant, editForm,
  loadMemory, loadSessions, createNewSession, switchToSession, deleteSession,
  openEditDialog, handleAvatarUpload, savePlantEdit, deletePlant,
  scrollToBottom, scrollToTop
} = useMemory()

const {
  userInput, loading, currentPlant,
  selectPlant, sendMessage: chatSendMessage, handleImageUpload: chatHandleImageUpload,
  getAIResponse: chatGetAIResponse,
} = useChat()

const {
  showReminders, pendingReminders, reminderLoading,
  reminderHistory, reminderHistoryLoading, reminderTab,
  loadReminders, checkReminders, markReminderDone, markReminderDismissed,
  loadAllReminders, toggleReminderPanel, checkAndNotifyCalendarReminders,
  checkActivePushes
} = useReminders()

const {
  showLtm, ltmTab, feedbackMemories, memoryIndexContent, memoryIndexLoading,
  dailyLogs, dailyLogsLoading, showAddFeedback, newFeedback,
  toggleLtmPanel, loadFeedbackMemories, loadMemoryIndex,
  loadDailyLogs, submitFeedback
} = useLtm()

const {
  alerts: smartAlerts, alertLoading: smartAlertLoading, showAlerts: showAlertsPanel,
  activeAlerts: activeSmartAlerts,
  detectAlerts, resolveAlert, toggleAlertPanel,
} = useSmartAlert()

const showWeatherImpactDetail = ref(false)
const weatherImpactInterval = ref(2)
const diagnosisSelectedPlantId = ref('')
const diagnosing = ref(false)
const pendingDiagnosePlant = ref(null)  // 从植物详情来的待诊断植物
const photoMode = ref('identify')       // 'identify' | 'diagnose'
const photoInputRef = ref(null)

function switchPhotoMode(mode) {
  photoMode.value = mode
}

function triggerPhotoUpload() {
  photoInputRef.value?.click()
}

function onPhotoFileSelected(e) {
  const file = e.target.files[0]
  if (!file) return
  handleImageUpload(file)
  e.target.value = ''  // reset so same file can be re-selected
}

// ===== 语音输入 (Speech-to-Text) =====
const voiceListening = ref(false)
let recognition = null

function initSpeechRecognition() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition
  if (!SpeechRecognition) {
    ElMessage.warning('当前浏览器不支持语音输入，请使用 Chrome 或 Edge')
    return null
  }
  const rec = new SpeechRecognition()
  rec.lang = 'zh-CN'
  rec.interimResults = true
  rec.continuous = true
  rec.maxAlternatives = 1

  rec.onresult = (event) => {
    let transcript = ''
    for (let i = event.resultIndex; i < event.results.length; i++) {
      transcript += event.results[i][0].transcript
    }
    userInput.value = transcript
  }

  rec.onerror = (event) => {
    console.error('Speech recognition error:', event.error)
    if (event.error === 'not-allowed') {
      ElMessage.error('麦克风权限被拒绝，请在浏览器设置中允许')
    } else if (event.error !== 'aborted') {
      ElMessage.error('语音识别出错: ' + event.error)
    }
    voiceListening.value = false
  }

  rec.onend = () => {
    voiceListening.value = false
  }

  return rec
}

function toggleVoiceInput() {
  if (voiceListening.value) {
    // 停止聆听
    if (recognition) {
      recognition.stop()
    }
    voiceListening.value = false
    return
  }

  if (!recognition) {
    recognition = initSpeechRecognition()
  }
  if (!recognition) return

  try {
    recognition.start()
    voiceListening.value = true
  } catch (e) {
    console.error('Failed to start recognition:', e)
    voiceListening.value = false
  }
}

// Chat actions
async function sendMessage() {
  const msg = userInput.value.trim()
  // 有植物详情跳转来的诊断上下文 + 用户输入了症状 → 走诊断
  if (msg && pendingDiagnosePlant.value) {
    const plantId = pendingDiagnosePlant.value.id
    messages.value.push({ role: 'user', content: msg })
    userInput.value = ''
    pendingDiagnosePlant.value = null
    await scrollToBottom()
    await triggerDiagnosis(null, msg, plantId)
    return
  }
  // 病情检测：文字含症状关键词 → 走诊断流程
  if (msg && detectDiseaseIntent(msg)) {
    messages.value.push({ role: 'user', content: msg })
    userInput.value = ''
    await scrollToBottom()
    await triggerDiagnosis(null, msg)
    return
  }
  const result = await chatSendMessage(
    messages.value, deviceStore.deviceId, currentSessionId,
    createNewSession, scrollToBottom, loadSessions
  )
  if (result) {
    if (result.plants) plantStore.plants = result.plants
    if (result.reminders) await loadReminders(deviceStore.deviceId)
  }
  weatherStore.loadWeather(deviceStore.deviceId)
}

async function handleImageUpload(file) {
  // 确保会话存在（与 sendMessage 行为一致）
  if (!currentSessionId.value) {
    await createNewSession(deviceStore.deviceId)
  }

  // 侧边栏诊断入口：预选了植物，直接诊断
  if (pendingDiagnosePlant.value) {
    const imageBase64 = await fileToBase64(file)
    const plantId = pendingDiagnosePlant.value.id
    const msg = userInput.value.trim()
    messages.value.push({ role: 'user', content: msg || '请帮我诊断这株植物的健康状况', image: imageBase64 })
    userInput.value = ''
    pendingDiagnosePlant.value = null
    await scrollToBottom()
    await triggerDiagnosis(imageBase64, msg, plantId)
    return
  }

  // 诊断模式：拍照直接走诊断 API
  if (photoMode.value === 'diagnose') {
    const imageBase64 = await fileToBase64(file)
    const msg = userInput.value.trim()
    messages.value.push({ role: 'user', content: msg || '请帮我诊断这株植物', image: imageBase64 })
    userInput.value = ''
    await scrollToBottom()
    await triggerDiagnosis(imageBase64, msg)
    return
  }

  // 识别模式：走植物识别流程（委托 useChat）
  const result = await chatHandleImageUpload(
    file, messages.value, deviceStore.deviceId, currentSessionId, scrollToBottom, loadSessions
  )
  if (result && result.plants) plantStore.plants = result.plants
  if (result && result.reminders) pendingReminders.value = result.reminders
}

function fileToBase64(file) {
  return new Promise((resolve) => {
    const reader = new FileReader()
    reader.onload = () => resolve(reader.result)
    reader.readAsDataURL(file)
  })
}

async function confirmGeneratePlan(message) {
  if (message._generatingPlan) return
  message._generatingPlan = true
  const plantName = message.plantInfo?.name || ''
  const promptText = plantName ? `好的，帮我生成${plantName}的个性化养护计划` : '好的，生成养护计划'
  messages.value.push({ role: 'user', content: promptText })
  const result = await chatGetAIResponse(
    promptText, null, messages.value, deviceStore.deviceId, currentSessionId, loadSessions, scrollToBottom
  )
  if (result && result.plants) plantStore.plants = result.plants
  message._generatingPlan = false
}

async function syncCarePlanToCalendar(message) {
  if (!deviceStore.deviceId || !message.carePlan) return
  message._syncingToCalendar = true
  try {
    await http.post(`/api/calendar/${deviceStore.deviceId}/create-from-plan`, message.carePlan)
    message._syncedToCalendar = true
    ElMessage.success('已同步到日历')
  } catch (e) {
    ElMessage.error('同步失败')
  } finally {
    message._syncingToCalendar = false
  }
}

let reminderPollingTimer = null
let weatherImpactPollingTimer = null
let activePushPollingTimer = null
let smartAlertTimer = null

watch(() => deviceStore.dashboardVersion, () => {
  if (deviceStore.deviceId) loadReminders(deviceStore.deviceId)
})

watch(() => deviceStore.calendarVersion, () => {
  if (deviceStore.deviceId) loadReminders(deviceStore.deviceId)
})

onMounted(async () => {
  const id = deviceStore.deviceId
  if (!id) return

  requestNotificationPermission()

  await loadMemory(id)
  await loadSessions(id)
  plantStore.loadPlants(id)
  loadReminders(id)
  loadFeedbackMemories(id)
  loadMemoryIndex(id)
  loadDailyLogs(id)
  weatherStore.loadWeather(id)
  weatherStore.loadWeatherImpact(id)

  // 挂载时自动检测智能预警
  onDetectAlerts()

  reminderPollingTimer = setInterval(async () => {
    const hasNew = await checkAndNotifyCalendarReminders(id)
    if (hasNew) await loadMemory(id)
  }, 60000)

  weatherImpactPollingTimer = setInterval(async () => {
    await weatherStore.loadWeatherImpact(id)
  }, 300000)

  activePushPollingTimer = setInterval(async () => {
    const hasNew = await checkActivePushes(id)
    if (hasNew) await loadMemory(id)
  }, 300000)

  smartAlertTimer = setInterval(async () => {
    await onDetectAlerts()
  }, 300000)

  setTimeout(async () => {
    try {
      const res = await http.get(`/api/welcome/${id}`)
      if (res?.success && res?.data?.message) {
        messages.value.push({ role: 'assistant', content: res.data.message })
      }
      if (res?.data?.weather) {
        weatherStore.weatherNow = res.data.weather
      }
    } catch (e) { /* ignore */ }
    await scrollToBottom()
  }, 1500)
})

onUnmounted(() => {
  [reminderPollingTimer, weatherImpactPollingTimer, activePushPollingTimer, smartAlertTimer].forEach(t => {
    if (t) clearInterval(t)
  })
})

function onWeatherImpactAdjusted() {
  weatherStore.loadWeatherImpact(deviceStore.deviceId)
  deviceStore.bumpCalendar()
}

async function confirmWeatherImpactPush(message) {
  const id = deviceStore.deviceId
  if (!id || !message.weatherImpact) return
  message._confirmingImpact = true
  try {
    const adjustments = message.weatherImpact.scheduleAdjustments
      || weatherStore.weatherImpact?.scheduleAdjustments || []
    for (const s of adjustments) {
      if (s.eventId && s.newTime) {
        await http.post(`/api/weather-impact/${id}/adjust-schedule`, {
          eventId: s.eventId, newTime: s.newTime,
        })
      }
    }
    message.weatherImpact._handled = true
    ElMessage.success('已确认调整养护日程')
    deviceStore.bumpCalendar()
    weatherStore.loadWeatherImpact(id)
  } catch (e) {
    ElMessage.error('调整失败，可回复「确认」重试')
  } finally {
    message._confirmingImpact = false
  }
}

async function dismissWeatherImpactPush(message) {
  const id = deviceStore.deviceId
  if (!id || !message.weatherImpact) return
  try {
    await http.post(`/api/weather-impact/${id}/dismiss-push`)
    message.weatherImpact._handled = true
    ElMessage.success('已忽略，近期不再推送类似提醒')
    weatherStore.loadWeatherImpact(id)
  } catch (e) {
    ElMessage.error('操作失败')
  }
}

function onSelectPlant(plant) {
  selectPlant(plant, messages.value, deviceStore.deviceId, currentSessionId, loadSessions)
}
function onCheckReminders() { checkReminders(deviceStore.deviceId) }
function onMarkReminderDone(reminder) {
  markReminderDone(reminder, deviceStore.deviceId).then(() => {
    plantStore.loadPlants(deviceStore.deviceId)
    deviceStore.bumpDashboard()
  })
}
function onMarkReminderDismissed(reminder) {
  markReminderDismissed(reminder, deviceStore.deviceId).then(() => {
    deviceStore.bumpDashboard()
  })
}
function onToggleReminderPanel() { toggleReminderPanel() }
function onToggleReminderTab(tab) {
  reminderTab.value = tab
  if (tab === 'history') loadAllReminders(deviceStore.deviceId)
}

function onCreateNewSession() { createNewSession(deviceStore.deviceId) }
function onSwitchToSession(sessionId) { switchToSession(sessionId, deviceStore.deviceId) }
function onDeleteSession(sessionId) { deleteSession(sessionId, deviceStore.deviceId) }
function onDeletePlant(plant) {
  deletePlant(plant, deviceStore.deviceId, currentPlant, () => {
    plantStore.loadPlants(deviceStore.deviceId)
    return Promise.all([loadReminders(deviceStore.deviceId), loadFeedbackMemories(deviceStore.deviceId)])
  })
}
async function onSavePlantEdit() {
  await savePlantEdit(deviceStore.deviceId, currentPlant, () => {
    return Promise.all([loadReminders(deviceStore.deviceId), loadFeedbackMemories(deviceStore.deviceId)])
  })
  plantStore.loadPlants(deviceStore.deviceId)
}

function onSubmitFeedback() { submitFeedback(deviceStore.deviceId) }

async function onDetectAlerts() {
  await detectAlerts(deviceStore.deviceId)
}

function onResolveAlert(alert, action) { resolveAlert(deviceStore.deviceId, alert, action) }

// ===== TTS 语音播放 =====
async function playTTS(message) {
  if (!message.content || message._ttsPlaying) return
  message._ttsPlaying = true
  try {
    const res = await http.post('/api/tts', { text: message.content })
    if (res.audio) {
      const audio = new Audio(res.audio)
      audio.onended = () => { message._ttsPlaying = false }
      audio.onerror = () => { message._ttsPlaying = false; ElMessage.error('语音播放失败') }
      await audio.play()
    } else {
      message._ttsPlaying = false
      ElMessage.error('语音合成失败')
    }
  } catch (e) {
    message._ttsPlaying = false
    ElMessage.error('语音合成失败')
  }
}

// ===== 侧边栏植物诊断入口 =====
async function onDiagnosePlantFromSidebar(plant) {
  if (!deviceStore.deviceId || !plant?.id) return
  try {
    // 1. 创建专属诊断会话并切换到新会话
    //    createNewSession 内部已设置 currentSessionId 并清空 messages
    await createNewSession(deviceStore.deviceId, `诊断 - ${plant.name}`)
    await loadSessions(deviceStore.deviceId)

    // 2. 不再调用 loadMemory，因为它的 currentSessionId 会覆盖新创建的会话
    //    仅在 messages 中展示诊断引导语
    const promptMsg = `🩺 我将为 **${plant.name}** 进行病情诊断。\n\n请描述你观察到的症状（如叶子发黄、有虫、烂根等），或者直接上传一张病叶照片，我会结合环境数据和图片综合分析判断。`
    messages.value.push({ role: 'assistant', content: promptMsg })

    // 保存诊断引导语到后端
    await http.post(`/api/memory/${deviceStore.deviceId}/messages`, {
      role: 'assistant',
      content: promptMsg,
      sessionId: currentSessionId.value,
      extra: { diagnosisPrompt: true, plantId: plant.id, plantName: plant.name }
    })

    await scrollToBottom()

    // 3. 存储待诊断植物上下文
    pendingDiagnosePlant.value = plant
  } catch (e) {
    ElMessage.error('启动诊断失败')
  }
}

// ===== 病情诊断 =====
async function triggerDiagnosis(image = null, symptoms = '', plantId = null) {
  if (!deviceStore.deviceId) return
  diagnosing.value = true
  try {
    const res = await http.post(`/api/diagnose/${deviceStore.deviceId}`, {
      image, symptoms, plantId,
      sessionId: currentSessionId.value,
    }, { timeout: 120000 })
    if (res.mode === 'followup') {
      // 追问模式：展示初步判断 + 追问问题
      messages.value.push({
        role: 'assistant',
        content: '🔎 初步判断 — 需要更多信息',
        diagnosis: res,
        _isFollowup: true,
        _confirmed: false,
      })
    } else {
      messages.value.push({
        role: 'assistant',
        content: '🩺 病情诊断结果',
        diagnosis: res,
        _confirmed: res.needConfirm ? false : true,
      })
      if (res.needConfirm) {
        diagnosisSelectedPlantId.value = plantStore.plants[0]?.id || ''
      }
    }
    await scrollToBottom()
    await loadSessions(deviceStore.deviceId)
  } catch (e) {
    if (e.code !== 'ECONNABORTED') {
      ElMessage.error('诊断失败，请稍后重试')
    }
  } finally {
    diagnosing.value = false
  }
}

async function onAnswerFollowup(answer) {
  if (!deviceStore.deviceId) return
  diagnosing.value = true
  try {
    // 找到上一次的追问消息获取上下文
    const lastMsg = [...messages.value].reverse().find(m => m._isFollowup)
    const prevDiagnosis = lastMsg?.diagnosis
    const res = await http.post(`/api/diagnose/${deviceStore.deviceId}`, {
      image: null,
      symptoms: answer,
      plantId: prevDiagnosis?.plant?.id || '',
      sessionId: currentSessionId.value,
    }, { timeout: 120000 })
    messages.value.push({ role: 'user', content: answer })
    messages.value.push({
      role: 'assistant',
      content: '🩺 病情诊断结果（补充信息后）',
      diagnosis: res,
      _confirmed: true,
    })
    await scrollToBottom()
    await loadSessions(deviceStore.deviceId)
  } catch (e) {
    if (e.code !== 'ECONNABORTED') {
      ElMessage.error('诊断失败，请稍后重试')
    }
  } finally {
    diagnosing.value = false
  }
}

async function confirmDiagnosisPlant(message) {
  const plantId = diagnosisSelectedPlantId.value
  if (!plantId || !message.diagnosis) return
  message.diagnosis._confirmed = true
  message.diagnosis.needConfirm = false
  message.diagnosis.plant = plantStore.plants.find(p => p.id === plantId) || null
  // 重新调用诊断以归档
  try {
    const res = await http.post(`/api/diagnose/${deviceStore.deviceId}`, {
      image: null,
      symptoms: message.diagnosis.diagnosis?.causes?.map(c => c.cause).join('；') || '',
      plantId,
    }, { timeout: 120000 })
    message.diagnosis = res
    message.diagnosis._confirmed = true
    ElMessage.success('已归档到 ' + (res.plant?.name || '植物'))
  } catch { /* ignore */ }
}

function onArchiveDiagnosis({ plantId, diagnosis }) {
  ElMessage.success('已归档到植物健康档案')
}

async function onAddDiagnosisToAlbum({ plantId, diagnosis }) {
  if (!plantId) {
    ElMessage.warning('请先关联植物后再加入相册')
    return
  }
  // 找到最近的包含图片的用户消息
  const imageMsg = [...messages.value].reverse().find(m => m.role === 'user' && m.image)
  if (!imageMsg?.image) {
    ElMessage.warning('未找到诊断图片')
    return
  }
  try {
    await http.post(`/api/album/${deviceStore.deviceId}/${plantId}/upload`, {
      image: imageMsg.image,
      notes: `诊断记录 — ${diagnosis?.severity || ''}`,
    })
    ElMessage.success('诊断照片已加入相册')
  } catch (e) {
    ElMessage.error('加入相册失败')
  }
}

// 检测消息是否包含病情相关关键词（与后端 chat.py 出行/症状拦截逻辑对齐）
const symptomKeywords = [
  '黄叶', '发黄', '黄了', '枯萎', '枯了', '烂根', '烂了', '有虫', '虫子', '虫害',
  '掉叶', '卷叶', '不开花', '长斑', '发黑', '变软', '蔫了', '生病', '病了', '不好了',
  '白粉', '黑斑', '蚜虫', '红蜘蛛',
]
const travelKeywords = ['出差', '旅游', '出门', '外出', '不在家', '离家', '旅行', '出远门', '离家几天']
function detectDiseaseIntent(text) {
  if (!text) return false
  const hasSymptom = symptomKeywords.some(kw => text.includes(kw))
  const hasTravel = travelKeywords.some(kw => text.includes(kw))
  // 出行/外出类且无具体症状 → 走普通聊天（care_travel），非诊断
  if (hasTravel && !hasSymptom) return false
  return hasSymptom
}

// Health check
const showHealthCheck = ref(false)
const healthCheckPlant = ref(null)
const healthCheckLoading = ref(false)
const healthCheckResult = ref(null)

function onHealthCheck(plant) {
  healthCheckPlant.value = plant
  healthCheckResult.value = null
  showHealthCheck.value = true
}

function onHealthCheckUpload(e) {
  const file = e.target.files[0]
  if (!file || !healthCheckPlant.value) return
  const reader = new FileReader()
  reader.onload = ev => {
    const image = ev.target.result
    healthCheckLoading.value = true
    const base64Data = image.split(',')[1] || image
    http.post(`/api/health/${deviceStore.deviceId}/${healthCheckPlant.value.id}/check`, { image: base64Data })
      .then(res => {
        healthCheckResult.value = res?.snapshot || null
        if (healthCheckResult.value) ElMessage.success(`健康评分: ${healthCheckResult.value.healthScore}`)
        loadMemory(deviceStore.deviceId)
      })
      .catch(() => ElMessage.error('健康检测失败'))
      .finally(() => { healthCheckLoading.value = false })
  }
  reader.readAsDataURL(file)
}
</script>

<style scoped>
.chat-layout {
  display: flex;
  flex: 1;
  overflow: hidden;
  min-height: 0;
}

.chat-aside {
  overflow-y: auto;
  border-right: 1px solid var(--border-light);
  background: var(--bg-secondary);
}

.el-main {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  padding: 0;
}

/* ===== 天气栏 ===== */
.weather-bar {
  padding: 12px 24px;
  background: linear-gradient(135deg, rgba(45, 90, 39, 0.95) 0%, rgba(56, 139, 253, 0.9) 100%);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-bottom: 1px solid rgba(255, 255, 255, 0.2);
  box-shadow: 0 4px 16px rgba(45, 90, 39, 0.2);
  display: flex;
  align-items: center;
  min-height: 52px;
  position: relative;
  overflow: hidden;
}

.weather-bar::before {
  content: '';
  position: absolute;
  top: -50%;
  left: -50%;
  width: 200%;
  height: 200%;
  background: radial-gradient(circle, rgba(255,255,255,0.1) 0%, transparent 60%);
  animation: shimmer 15s linear infinite;
  pointer-events: none;
}

@keyframes shimmer {
  0% { transform: translateX(-30%) translateY(-30%); }
  100% { transform: translateX(30%) translateY(30%); }
}

.weather-bar-inner {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  font-size: 14px;
  color: rgba(255, 255, 255, 0.95);
  width: 100%;
  position: relative;
  z-index: 1;
}

.weather-bar-placeholder {
  color: rgba(255, 255, 255, 0.75);
  font-size: 13px;
  justify-content: center;
}

.weather-bar-city { font-weight: 700; font-size: 15px; color: #ffffff; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.2); }
.weather-bar-text { color: rgba(255, 255, 255, 0.9); }
.weather-bar-temp { font-weight: 700; font-size: 18px; color: #ffc857; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.2); }
.weather-bar-humidity { color: rgba(255, 255, 255, 0.85); }
.weather-bar-wind { color: rgba(255, 255, 255, 0.8); }
.weather-bar-sep { color: rgba(255, 255, 255, 0.3); font-size: 14px; user-select: none; }

.weather-bar-impact { border-left: 3px solid #e6a23c; }
.weather-bar-urgent { background: linear-gradient(135deg, rgba(180,40,40,0.9) 0%, rgba(200,80,50,0.85) 100%) !important; border-left: 3px solid #f56c6c; }

.weather-impact-summary {
  padding: 6px 0 4px;
  display: flex;
  align-items: center;
  gap: 8px;
  border-top: 1px dashed rgba(255,255,255,0.3);
  margin-top: 4px;
}

.weather-impact-urgent { border-top-color: rgba(255,255,255,0.5); }
.impact-summary-icon { font-size: 14px; }
.impact-summary-text { color: rgba(255,255,255,0.9); font-size: 13px; flex: 1; }
.impact-summary-count { color: rgba(255,255,255,0.7); font-size: 12px; }
.weather-impact-idle { background: rgba(103, 194, 58, 0.06); }
.weather-impact-idle .impact-summary-text { color: #67c23a; font-size: 12px; }

.aqi-badge-inline {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 12px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 600;
  backdrop-filter: blur(10px);
}

.aqi-badge-inline.aqi-good { background: rgba(76, 175, 80, 0.85); color: #ffffff; }
.aqi-badge-inline.aqi-moderate { background: rgba(255, 193, 7, 0.85); color: #ffffff; }
.aqi-badge-inline.aqi-unhealthy1,
.aqi-badge-inline.aqi-unhealthy2,
.aqi-badge-inline.aqi-very-unhealthy,
.aqi-badge-inline.aqi-hazardous { background: rgba(244, 67, 54, 0.85); color: #ffffff; }

/* ===== 聊天容器 ===== */
.chat-container {
  height: calc(100vh - var(--header-height, 64px) - 52px);
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #f8faf8 0%, #f0f4f0 100%);
  position: relative;
  flex: 1;
}

.messages {
  flex: 1;
  overflow-y: auto;
  padding: 24px 32px;
  scroll-behavior: smooth;
  background: transparent;
}

.messages::-webkit-scrollbar { width: 6px; }
.messages::-webkit-scrollbar-track { background: transparent; }
.messages::-webkit-scrollbar-thumb { background: var(--border-medium); border-radius: 3px; }
.messages::-webkit-scrollbar-thumb:hover { background: var(--text-muted); }

.message {
  margin-bottom: 20px;
  display: flex;
  animation: slideIn 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

@keyframes slideIn {
  from { opacity: 0; transform: translateY(15px) scale(0.98); }
  to { opacity: 1; transform: translateY(0) scale(1); }
}

.message.user { justify-content: flex-end; }
.message.assistant { justify-content: flex-start; }

.message-content {
  max-width: 72%;
  padding: 16px 20px;
  border-radius: 18px;
  background: white;
  box-shadow: 0 4px 16px rgba(45, 90, 39, 0.08);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  line-height: 1.6;
}

.message.user .message-content {
  background: linear-gradient(135deg, #2d5a27 0%, #3d7a3d 100%);
  color: white;
  border-bottom-right-radius: 6px;
  box-shadow: 0 4px 16px rgba(45, 90, 39, 0.25);
}

.message.assistant .message-content {
  border-bottom-left-radius: 6px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
}

.message-content:hover {
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.12);
  transform: translateY(-2px);
}

.loading .message-content {
  display: flex;
  align-items: center;
  gap: 12px;
  background: #f5f7fa;
  border: 1px solid #e4e7ed;
}

.message-image img {
  max-width: 280px;
  max-height: 360px;
  border-radius: 12px;
  margin-bottom: 12px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
  object-fit: cover;
}

/* ===== TTS 语音播放按钮 ===== */
.tts-play-btn {
  position: absolute;
  right: 8px;
  bottom: 6px;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.2s;
  font-size: 14px;
  background: rgba(45, 90, 39, 0.08);
  user-select: none;
}
.message-content:hover .tts-play-btn {
  opacity: 0.7;
}
.tts-play-btn:hover {
  opacity: 1 !important;
  background: rgba(45, 90, 39, 0.16);
}
.tts-playing {
  animation: tts-pulse 0.8s ease-in-out infinite;
}
@keyframes tts-pulse {
  0%, 100% { opacity: 0.4; }
  50% { opacity: 1; }
}

/* ===== 植物信息卡片 ===== */
.plant-info-card {
  background: linear-gradient(135deg, #f0fdf4 0%, #e8f5e9 100%);
  padding: 20px;
  border-radius: 16px;
  border-left: 4px solid var(--primary-color);
  margin-top: 12px;
}

.plant-info-card h4 {
  margin: 0 0 12px 0;
  color: var(--primary-color);
  font-size: 17px;
  font-weight: 700;
}

.care-tips { margin-top: 12px; line-height: 1.7; font-size: 14px; color: var(--text-secondary); }
.weather-impact-push-actions {
  display: flex; flex-wrap: wrap; gap: 8px;
  margin-top: 10px; padding-top: 10px;
  border-top: 1px dashed var(--border-light);
}
.plan-confirm-area { margin-top: 14px; padding-top: 12px; border-top: 1px dashed var(--border-light); }

.taxonomy-info { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
.taxonomy-tag {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 20px;
  font-size: 12px;
  background: linear-gradient(135deg, #e3f2fd 0%, #bbdefb 100%);
  color: #1565c0;
  font-weight: 500;
}

/* ===== 养护计划卡片 ===== */
.plan-card {
  margin-top: 14px;
  background: linear-gradient(135deg, #f0fdf4 0%, #e8f5e9 100%);
  border-left: 4px solid var(--primary-color);
  border-radius: 16px;
  padding: 18px;
}

.plan-card h4 { margin: 0 0 14px 0; color: var(--primary-color); font-size: 17px; font-weight: 700; }
.plan-card p { margin: 8px 0; font-size: 14px; color: var(--text-secondary); }

.plan-card-actions {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--border-light);
  display: flex;
  align-items: center;
  gap: 12px;
}

.sync-success-tip { color: var(--primary-color); font-size: 13px; font-weight: 600; }

/* ===== 天气卡片 ===== */
.weather-card {
  margin-top: 14px;
  background: linear-gradient(135deg, #f0f9ff 0%, #e3f2fd 100%);
  border-left: 4px solid var(--accent-blue);
  border-radius: 16px;
  padding: 18px;
}

.weather-card h4 { margin: 0 0 14px 0; color: var(--accent-blue); font-size: 17px; font-weight: 700; }
.weather-detail { display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 10px; }
.weather-item {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 20px;
  font-size: 13px;
  background: white;
  color: var(--accent-blue);
  font-weight: 500;
}
.air-detail { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; margin-bottom: 10px; }
.aqi-badge {
  display: inline-block;
  padding: 5px 12px;
  border-radius: 20px;
  font-size: 13px;
  font-weight: 600;
  color: white;
}

/* ===== 天气影响卡片 ===== */
.weather-impact-card {
  background: linear-gradient(135deg, #ecf5ff, #f0f9eb);
  border-radius: 10px;
  padding: 14px;
  margin: 6px 0;
  border-left: 4px solid #409eff;
}

.wic-header { display: flex; align-items: center; gap: 6px; margin-bottom: 6px; }
.wic-icon { font-size: 18px; }
.wic-title { font-weight: 600; font-size: 15px; color: #303133; }
.wic-desc { font-size: 13px; color: #606266; margin: 4px 0 8px; }
.wic-plant { padding: 6px 8px; background: rgba(255,255,255,0.7); border-radius: 6px; margin-bottom: 6px; }
.wic-plant-name { display: flex; align-items: center; gap: 6px; font-weight: 500; font-size: 13px; margin-bottom: 2px; }
.wic-plant-freq { font-size: 12px; color: #606266; margin: 2px 0; }
.wic-plant-advice { font-size: 12px; color: #909399; margin: 2px 0; }
.wic-schedule-hint { font-size: 13px; color: #e6a23c; margin: 6px 0; }
.wic-actions { margin-top: 8px; display: flex; gap: 8px; }
.wic-schedule-inline { background: rgba(230, 162, 60, 0.08); border-radius: 6px; padding: 8px 10px; margin: 6px 0; }
.wic-schedule-btns { display: flex; gap: 8px; margin-top: 6px; flex-wrap: wrap; }

/* ===== 输入区 ===== */
.input-area {
  padding: 20px 32px;
  background: white;
  border-top: 1px solid var(--border-light);
  display: flex;
  gap: 14px;
  box-shadow: 0 -4px 20px rgba(0, 0, 0, 0.05);
}

.message-input { flex: 1; }

/* ===== 语音输入按钮 ===== */
.voice-btn {
  flex-shrink: 0;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}
.voice-active {
  animation: voice-pulse 1.2s ease-in-out infinite;
  box-shadow: 0 0 0 8px rgba(245, 108, 108, 0.2);
}
@keyframes voice-pulse {
  0%, 100% { box-shadow: 0 0 0 4px rgba(245, 108, 108, 0.15); }
  50% { box-shadow: 0 0 0 12px rgba(245, 108, 108, 0.05); }
}

/* ===== 滚动按钮 ===== */
.scroll-buttons-group {
  position: absolute;
  right: 24px;
  bottom: 100px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  z-index: 10;
}

.scroll-btn {
  width: 40px;
  height: 40px;
  border: none;
  border-radius: 50%;
  background: white;
  color: var(--text-secondary);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1);
  transition: all 0.3s;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
}

.scroll-btn:hover {
  background: var(--primary-color);
  color: white;
  transform: translateY(-3px);
  box-shadow: 0 6px 20px rgba(45, 90, 39, 0.3);
}

/* ===== 头像上传 ===== */
.avatar-uploader { position: relative; display: inline-block; margin-top: 8px; }
.avatar-preview {
  width: 100px;
  height: 100px;
  border-radius: 50%;
  object-fit: cover;
  border: 2px solid #e4e7ed;
}
.avatar-upload-overlay {
  position: absolute;
  top: 0; left: 0; right: 0; bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  border-radius: 50%;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  color: white;
  opacity: 0;
  transition: all 0.3s;
  cursor: pointer;
}
.avatar-uploader:hover .avatar-upload-overlay { opacity: 1; }

/* ===== 健康检测 ===== */
.health-result { text-align: center; }
.health-score-row { display: flex; align-items: center; justify-content: center; gap: 12px; margin-bottom: 16px; }
.health-score-label { font-size: 14px; color: #666; }
.health-score-value { font-size: 36px; font-weight: 700; }
.health-score-value.healthy { color: #67c23a; }
.health-score-value.warning { color: #e6a23c; }
.health-score-value.critical { color: #f56c6c; }
.health-suggestions { text-align: left; margin-top: 12px; }
.health-suggestions h4 { margin: 0 0 8px 0; font-size: 14px; }
.health-suggestions ul { margin: 0; padding-left: 20px; }
.health-suggestions li { margin-bottom: 4px; font-size: 13px; }
</style>
