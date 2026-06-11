<template>
  <div class="care-calendar">
    <div class="calendar-header">
      <h2>养护日历 & 报告</h2>
      <div class="calendar-controls">
        <el-button-group>
          <el-button size="small" :type="calendarTab === 'calendar' ? 'primary' : ''" @click="calendarTab = 'calendar'; loadForTab()">日历</el-button>
          <el-button size="small" :type="calendarTab === 'weekly' ? 'primary' : ''" @click="calendarTab = 'weekly'; loadForTab()">周报</el-button>
          <el-button size="small" :type="calendarTab === 'monthly' ? 'primary' : ''" @click="calendarTab = 'monthly'; loadForTab()">月报</el-button>
        </el-button-group>
      </div>
    </div>

    <div v-if="calendarTab === 'calendar'" class="calendar-view">
      <div class="calendar-view-controls">
        <el-button-group>
          <el-button size="small" :type="calendarView === 'month' ? 'primary' : ''" @click="changeCalendarView('month')">月</el-button>
          <el-button size="small" :type="calendarView === 'week' ? 'primary' : ''" @click="changeCalendarView('week')">周</el-button>
          <el-button size="small" :type="calendarView === 'day' ? 'primary' : ''" @click="changeCalendarView('day')">日</el-button>
        </el-button-group>
        <el-button size="small" @click="goToToday(props.deviceId)">今天</el-button>
      </div>
      <div class="calendar-month-nav">
        <el-button size="small" @click="navigateCalendar(-1, props.deviceId)" :icon="ArrowRight" style="transform: rotate(180deg)" />
        <span>{{ currentDateCaption }}</span>
        <el-button size="small" @click="navigateCalendar(1, props.deviceId)" :icon="ArrowRight" />
      </div>

      <div class="calendar-filter">
        <el-input v-model="localEventFilter.keyword" size="small" placeholder="搜索日程..." clearable @input="applyFilter()" style="width: 130px;">
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <el-select v-model="localEventFilter.action" size="small" placeholder="类型" clearable @change="applyFilter()" style="width: 100px;">
          <el-option label="浇水" value="water" />
          <el-option label="施肥" value="fertilize" />
          <el-option label="换盆" value="repot" />
        </el-select>
        <el-select v-model="localEventFilter.plantId" size="small" placeholder="植物" clearable @change="applyFilter()" style="width: 120px;">
          <el-option v-for="p in plants" :key="p.id" :label="p.name" :value="p.id" />
        </el-select>
        <el-select v-model="localEventFilter.priority" size="small" placeholder="优先级" clearable @change="applyFilter()" style="width: 90px;">
          <el-option label="高" value="high" />
          <el-option label="中" value="medium" />
          <el-option label="低" value="low" />
        </el-select>
      </div>

      <div v-if="calendarLoading" style="text-align: center; padding: 20px;">
        <el-icon class="is-loading"><Loading /></el-icon> 加载中...
      </div>

      <div v-else-if="calendarView === 'month' && calendarData" class="calendar-grid">
        <div class="calendar-legend">
          <span class="legend-item"><i class="care-dot actual"></i> 实际养护</span>
          <span class="legend-item"><i class="care-dot scheduled"></i> 计划日程</span>
        </div>
        <div class="calendar-weekdays">
          <span v-for="d in ['一','二','三','四','五','六','日']" :key="d" class="weekday">{{ d }}</span>
        </div>
        <div class="calendar-days">
          <div
            v-for="(day, idx) in calendarDays"
            :key="idx"
            class="calendar-day"
            :class="{ 'has-event': day.eventCount > 0 || day.careCount > 0 || day.scheduledCount > 0, 'today': day.isToday, 'empty': !day.date }"
            @click="day.date && selectDay(day.date, props.deviceId)"
          >
            <span v-if="day.date" class="day-number">{{ day.dayNum }}</span>
            <span v-if="day.date" class="day-add-btn" @click.stop="quickCreateEvent(day.date)" title="添加日程">+</span>
            <div v-if="day.careCount || day.scheduledCount" class="day-care-dots">
              <span v-for="n in Math.min(day.careCount, 3)" :key="'a-' + day.date + '-' + n" class="care-dot actual"></span>
              <span v-for="n in Math.min(day.scheduledCount, 3)" :key="'s-' + day.date + '-' + n" class="care-dot scheduled"></span>
            </div>
            <div v-if="day.events && day.events.length" class="day-event-list">
              <div
                v-for="evt in day.events.slice(0, 2)"
                :key="evt.id"
                class="day-event-chip"
                :class="['chip-' + (evt.priority || 'medium'), { 'event-completed': evt._completed, 'event-past': evt._isPast && !evt._completed }]"
                @click.stop="openEventDetail(evt)"
              >
                {{ eventAbbrev(evt) }}
              </div>
              <span v-if="day.events.length > 2" class="day-event-more">+{{ day.events.length - 2 }}</span>
            </div>
          </div>
        </div>
      </div>

      <div v-else-if="calendarView === 'week'" class="timeline-week-view">
        <div class="timeline-week-header">
          <div class="timeline-gutter"></div>
          <div v-for="(d, i) in weekDays" :key="i" class="timeline-week-col-header" :class="{ today: d.isToday }">
            <span class="col-header-weekday">{{ ['一','二','三','四','五','六','日'][i] }}</span>
            <span class="col-header-date">{{ d.month }}/{{ d.dayNum }}</span>
          </div>
        </div>
        <div class="timeline-body" ref="weekTimelineBody">
          <div class="timeline-gutter timeline-time-labels">
            <span v-for="h in 24" :key="h" class="time-label">{{ String(h - 1).padStart(2, '0') + ':00' }}</span>
          </div>
          <div v-for="(d, ci) in weekDays" :key="ci" class="timeline-column" @mousedown="onTimelineMouseDown($event, d.date)">
            <div v-for="h in 24" :key="h" class="timeline-hour-cell"></div>
            <div
              v-for="evt in d.events"
              :key="evt.id"
              class="timeline-event-card"
              :class="['priority-' + evt.priority, { 'event-completed': evt._completed, 'event-past': evt._isPast && !evt._completed }]"
              :style="eventCardStyle(evt)"
              @mousedown.stop
              @click.stop="openEventDetail(evt)"
            >
              <span class="card-time">{{ (evt._occurrenceTime || evt.eventTime || '').substring(11, 16) }}</span>
              <span class="card-title">{{ evt.title }}</span>
              <span class="card-plant" v-if="evt.plantName">{{ evt.plantName }}</span>
              <span class="card-repeat" v-if="evt.repeatType !== 'none'">🔄</span>
              <div class="resize-handle" @mousedown.stop="onResizeStart($event, evt)"></div>
            </div>
          </div>
        </div>
      </div>

      <div v-else-if="calendarView === 'day'" class="timeline-day-view">
        <div class="timeline-day-header">
          <div class="timeline-gutter"></div>
          <div class="timeline-day-col-header" :class="{ today: isCurrentDayToday }">
            <span class="col-header-weekday">{{ currentDayWeekday }}</span>
            <span class="col-header-date">{{ currentDayMonth }}/{{ currentDayDayNum }}</span>
            <span v-if="dayEvents.length" class="col-header-stats">{{ dayEvents.length }}个日程 · 合计{{ dayTotalHours }}h</span>
          </div>
        </div>
        <div class="timeline-body" ref="dayTimelineBody">
          <div class="timeline-gutter timeline-time-labels">
            <span v-for="h in 24" :key="h" class="time-label">{{ String(h - 1).padStart(2, '0') + ':00' }}</span>
          </div>
          <div class="timeline-column day-column" @mousedown="onTimelineMouseDown($event, currentDayStr)">
            <div v-for="h in 24" :key="h" class="timeline-hour-cell"></div>
            <div
              v-for="evt in dayEvents"
              :key="evt.id"
              class="timeline-event-card"
              :class="['priority-' + evt.priority, { 'event-completed': evt._completed, 'event-past': evt._isPast && !evt._completed }]"
              :style="eventCardStyle(evt)"
              @mousedown.stop
              @click.stop="openEventDetail(evt)"
            >
              <span class="card-time">{{ (evt._occurrenceTime || evt.eventTime || '').substring(11, 16) }}</span>
              <span class="card-title">{{ evt.title }}</span>
              <span class="card-plant" v-if="evt.plantName">{{ evt.plantName }}</span>
              <span class="card-repeat" v-if="evt.repeatType !== 'none'">🔄</span>
              <div class="resize-handle" @mousedown.stop="onResizeStart($event, evt)"></div>
            </div>
          </div>
        </div>
        <div v-if="!dayEvents.length" class="empty-tip">当天暂无日程</div>
      </div>

      <div v-if="calendarData?.overview && calendarView === 'month'" class="calendar-summary">
        <p>
          本月已养护 <strong>{{ calendarData.overview.total_actual_care ?? calendarData.overview.total_records ?? 0 }}</strong> 次
          | 计划 <strong>{{ calendarData.overview.total_scheduled ?? 0 }}</strong> 项
          | 活跃 <strong>{{ calendarData.overview.active_days ?? 0 }}</strong> 天
        </p>
      </div>
    </div>

    <div v-if="calendarTab === 'weekly'" class="report-view">
      <div v-if="calendarLoading" style="text-align: center; padding: 20px;">
        <el-icon class="is-loading"><Loading /></el-icon> 加载中...
      </div>
      <div v-else-if="weeklyReport">
        <h4>本周养护概况</h4>
        <div class="report-stats">
          <div class="stat-item">
            <span class="stat-value">{{ weeklyReport.summary?.total_actions || 0 }}</span>
            <span class="stat-label">总操作</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ weeklyReport.summary?.water_count || 0 }}</span>
            <span class="stat-label">浇水</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ weeklyReport.summary?.fertilize_count || 0 }}</span>
            <span class="stat-label">施肥</span>
          </div>
        </div>
        <div v-if="weeklyReport.highlights?.length" class="report-section">
          <h5>亮点</h5>
          <p v-for="h in weeklyReport.highlights" :key="h" class="report-line">{{ h }}</p>
        </div>
        <div v-if="weeklyReport.recommendations?.length" class="report-section">
          <h5>建议</h5>
          <p v-for="r in weeklyReport.recommendations" :key="r" class="report-line">{{ r }}</p>
        </div>
        <div v-if="weeklyComplianceScores" class="report-section">
          <h5>养护习惯分</h5>
          <div v-for="(score, name) in weeklyComplianceScores" :key="name" class="health-score-item">
            <span class="plant-score-name">{{ name }}</span>
            <el-progress :percentage="score.score" :color="score.score >= 80 ? '#67c23a' : score.score >= 60 ? '#e6a23c' : '#f56c6c'" :stroke-width="12" :text-inside="true" />
            <el-tag size="small" :type="score.score >= 80 ? 'success' : score.score >= 60 ? 'warning' : 'danger'">{{ score.grade }}</el-tag>
          </div>
        </div>
      </div>
      <div v-else class="empty-tip">暂无周报数据</div>
    </div>

    <div v-if="calendarTab === 'monthly'" class="report-view">
      <div v-if="calendarLoading" style="text-align: center; padding: 20px;">
        <el-icon class="is-loading"><Loading /></el-icon> 加载中...
      </div>
      <div v-else-if="monthlyReport">
        <h4>月度养护概况</h4>
        <div class="report-stats">
          <div class="stat-item">
            <span class="stat-value">{{ monthlyReport.summary?.total_actions || 0 }}</span>
            <span class="stat-label">总操作</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ monthlyReport.summary?.active_plants || 0 }}</span>
            <span class="stat-label">活跃植物</span>
          </div>
          <div class="stat-item">
            <span class="stat-value">{{ monthlyReport.summary?.total_conversations || 0 }}</span>
            <span class="stat-label">对话次数</span>
          </div>
        </div>
        <div v-if="monthlyReport.weekly_breakdown?.length" class="report-section">
          <h5>每周趋势</h5>
          <div v-for="w in monthlyReport.weekly_breakdown" :key="w.week" class="weekly-bar">
            <span class="weekly-label">{{ w.week }} ({{ w.start }}~{{ w.end }})</span>
            <div class="weekly-progress">
              <el-progress :percentage="Math.min(100, w.total * 5)" :stroke-width="14" :text-inside="true" :format="() => w.total + '次'" />
            </div>
          </div>
        </div>
        <div v-if="monthlyComplianceScores" class="report-section">
          <h5>养护习惯分</h5>
          <div v-for="(score, name) in monthlyComplianceScores" :key="name" class="health-score-item">
            <span class="plant-score-name">{{ name }}</span>
            <el-progress :percentage="score.score" :color="score.score >= 80 ? '#67c23a' : score.score >= 60 ? '#e6a23c' : '#f56c6c'" :stroke-width="12" :text-inside="true" />
            <el-tag size="small" :type="score.score >= 80 ? 'success' : score.score >= 60 ? 'warning' : 'danger'">{{ score.grade }}</el-tag>
          </div>
        </div>
      </div>
      <div v-else class="empty-tip">暂无月报数据</div>
    </div>

    <el-drawer
      :model-value="!!selectedEvent"
      title="日程详情"
      size="360px"
      direction="rtl"
      @close="closeEventDetail"
      append-to-body
    >
      <template v-if="selectedEvent">
        <div class="event-detail-content">
          <h3>{{ selectedEvent.title }}</h3>
          <div class="event-detail-row">
            <span class="event-label">时间：</span>
            <span>{{ formatEventTime(selectedEvent.eventTime) }}</span>
          </div>
          <div class="event-detail-row" v-if="selectedEvent.repeatType !== 'none'">
            <span class="event-label">重复：</span>
            <span>{{ repeatText(selectedEvent.repeatType, selectedEvent.repeatInterval) }}</span>
          </div>
          <div class="event-detail-row" v-if="selectedEvent.repeatType !== 'none'">
            <span class="event-label">未来5次：</span>
            <div class="next-occurrences">
              <span v-for="(d, i) in computeNextOccurrences(selectedEvent.eventTime, selectedEvent.repeatType, selectedEvent.repeatInterval)" :key="i" class="occurrence-item">{{ formatDateShort(d) }}</span>
            </div>
          </div>
          <div class="event-detail-row" v-if="selectedEvent.plantName">
            <span class="event-label">植物：</span>
            <span>{{ selectedEvent.plantName }}</span>
          </div>
          <div class="event-detail-row" v-if="selectedEvent.action">
            <span class="event-label">操作：</span>
            <span>{{ actionLabel(selectedEvent.action) }}</span>
          </div>
          <div class="event-detail-row">
            <span class="event-label">优先级：</span>
            <el-tag :type="selectedEvent.priority === 'high' ? 'danger' : selectedEvent.priority === 'medium' ? 'warning' : 'info'" size="small">
              {{ selectedEvent.priority === 'high' ? '高' : selectedEvent.priority === 'medium' ? '中' : '低' }}
            </el-tag>
          </div>
          <div class="event-detail-row" v-if="selectedEvent.reminderOffsets?.length">
            <span class="event-label">提醒：</span>
            <span>{{ selectedEvent.reminderOffsets.map(r => reminderLabel(r)).join('、') }}</span>
          </div>
          <div class="event-detail-row" v-if="selectedEvent.notes">
            <span class="event-label">备注：</span>
            <span>{{ selectedEvent.notes }}</span>
          </div>
          <div class="event-detail-actions">
            <el-button size="small" type="primary" @click="openEditEvent(selectedEvent)">修改</el-button>
            <el-button size="small" type="warning" @click="onDeleteEvent(selectedEvent.id, false)">归档</el-button>
            <el-button v-if="selectedEvent.sourceCarePlanId" size="small" type="warning" @click="onDeleteEvent(selectedEvent.id, true)">归档系列</el-button>
          </div>
          <div class="event-logs" v-if="operationLogs?.length">
            <h5>操作日志</h5>
            <div v-for="log in operationLogs.slice(0, 20)" :key="log.id" class="log-item">
              <span class="log-time">{{ (log.timestamp || '').substring(0, 19) }}</span>
              <span class="log-op">{{ log.operation }}</span>
              <span class="log-detail">{{ log.detail }}</span>
            </div>
          </div>
        </div>
      </template>
    </el-drawer>

    <el-dialog
      :model-value="!!editingEvent"
      :title="editingEvent?.isNew ? '新建日程' : '编辑日程'"
      width="380px"
      @close="closeEditEvent"
      append-to-body
    >
      <el-form v-if="editingEvent" label-width="80px" size="small">
        <el-form-item label="名称">
          <el-input v-model="editEventForm.title" maxlength="50" show-word-limit />
        </el-form-item>
        <el-form-item label="时间">
          <el-input v-model="editEventForm.eventTime" type="datetime-local" />
        </el-form-item>
        <el-form-item label="重复">
          <el-select v-model="editEventForm.repeatType" style="width: 100%;">
            <el-option label="不重复" value="none" />
            <el-option label="每天" value="daily" />
            <el-option label="每周" value="weekly" />
            <el-option label="每月" value="monthly" />
            <el-option label="每年" value="yearly" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="editEventForm.repeatType !== 'none'" label="间隔">
          <el-input-number v-model="editEventForm.repeatInterval" :min="1" :max="365" />
        </el-form-item>
        <el-form-item label="提醒">
          <el-checkbox-group v-model="editEventForm.reminderOffsets">
            <el-checkbox label="0min" size="small">准时</el-checkbox>
            <el-checkbox label="5min" size="small">5分</el-checkbox>
            <el-checkbox label="15min" size="small">15分</el-checkbox>
            <el-checkbox label="30min" size="small">30分</el-checkbox>
            <el-checkbox label="1hour" size="small">1时</el-checkbox>
            <el-checkbox label="1day" size="small">1天</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item label="优先级">
          <el-select v-model="editEventForm.priority">
            <el-option label="高" value="high" />
            <el-option label="中" value="medium" />
            <el-option label="低" value="low" />
          </el-select>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="editEventForm.notes" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="closeEditEvent">取消</el-button>
        <el-button type="primary" @click="handleSave()">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { ArrowRight, Loading, Search } from '@element-plus/icons-vue'
