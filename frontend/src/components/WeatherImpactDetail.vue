<template>
  <el-dialog v-model="visible" title="天气对养护的影响" width="600px" @close="$emit('close')">
    <div class="impact-weather-summary" v-if="impact">
      <span class="iws-text">{{ weatherDesc }}</span>
    </div>

    <div class="impact-section" v-if="impact && impact.plantImpacts && impact.plantImpacts.length > 0">
      <h4>对植物的影响</h4>
      <div v-for="p in impact.plantImpacts" :key="p.plantId" class="impact-plant-row" :class="p.healthScore < 70 ? 'health-warning' : ''">
        <div class="plant-header">
          <span class="plant-name">{{ p.plantName }}</span>
          <el-tag v-if="p.plantTypeLabel" size="small" type="info">{{ p.plantTypeLabel }}</el-tag>
          <el-tag :type="p.healthScore >= 80 ? 'success' : p.healthScore >= 60 ? 'warning' : 'danger'" size="small" effect="plain">
            健康{{ p.healthScore }}分{{ p.healthSource === 'album' ? '（相册）' : '' }}
          </el-tag>
        </div>
        <div class="plant-detail impact-summary" v-if="p.impactSummary">{{ p.impactSummary }}</div>
        <div class="plant-detail" v-if="p.waterFrequency">
          <span>当前浇水：每{{ p.waterFrequency.currentDays }}天</span>
          <template v-if="p.waterFrequency.suggestedDays > 0">
            → <strong>建议：每{{ p.waterFrequency.suggestedDays }}天</strong>
          </template>
          <template v-else>
            → <strong class="stop-water">建议：停止浇水</strong>
          </template>
        </div>
        <div class="plant-detail" v-if="p.fertilizeAdvice && p.fertilizeAdvice.action !== 'normal'">
          <span>施肥：{{ p.fertilizeAdvice.action === 'pause' ? '暂停' : '延迟' }}（{{ p.fertilizeAdvice.reason }}{{ p.fertilizeAdvice.resumeAfter ? '，' + p.fertilizeAdvice.resumeAfter + '后恢复' : '' }}）</span>
        </div>
        <div class="plant-actions" v-if="p.careActions && p.careActions.length > 0">
          <el-tag v-for="a in p.careActions" :key="a.type" size="small" type="info" style="margin:2px">{{ a.label }}</el-tag>
        </div>
      </div>
    </div>

    <div class="impact-section" v-if="impact && impact.scheduleAdjustments && impact.scheduleAdjustments.length > 0">
      <h4>日程调整建议</h4>
      <div v-for="s in impact.scheduleAdjustments" :key="s.eventId" class="schedule-row">
        <div class="schedule-info">
          <span class="schedule-title">{{ s.title }}</span>
          <span class="schedule-time">原定：{{ formatTime(s.scheduledAt) }}</span>
          <template v-if="s.newTime">
            → <strong>推迟至 {{ formatTime(s.newTime) }}</strong>
          </template>
        </div>
        <p class="schedule-reason">{{ s.reason }}</p>
        <div class="schedule-actions">
          <el-button v-if="!s._adjusted" size="small" type="primary" @click="acceptAdjustment(s)">接受调整</el-button>
          <el-button v-if="!s._adjusted" size="small" @click="dismissAdjustment(s)">保持原计划</el-button>
          <el-tag v-if="s._adjusted === 'done'" type="success" size="small">已调整</el-tag>
          <el-tag v-if="s._adjusted === 'dismissed'" type="info" size="small">已忽略</el-tag>
        </div>
      </div>
      <div class="batch-actions">
        <el-button size="small" type="primary" @click="acceptAll">接受全部调整</el-button>
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed } from 'vue'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'
import { ElMessage } from 'element-plus'

const props = defineProps({
  modelValue: Boolean,
  impact: Object,
  deviceId: String,
})
const emit = defineEmits(['update:modelValue', 'close', 'adjusted'])

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
})

const weatherDesc = computed(() => {
  if (!props.impact?.weatherSnapshot) return ''
  const w = props.impact.weatherSnapshot
  return `${w.text || ''} ${w.temp || ''}°C · 湿度${w.humidity || ''}% · ${w.windDir || ''} ${w.windScale || ''}级`
})

function formatTime(ts) {
  if (!ts) return '-'
  return ts.substring(0, 16).replace('T', ' ')
}

async function acceptAdjustment(s) {
  if (!props.deviceId) return
  try {
    await axios.post(`${API_BASE_URL}/api/weather-impact/${props.deviceId}/adjust-schedule`, {
      eventId: s.eventId,
      newTime: s.newTime,
    })
    s._adjusted = 'done'
    ElMessage.success('日程已调整')
    emit('adjusted', s)
  } catch (e) {
    ElMessage.error('调整失败')
  }
}

async function dismissAdjustment(s) {
  if (!props.deviceId) return
  try {
    await axios.post(`${API_BASE_URL}/api/weather-impact/${props.deviceId}/dismiss-adjustment`, {
      eventId: s.eventId,
    })
    s._adjusted = 'dismissed'
    ElMessage.success('已保持原计划')
    emit('adjusted', s)
  } catch (e) {
    ElMessage.error('操作失败')
  }
}

async function acceptAll() {
  if (!props.impact?.scheduleAdjustments) return
  for (const s of props.impact.scheduleAdjustments) {
    if (!s._adjusted && s.newTime) {
      await acceptAdjustment(s)
    }
  }
}
</script>

<style scoped>
.impact-weather-summary { padding: 8px 12px; background: #ecf5ff; border-radius: 6px; margin-bottom: 16px; }
.iws-text { font-size: 14px; color: #409eff; }
.impact-section { margin-bottom: 16px; }
.impact-section h4 { margin: 0 0 8px; font-size: 14px; color: #303133; }
.impact-plant-row { padding: 10px; background: #f9fafb; border-radius: 6px; margin-bottom: 8px; }
.impact-plant-row.health-warning { background: #fdf6ec; }
.plant-header { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
.plant-name { font-weight: 500; font-size: 14px; }
.plant-detail { font-size: 13px; color: #606266; margin: 2px 0; }
.impact-summary { color: #303133; line-height: 1.5; margin-bottom: 4px; }
.stop-water { color: #f56c6c; }
.plant-actions { margin-top: 4px; }
.schedule-row { padding: 10px; background: #f9fafb; border-radius: 6px; margin-bottom: 8px; }
.schedule-info { font-size: 13px; margin-bottom: 4px; }
.schedule-title { font-weight: 500; margin-right: 8px; }
.schedule-time { color: #909399; }
.schedule-reason { font-size: 12px; color: #909399; margin: 2px 0 6px; }
.schedule-actions { display: flex; gap: 6px; }
.batch-actions { margin-top: 8px; }
</style>