import { useCalendar } from '../composables/useCalendar.js'

const props = defineProps({
  deviceId: String,
  plants: { type: Array, default: () => [] },
})

const {
  calendarLoading, calendarData,
  weeklyReport, monthlyReport, calendarYear, calendarMonth, calendarDays,
  calendarView, calendarCurrentDate, weekDays, dayEvents, weekOfMonth,
  eventFilter, calendarEvents, filteredEvents,
  selectedEvent, editingEvent, editEventForm, operationLogs,
  handleCalendarTabChange, loadCalendarData, loadCalendarEvents, loadOperationLogs,
  openEditEvent, closeEditEvent, saveEditEvent, deleteCalendarEvent, createCalendarEvent,
  openEventDetail, closeEventDetail,
  changeCalendarView, navigateCalendar, goToToday, selectDay,
  loadWeeklyReport, loadMonthlyReport,
} = useCalendar()

const calendarTab = ref('calendar')
const localEventFilter = ref({ action: '', plantId: '', priority: '', keyword: '' })

const weeklyComplianceScores = computed(() =>
  weeklyReport.value?.careComplianceScores || weeklyReport.value?.health_scores || null
)
const monthlyComplianceScores = computed(() =>
  monthlyReport.value?.careComplianceScores || monthlyReport.value?.health_scores || null
)

const currentDateCaption = computed(() => {
  const d = new Date(calendarCurrentDate.value)
  if (calendarView.value === 'month') {
    return `${calendarYear.value}年${calendarMonth.value}月`
  } else if (calendarView.value === 'week') {
    return `${d.getFullYear()}年${d.getMonth()+1}月 第${weekOfMonth.value}周`
  }
  // 日视图：显示中文星期
  const weekdays = ['日','一','二','三','四','五','六']
  return `${d.getFullYear()}年${d.getMonth()+1}月${d.getDate()}日 星期${weekdays[d.getDay()]}`
})

function loadForTab() {
  if (!props.deviceId) return
  if (calendarTab.value === 'calendar') loadCalendarData(props.deviceId)
  else if (calendarTab.value === 'weekly') loadWeeklyReport(props.deviceId)
  else if (calendarTab.value === 'monthly') loadMonthlyReport(props.deviceId)
}

function applyFilter() {
  eventFilter.value = { ...localEventFilter.value }
  loadCalendarEvents(props.deviceId)
}

function onDeleteEvent(eventId, deleteSeries) {
  deleteCalendarEvent(props.deviceId, eventId, deleteSeries)
}

async function handleSave() {
  if (editingEvent.value?.isNew) {
    const conflict = await createCalendarEvent(props.deviceId, editEventForm.value)
    if (!conflict) closeEditEvent()
  } else {
    saveEditEvent(props.deviceId)
  }
}

function formatEventTime(timeStr) {
  if (!timeStr) return '-'
  const d = new Date(timeStr)
  if (Number.isNaN(d.getTime())) return timeStr.substring(0, 16).replace('T', ' ')
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`
}

function repeatText(type, interval) {
  const map = { daily: '天', weekly: '周', monthly: '月', yearly: '年' }
  return `每${interval > 1 ? interval : ''}${map[type] || ''}`
}

function actionLabel(action) {
  const map = { water: '浇水', fertilize: '施肥', repot: '换盆' }
  return map[action] || action || ''
}

function reminderLabel(offset) {
  const map = { '5min': '提前5分钟', '15min': '提前15分钟', '30min': '提前30分钟', '1hour': '提前1小时', '1day': '提前1天' }
  return map[offset] || offset
}

const actionShort = { water: '浇', fertilize: '肥', repot: '换' }

function computeNextOccurrences(eventTime, repeatType, repeatInterval, count = 5) {
  if (!repeatType || repeatType === 'none') return []
  const base = new Date(eventTime)
  if (isNaN(base.getTime())) return []
  const intervalMs = {
    daily: 86400000,
    weekly: 7 * 86400000,
    monthly: 30 * 86400000,
    yearly: 365 * 86400000,
  }
  const step = (intervalMs[repeatType] || 86400000) * (repeatInterval || 1)
  const results = []
  for (let i = 1; i <= count; i++) {
    const next = new Date(base.getTime() + step * i)
    results.push(next)
  }
  return results
}

function formatDateShort(d) {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

function eventAbbrev(evt) {
  const act = actionShort[evt.action] || ''
  const name = evt.plantName ? '·' + evt.plantName : ''
  const base = act + name || evt.title || ''
  return base.length > 5 ? base.substring(0, 5) + '…' : base
}

const HOUR_HEIGHT = 48
const DEFAULT_DURATION_MIN = 30

const currentDayStr = computed(() => {
  const d = new Date(calendarCurrentDate.value)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
})

const weekDayLabels = ['日','一','二','三','四','五','六']
const currentDayWeekday = computed(() => {
  const d = new Date(calendarCurrentDate.value)
  return '周' + weekDayLabels[d.getDay()]
})
const currentDayMonth = computed(() => {
  return new Date(calendarCurrentDate.value).getMonth() + 1
})
const currentDayDayNum = computed(() => {
  return new Date(calendarCurrentDate.value).getDate()
})
const isCurrentDayToday = computed(() => {
  return new Date(calendarCurrentDate.value).toDateString() === new Date().toDateString()
})

function eventCardStyle(evt) {
  const timeStr = evt._occurrenceTime || evt.eventTime || ''
  const match = timeStr.match(/T(\d{2}):(\d{2})/)
  const DEFAULT_HOUR = 9 // 兜底：无时间信息时默认早上9点
  const startHour = match ? parseInt(match[1]) + parseInt(match[2]) / 60 : DEFAULT_HOUR
  const durationMin = evt.durationMin || DEFAULT_DURATION_MIN
  const top = startHour * HOUR_HEIGHT
  const height = (durationMin / 60) * HOUR_HEIGHT
  return {
    top: top + 'px',
    height: Math.max(height, 20) + 'px',
  }
}

const weekTimelineBody = ref(null)
const dayTimelineBody = ref(null)
const dragging = ref(false)
const dragStart = ref(null)

function getTimeFromY(e, bodyEl) {
  if (!bodyEl) return null
  const rect = bodyEl.getBoundingClientRect()
  const y = e.clientY - rect.top + bodyEl.scrollTop
  const totalMin = Math.round((y / HOUR_HEIGHT) * 60)
  const clamped = Math.max(0, Math.min(23 * 60 + 59, totalMin))
  const h = Math.floor(clamped / 60)
  const m = clamped % 60
  return { hour: h, minute: m, totalMin: clamped }
}

function onTimelineMouseDown(e, dateStr) {
  const bodyEl = calendarView.value === 'week' ? weekTimelineBody.value : dayTimelineBody.value
  const t = getTimeFromY(e, bodyEl)
  if (!t) return
  dragging.value = true
  dragStart.value = { dateStr, ...t, clientY: e.clientY }
  document.addEventListener('mousemove', onDragMove)
  document.addEventListener('mouseup', onDragEnd)
}

function onDragMove(e) {
  if (!dragging.value) return
}

function onDragEnd(e) {
  if (!dragging.value) return
  dragging.value = false
  document.removeEventListener('mousemove', onDragMove)
  document.removeEventListener('mouseup', onDragEnd)

  const bodyEl = calendarView.value === 'week' ? weekTimelineBody.value : dayTimelineBody.value
  const t = getTimeFromY(e, bodyEl)
  if (!t || !dragStart.value) return

  const dy = Math.abs(e.clientY - dragStart.value.clientY)
  if (dy > 5) return

  const { dateStr } = dragStart.value
  const datePart = dateStr
  const timePart = String(t.hour).padStart(2, '0') + ':' + String(t.minute).padStart(2, '0')
  const eventTime = datePart + 'T' + timePart

  editEventForm.value = {
    title: '',
    eventTime,
    repeatType: 'none',
    repeatInterval: 1,
    reminderOffsets: ['0min'],
    priority: 'medium',
    notes: '',
  }
  editingEvent.value = { id: '__new__', isNew: true }
}

const resizing = ref(false)
const resizeTarget = ref(null)

function onResizeStart(e, evt) {
  resizing.value = true
  resizeTarget.value = { evt, startY: e.clientY, originalTime: evt.eventTime }
  document.addEventListener('mousemove', onResizeMove)
  document.addEventListener('mouseup', onResizeEnd)
  e.preventDefault()
}

function onResizeMove(e) {
  if (!resizing.value) return
}

function onResizeEnd(e) {
  if (!resizing.value) return
  resizing.value = false
  document.removeEventListener('mousemove', onResizeMove)
  document.removeEventListener('mouseup', onResizeEnd)

  if (!resizeTarget.value) return
  const { evt, startY } = resizeTarget.value
  const dy = e.clientY - startY
  const deltaMin = Math.round((dy / HOUR_HEIGHT) * 60)
  if (Math.abs(deltaMin) < 5) return

  const currentDuration = evt.durationMin || DEFAULT_DURATION_MIN
  const newDuration = Math.max(15, currentDuration + deltaMin)

  // 直接保存新的 duration 到事件
  const updatedEvent = { ...evt, durationMin: newDuration }
  editEventForm.value = {
    title: evt.title || '',
    eventTime: (evt.eventTime || '').substring(0, 16),
    repeatType: evt.repeatType || 'none',
    repeatInterval: evt.repeatInterval || 1,
    reminderOffsets: evt.reminderOffsets || [],
    priority: evt.priority || 'medium',
    notes: evt.notes || '',
    durationMin: newDuration,
  }
  editingEvent.value = evt
  saveEditEvent(props.deviceId).then(() => {
    loadCalendarEvents(props.deviceId)
  })
  resizeTarget.value = null
}

function quickCreateEvent(dateStr) {
  if (!dateStr) return
  const now = new Date()
  const timePart = String(now.getHours()).padStart(2, '0') + ':00'
  const eventTime = dateStr + 'T' + timePart

  editEventForm.value = {
    title: '',
    eventTime,
    repeatType: 'none',
    repeatInterval: 1,
    reminderOffsets: ['0min'],
    priority: 'medium',
    notes: '',
  }
  editingEvent.value = { id: '__new__', isNew: true }
}

const dayTotalHours = computed(() => {
  let totalMin = 0
  for (const evt of dayEvents.value) {
    totalMin += evt.durationMin || DEFAULT_DURATION_MIN
  }
  return (totalMin / 60).toFixed(1)
})

watch(() => props.deviceId, (id) => {
  if (id) loadCalendarData(id)
}, { immediate: true })

watch(selectedEvent, (evt) => {
  if (evt && props.deviceId) loadOperationLogs(props.deviceId, evt.id)
})

defineExpose({ loadCalendarData, loadCalendarEvents })
</script>

<style scoped>
.care-calendar {
  padding: 24px;
  max-width: 960px;
  margin: 0 auto;
}

.calendar-header {
  margin-bottom: 24px;
}

.calendar-header h2 {
  margin: 0 0 20px 0;
  font-size: 24px;
  color: var(--text-primary);
  font-weight: 700;
}

.calendar-controls {
  margin-bottom: 20px;
}

.calendar-controls .el-button-group {
  width: 100%;
  display: flex;
  border-radius: 12px;
  overflow: hidden;
}

.calendar-controls .el-button-group .el-button {
  flex: 1;
}

.calendar-view-controls {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  padding: 0 4px;
}

.calendar-month-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  font-size: 16px;
  font-weight: 700;
  color: var(--text-primary);
}

.calendar-filter {
  display: flex;
  gap: 8px;
  margin-bottom: 12px;
  padding: 0 4px;
}

.calendar-grid {
  margin-bottom: 16px;
}

.calendar-legend {
  display: flex;
  gap: 16px;
  margin-bottom: 10px;
  font-size: 12px;
  color: var(--text-muted);
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.day-care-dots {
  display: flex;
  flex-wrap: wrap;
  gap: 3px;
  justify-content: center;
  margin-top: 2px;
  min-height: 8px;
}

.care-dot {
  display: inline-block;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
}

.care-dot.actual {
  background: var(--primary-color, #2d6a4f);
}

.care-dot.scheduled {
  background: transparent;
  border: 1.5px solid var(--primary-color, #2d6a4f);
}

.calendar-weekdays {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 6px;
  margin-bottom: 6px;
}

.weekday {
  text-align: center;
  font-size: 12px;
  color: var(--text-muted);
  padding: 8px 0;
  font-weight: 600;
}

.calendar-days {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 6px;
}

.calendar-day {
  min-height: 72px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-start;
  padding: 4px 4px 6px;
  border-radius: 14px;
  font-size: 13px;
  background: linear-gradient(135deg, #f8faf8 0%, #f0f4f0 100%);
  position: relative;
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  border: 1px solid var(--border-light);
}

.calendar-day:hover {
  background: linear-gradient(135deg, #e3f2fd 0%, #d6e9ff 100%);
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

.calendar-day.empty {
  background: transparent;
  cursor: default;
  border: none;
}

.calendar-day.empty:hover {
  background: transparent;
  transform: none;
  box-shadow: none;
}

.calendar-day.today {
  border: 2px solid var(--primary-color);
  background: linear-gradient(135deg, #e8f5e9 0%, #d4edda 100%);
}

.calendar-day.today:hover {
  background: linear-gradient(135deg, #d4edda 0%, #c3e6cb 100%);
}

.calendar-day.has-event {
  background: linear-gradient(135deg, #ecf5ff 0%, #d6e9ff 100%);
}

.day-number {
  font-weight: 600;
  color: var(--text-primary);
  font-size: 13px;
  line-height: 1;
  margin-bottom: 4px;
}

.day-add-btn {
  position: absolute;
  top: 2px;
  right: 4px;
  width: 18px;
  height: 18px;
  font-size: 14px;
  line-height: 18px;
  text-align: center;
  color: var(--text-muted);
  border-radius: 50%;
  cursor: pointer;
  opacity: 0;
  transition: all 0.2s ease;
  font-weight: 400;
}

.calendar-day:hover .day-add-btn {
  opacity: 1;
}

.day-add-btn:hover {
  background: var(--primary-color);
  color: white;
  transform: scale(1.15);
}

.day-event-list {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 0 2px;
  overflow: hidden;
}

.day-event-chip {
  font-size: 10px;
  line-height: 1.4;
  padding: 2px 4px;
  border-radius: 6px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: pointer;
  color: white;
  background: var(--accent-blue);
  font-weight: 500;
  transition: all 0.2s ease;
}

.day-event-chip:hover {
  transform: scale(1.02);
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.15);
}

.chip-high { background: linear-gradient(135deg, #f56c6c 0%, #e74c3c 100%); }
.chip-medium { background: linear-gradient(135deg, var(--accent-orange) 0%, #ff9a56 100%); }
.chip-low { background: linear-gradient(135deg, var(--text-muted) 0%, #7a8a7a 100%); }

.event-completed {
  opacity: 0.45;
  text-decoration: line-through;
}
.day-event-chip.event-completed {
  background: #b0b0b0 !important;
}
.timeline-event-card.event-completed {
  opacity: 0.4;
}
.timeline-event-card.event-completed .card-title {
  text-decoration: line-through;
}

/* 已过去但未完成的日程：变淡变灰（无删除线） */
.event-past {
  opacity: 0.55;
}
.day-event-chip.event-past {
  background: linear-gradient(135deg, #b8b8b8 0%, #9a9a9a 100%) !important;
  color: #f5f5f5;
}
.timeline-event-card.event-past {
  opacity: 0.5;
  filter: saturate(0.45);
}

.day-event-more {
  font-size: 9px;
  color: var(--text-muted);
  text-align: center;
  line-height: 1.3;
  font-weight: 500;
}

.calendar-summary {
  padding: 14px 18px;
  background: linear-gradient(135deg, #f0fdf4 0%, #e8f5e9 100%);
  border-radius: 14px;
  font-size: 13px;
  color: var(--primary-color);
  border: 1px solid rgba(45, 90, 39, 0.15);
}

.calendar-summary p { margin: 0; font-weight: 500; }

.calendar-week-view, .calendar-day-view {
  margin-top: 12px;
}

.timeline-week-view, .timeline-day-view {
  margin-top: 12px;
}

.timeline-week-header, .timeline-day-header {
  display: flex;
  border-bottom: 1px solid var(--border-light);
  padding-bottom: 8px;
  margin-bottom: 0;
}

.timeline-gutter {
  width: 52px;
  flex-shrink: 0;
}

.timeline-week-col-header, .timeline-day-col-header {
  flex: 1;
  text-align: center;
  font-size: 12px;
  color: var(--text-muted);
}

.timeline-week-col-header.today, .timeline-day-col-header.today {
  color: var(--primary-color);
  font-weight: 700;
}

.col-header-weekday {
  display: block;
  font-size: 11px;
}

.col-header-date {
  display: block;
  font-size: 14px;
  font-weight: 600;
}

.col-header-stats {
  display: block;
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 2px;
  font-weight: 400;
}

.timeline-body {
  display: flex;
  max-height: 500px;
  overflow-y: auto;
  position: relative;
  border-left: 1px solid var(--border-light);
  border-radius: 0 0 12px 12px;
}

.timeline-time-labels {
  display: flex;
  flex-direction: column;
}

.time-label {
  height: 48px;
  font-size: 10px;
  color: var(--text-muted);
  text-align: right;
  padding-right: 6px;
  line-height: 48px;
  display: block;
}

.timeline-column {
  flex: 1;
  position: relative;
  border-left: 1px solid var(--border-light);
  min-height: 1152px;
  cursor: crosshair;
  background: rgba(255, 255, 255, 0.3);
}

.timeline-column.day-column {
  flex: 1;
}

.timeline-hour-cell {
  height: 48px;
  border-bottom: 1px solid var(--border-light);
}

.timeline-event-card {
  position: absolute;
  left: 4px;
  right: 4px;
  border-radius: 10px;
  padding: 6px 10px;
  overflow: hidden;
  cursor: pointer;
  border-left: 4px solid var(--accent-blue);
  background: linear-gradient(135deg, #ecf5ff 0%, #d6e9ff 100%);
  font-size: 12px;
  z-index: 2;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}

.timeline-event-card:hover {
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.12);
  transform: translateY(-2px);
}

.timeline-event-card.priority-high {
  border-left-color: #f56c6c;
  background: linear-gradient(135deg, #fff5f5 0%, #fef0f0 100%);
}

.timeline-event-card.priority-medium {
  border-left-color: var(--accent-orange);
  background: linear-gradient(135deg, #fff8e1 0%, #ffecb3 100%);
}

.timeline-event-card.priority-low {
  border-left-color: var(--text-muted);
  background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%);
}

.card-time { font-weight: 700; color: var(--text-primary); margin-right: 6px; }
.card-title { color: var(--text-primary); font-weight: 500; }
.card-plant { color: var(--text-muted); font-size: 11px; margin-left: 6px; }
.card-repeat { font-size: 11px; margin-left: 4px; }

.resize-handle {
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 8px;
  cursor: ns-resize;
  background: transparent;
  border-radius: 0 0 10px 10px;
}

.resize-handle:hover {
  background: rgba(79, 172, 254, 0.3);
}

.event-repeat { font-size: 16px; }

.empty-tip {
  color: var(--text-muted);
  font-size: 14px;
  text-align: center;
  padding: 32px 0;
  font-weight: 500;
}

.report-stats {
  display: flex;
  gap: 14px;
  margin-bottom: 24px;
}

.stat-item {
  flex: 1;
  text-align: center;
  padding: 20px 12px;
  background: linear-gradient(135deg, #ffffff 0%, #f8faf8 100%);
  border-radius: 16px;
  border: 1px solid var(--border-light);
  transition: all 0.3s ease;
}

.stat-item:hover {
  transform: translateY(-3px);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
}

.stat-value {
  display: block;
  font-size: 28px;
  font-weight: 700;
  color: var(--primary-color);
}

.stat-label {
  display: block;
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 6px;
  font-weight: 500;
}

.report-section {
  margin-bottom: 20px;
}

.report-section h5 {
  font-size: 15px;
  color: var(--text-primary);
  margin-bottom: 12px;
  font-weight: 700;
}

.report-line {
  font-size: 13px;
  color: var(--text-secondary);
  margin: 8px 0;
  padding-left: 14px;
  border-left: 4px solid var(--primary-color);
  line-height: 1.6;
}

.health-score-item {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}

.plant-score-name {
  font-size: 13px;
  min-width: 70px;
  color: var(--text-primary);
  font-weight: 600;
}

.health-score-item .el-progress {
  flex: 1;
}

.weekly-bar {
  margin-bottom: 12px;
}

.weekly-label {
  font-size: 12px;
  color: var(--text-muted);
  display: block;
  margin-bottom: 6px;
  font-weight: 500;
}

.weekly-progress .el-progress {
  margin-bottom: 0;
}

.event-detail-content h3 {
  font-size: 18px;
  color: var(--text-primary);
  margin-bottom: 20px;
  font-weight: 700;
}

.event-detail-row {
  margin-bottom: 12px;
  font-size: 14px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.event-label {
  font-weight: 700;
  color: var(--primary-color);
  min-width: 70px;
  display: inline-block;
}

.event-detail-actions {
  margin-top: 24px;
  display: flex;
  gap: 12px;
}

.next-occurrences {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.occurrence-item {
  font-size: 12px;
  color: var(--text-secondary);
  padding: 4px 0 4px 12px;
  border-left: 3px solid var(--accent-orange);
  line-height: 1.5;
}

.event-logs {
  margin-top: 24px;
  border-top: 1px solid var(--border-light);
  padding-top: 16px;
}

.event-logs h5 {
  font-size: 14px;
  color: var(--text-primary);
  margin-bottom: 12px;
  font-weight: 700;
}

.log-item {
  font-size: 12px;
  padding: 6px 0;
  color: var(--text-muted);
  border-bottom: 1px dashed var(--border-light);
}

.log-time {
  color: var(--text-muted);
  margin-right: 10px;
  font-weight: 500;
}

.log-op {
  font-weight: 700;
  color: var(--primary-color);
  margin-right: 8px;
}
</style>
