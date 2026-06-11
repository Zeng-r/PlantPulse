import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'

function toLocalDateStr(date) {
  const d = new Date(date)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** 某年某月最后一天（month 为 1–12） */
function lastDayOfMonth(year, month) {
  return new Date(year, month, 0).getDate()
}

/** 该次日程发生时间是否已过去（用于前端变淡展示） */
function isOccurrencePast(occTimeStr) {
  if (!occTimeStr) return false
  let s = occTimeStr.trim()
  if (s.includes(' ') && !s.includes('T')) s = s.replace(' ', 'T')
  const t = new Date(s)
  return !isNaN(t.getTime()) && t.getTime() < Date.now()
}

function mapOccurrencesToUi(occurrences) {
  return (occurrences || []).map(occ => ({
    id: occ.eventId,
    eventId: occ.eventId,
    plantId: occ.plantId,
    plantName: occ.plantName,
    action: occ.action,
    title: occ.title,
    priority: occ.priority,
    notes: occ.notes,
    durationMin: occ.durationMin,
    reminderOffsets: occ.reminderOffsets,
    repeatType: occ.repeatType,
    repeatInterval: occ.repeatInterval,
    repeatEndDate: occ.repeatEndDate,
    eventTime: occ.scheduledAt,
    _occurrenceTime: occ.scheduledAt,
    _occurrenceKey: occ.occurrenceKey,
    _completed: occ.status === 'completed',
    _isOccurrence: true,
    _isPast: isOccurrencePast(occ.scheduledAt),
  }))
}

function getViewDateRange(calendarView, calendarYear, calendarMonth, calendarCurrentDate) {
  if (calendarView === 'week' || calendarView === 'day') {
    const d = new Date(calendarCurrentDate)
    const day = d.getDay()
    const diff = d.getDate() - (day === 0 ? 6 : day - 1)
    const monday = new Date(d.getFullYear(), d.getMonth(), diff)
    const rangeStart = toLocalDateStr(monday)
    const rangeEndDate = new Date(monday)
    rangeEndDate.setDate(monday.getDate() + 6)
    return { rangeStart, rangeEnd: toLocalDateStr(rangeEndDate) }
  }
  const y = calendarYear
  const m = calendarMonth
  const monthEnd = lastDayOfMonth(y, m)
  return {
    rangeStart: `${y}-${String(m).padStart(2, '0')}-01`,
    rangeEnd: `${y}-${String(m).padStart(2, '0')}-${String(monthEnd).padStart(2, '0')}`,
  }
}

export function useCalendar() {
  const showCalendar = ref(false)
  const calendarTab = ref('calendar')
  const calendarLoading = ref(false)
  const calendarData = ref(null)
  const weeklyReport = ref(null)
  const monthlyReport = ref(null)
  const calendarYear = ref(new Date().getFullYear())
  const calendarMonth = ref(new Date().getMonth() + 1)
  const calendarDays = ref([])
  const calendarView = ref('month')
  const calendarCurrentDate = ref(new Date())

  const calendarEvents = ref([])
  const calendarOccurrences = ref([])
  const eventFilter = ref({ action: '', plantId: '', priority: '', keyword: '' })
  const showEventDetail = ref(false)
  const editingEvent = ref(null)
  const editEventForm = ref({ title: '', eventTime: '', repeatType: 'none', repeatInterval: 1, reminderOffsets: [], priority: 'medium', notes: '' })
  const selectedEvent = ref(null)
  const operationLogs = ref([])

  function toggleCalendarPanel() {
    showCalendar.value = !showCalendar.value
  }

  function handleCalendarTabChange(tab, deviceId) {
    calendarTab.value = tab
    if (tab === 'calendar') loadCalendarData(deviceId)
    else if (tab === 'weekly') loadWeeklyReport(deviceId)
    else if (tab === 'monthly') loadMonthlyReport(deviceId)
  }

  function handleChangeCalendarMonth(delta, deviceId) {
    let m = calendarMonth.value + delta
    let y = calendarYear.value
    if (m < 1) { m = 12; y-- }
    if (m > 12) { m = 1; y++ }
    calendarMonth.value = m
    calendarYear.value = y
    loadCalendarData(deviceId)
  }

  async function loadCalendarData(deviceId) {
    if (!deviceId) return
    calendarLoading.value = true
    try {
      let y = calendarYear.value
      let m = calendarMonth.value
      if (m < 1) { m = 12; y-- }
      if (m > 12) { m = 1; y++ }
      calendarYear.value = y
      calendarMonth.value = m

      const response = await axios.get(`${API_BASE_URL}/api/enhanced/calendar/${deviceId}?year=${y}&month=${m}`)
      calendarData.value = response.data
      buildCalendarDays(response.data.days || {}, y, m)

      await loadCalendarEvents(deviceId)
    } catch (error) {
      console.log('加载日历失败:', error)
      ElMessage.error('加载日历失败')
      calendarData.value = null
    } finally {
      calendarLoading.value = false
    }
  }

  const filteredOccurrences = computed(() => {
    let items = calendarOccurrences.value
    if (eventFilter.value.keyword) {
      const kw = eventFilter.value.keyword.toLowerCase()
      items = items.filter(e =>
        (e.title || '').toLowerCase().includes(kw) ||
        (e.plantName || '').toLowerCase().includes(kw) ||
        (e.notes || '').toLowerCase().includes(kw)
      )
    }
    return items
  })

  const _expandedMonthCache = computed(() => filteredOccurrences.value)

  function buildCalendarDays(days, year, month) {
    const firstDay = new Date(year, month - 1, 1)
    let startWeekday = firstDay.getDay()
    if (startWeekday === 0) startWeekday = 7
    const daysInMonth = new Date(year, month, 0).getDate()
    const today = new Date()
    const expanded = _expandedMonthCache.value
    const result = []

    for (let i = 1; i < startWeekday; i++) {
      result.push({ date: null, dayNum: 0, recordCount: 0, eventCount: 0, isToday: false })
    }

    for (let d = 1; d <= daysInMonth; d++) {
      const dateStr = `${year}-${String(month).padStart(2, '0')}-${String(d).padStart(2, '0')}`
      const dayData = days[dateStr]
      const actualCare = dayData?.actualCare || dayData?.records || []
      const scheduledCare = dayData?.scheduledCare || dayData?.scheduled || []
      const careCount = dayData?.careCount ?? actualCare.length
      const scheduledCount = dayData?.scheduledCount ?? scheduledCare.length
      const eventsForDay = expanded.filter(e => e._occurrenceTime && e._occurrenceTime.startsWith(dateStr))
      const eventCount = eventsForDay.length
      const isToday = today.getFullYear() === year && today.getMonth() + 1 === month && today.getDate() === d
      result.push({
        date: dateStr, dayNum: d, careCount, scheduledCount,
        recordCount: careCount, eventCount, isToday, events: eventsForDay,
        actualCare, scheduledCare,
      })
    }

    calendarDays.value = result
  }

  async function loadWeeklyReport(deviceId) {
    if (!deviceId) return
    calendarLoading.value = true
    try {
      const response = await axios.get(`${API_BASE_URL}/api/enhanced/report/weekly/${deviceId}`)
      weeklyReport.value = response.data
    } catch (error) {
      console.log('加载周报失败:', error)
      ElMessage.error('加载周报失败')
      weeklyReport.value = null
    } finally {
      calendarLoading.value = false
    }
  }

  async function loadMonthlyReport(deviceId) {
    if (!deviceId) return
    calendarLoading.value = true
    try {
      const response = await axios.get(`${API_BASE_URL}/api/enhanced/report/monthly/${deviceId}`)
      monthlyReport.value = response.data
    } catch (error) {
      console.log('加载月报失败:', error)
      ElMessage.error('加载月报失败')
      monthlyReport.value = null
    } finally {
      calendarLoading.value = false
    }
  }

  // ==================== 日历事件管理 ====================

  async function loadCalendarOccurrences(deviceId) {
    if (!deviceId) return
    const { rangeStart, rangeEnd } = getViewDateRange(
      calendarView.value, calendarYear.value, calendarMonth.value, calendarCurrentDate.value,
    )
    const params = { from: rangeStart, to: rangeEnd, includeCompleted: true }
    if (eventFilter.value.action) params.action = eventFilter.value.action
    if (eventFilter.value.plantId) params.plantId = eventFilter.value.plantId
    if (eventFilter.value.priority) params.priority = eventFilter.value.priority
    const response = await axios.get(`${API_BASE_URL}/api/calendar/${deviceId}/occurrences`, { params })
    calendarOccurrences.value = mapOccurrencesToUi(response.data?.occurrences || [])
  }

  async function loadCalendarEvents(deviceId) {
    if (!deviceId) return
    try {
      const params = {}
      if (eventFilter.value.action) params.action = eventFilter.value.action
      if (eventFilter.value.plantId) params.plantId = eventFilter.value.plantId
      if (eventFilter.value.priority) params.priority = eventFilter.value.priority
      const startDate = `${calendarYear.value}-${String(calendarMonth.value).padStart(2, '0')}-01`
      const monthEnd = lastDayOfMonth(calendarYear.value, calendarMonth.value)
      const endDate = `${calendarYear.value}-${String(calendarMonth.value).padStart(2, '0')}-${String(monthEnd).padStart(2, '0')}`
      params.startDate = startDate
      params.endDate = endDate
      const response = await axios.get(`${API_BASE_URL}/api/calendar/${deviceId}/events`, { params })
      calendarEvents.value = response.data?.events || []
      await loadCalendarOccurrences(deviceId)
      buildCalendarDays(calendarData.value?.days || {}, calendarYear.value, calendarMonth.value)
    } catch (error) {
      console.log('加载事件失败:', error)
      ElMessage.error('加载事件失败')
    }
  }

  async function createCalendarEvent(deviceId, eventData) {
    try {
      const conflictResp = await axios.post(
        `${API_BASE_URL}/api/calendar/${deviceId}/check-conflict`,
        null,
        { params: { eventTime: eventData.eventTime } }
      )
      if (conflictResp.data?.conflict?.hasConflict) {
        ElMessage.warning(conflictResp.data.conflict.message || '存在时间冲突')
        return conflictResp.data.conflict
      }

      const response = await axios.post(`${API_BASE_URL}/api/calendar/${deviceId}/events`, {
        deviceId,
        title: eventData.title,
        eventTime: eventData.eventTime,
        repeatType: eventData.repeatType || 'none',
        repeatInterval: eventData.repeatInterval || 1,
        repeatEndDate: eventData.repeatEndDate || null,
        reminderOffsets: eventData.reminderOffsets || [],
        plantId: eventData.plantId || null,
        plantName: eventData.plantName || null,
        action: eventData.action || null,
        priority: eventData.priority || 'medium',
        notes: eventData.notes || null,
        sourceCarePlan: eventData.sourceCarePlan || null,
      })
      ElMessage.success('日程创建成功')
      await loadCalendarEvents(deviceId)
      return null
    } catch (error) {
      if (error?.response?.status === 409) {
        ElMessage.warning(error.response.data?.detail || '存在时间冲突')
        return { hasConflict: true, message: error.response.data?.detail }
      }
      ElMessage.error('创建日程失败')
      return { hasConflict: false }
    }
  }

  function openEditEvent(event) {
    editingEvent.value = event
    editEventForm.value = {
      title: event.title || '',
      eventTime: (event.eventTime || '').substring(0, 16),
      repeatType: event.repeatType || 'none',
      repeatInterval: event.repeatInterval || 1,
      reminderOffsets: event.reminderOffsets || [],
      priority: event.priority || 'medium',
      notes: event.notes || '',
    }
  }

  function closeEditEvent() {
    editingEvent.value = null
  }

  async function saveEditEvent(deviceId) {
    if (!editingEvent.value) return
    try {
      await axios.put(
        `${API_BASE_URL}/api/calendar/${deviceId}/events/${editingEvent.value.id}`,
        {
          ...editEventForm.value,
          operationNote: '用户从前端修改日程',
        }
      )
      ElMessage.success('日程已更新')
      closeEditEvent()
      await loadCalendarEvents(deviceId)
    } catch (error) {
      ElMessage.error('更新日程失败')
    }
  }

  async function deleteCalendarEvent(deviceId, eventId, deleteSeries = false) {
    try {
      await axios.delete(`${API_BASE_URL}/api/calendar/${deviceId}/events/${eventId}`, {
        params: { deleteSeries },
      })
      ElMessage.success(deleteSeries ? '已归档整个系列' : '已归档日程')
      selectedEvent.value = null
      showEventDetail.value = false
      await loadCalendarEvents(deviceId)
    } catch (error) {
      ElMessage.error('归档失败')
    }
  }

  function openEventDetail(event) {
    selectedEvent.value = event
    showEventDetail.value = true
  }

  function closeEventDetail() {
    selectedEvent.value = null
    showEventDetail.value = false
  }

  async function createFromCarePlan(deviceId, carePlan) {
    try {
      const response = await axios.post(`${API_BASE_URL}/api/calendar/${deviceId}/create-from-plan`, carePlan)
      ElMessage.success(`已创建 ${response.data?.createdCount || 0} 个日程`)
      await loadCalendarEvents(deviceId)
    } catch (error) {
      ElMessage.error('创建日程失败')
    }
  }

  async function loadOperationLogs(deviceId, eventId = null) {
    try {
      const params = eventId ? { eventId } : {}
      const response = await axios.get(`${API_BASE_URL}/api/calendar/${deviceId}/logs`, { params })
      operationLogs.value = response.data?.logs || []
    } catch (error) {
      console.log('加载日志失败:', error)
      ElMessage.error('加载操作日志失败')
    }
  }

  const filteredEvents = computed(() => {
    let events = calendarEvents.value
    if (eventFilter.value.action) {
      events = events.filter(e => e.action === eventFilter.value.action)
    }
    if (eventFilter.value.plantId) {
      events = events.filter(e => e.plantId === eventFilter.value.plantId)
    }
    if (eventFilter.value.priority) {
      events = events.filter(e => e.priority === eventFilter.value.priority)
    }
    if (eventFilter.value.keyword) {
      const kw = eventFilter.value.keyword.toLowerCase()
      events = events.filter(e =>
        (e.title || '').toLowerCase().includes(kw) ||
        (e.plantName || '').toLowerCase().includes(kw) ||
        (e.notes || '').toLowerCase().includes(kw)
      )
    }
    return events
  })

  const _expandedWeekCache = computed(() => filteredOccurrences.value)

  const weekDays = computed(() => {
    const d = new Date(calendarCurrentDate.value)
    const day = d.getDay()
    const diff = d.getDate() - (day === 0 ? 6 : day - 1)
    const monday = new Date(d.getFullYear(), d.getMonth(), diff)
    const expanded = _expandedWeekCache.value
    const days = []
    for (let i = 0; i < 7; i++) {
      const dayDate = new Date(monday)
      dayDate.setDate(monday.getDate() + i)
      const dateStr = toLocalDateStr(dayDate)
      const dayEvents = expanded.filter(e => e._occurrenceTime && e._occurrenceTime.startsWith(dateStr))
      days.push({ date: dateStr, dayNum: dayDate.getDate(), month: dayDate.getMonth() + 1, isToday: dayDate.toDateString() === new Date().toDateString(), events: dayEvents })
    }
    return days
  })

  const dayEvents = computed(() => {
    const dateStr = toLocalDateStr(calendarCurrentDate.value)
    const expanded = _expandedWeekCache.value
    return expanded.filter(e => e._occurrenceTime && e._occurrenceTime.startsWith(dateStr))
  })

  const weekOfMonth = computed(() => {
    const d = new Date(calendarCurrentDate.value)
    const firstDay = new Date(d.getFullYear(), d.getMonth(), 1)
    const firstDayWeekday = firstDay.getDay()  // 0=Sun
    const firstDayMondayBased = firstDayWeekday === 0 ? 7 : firstDayWeekday
    const week1Monday = 1 - (firstDayMondayBased - 1)
    return Math.ceil((d.getDate() - week1Monday + 1) / 7)
  })

  function changeCalendarView(view) {
    calendarView.value = view
  }

  function navigateCalendar(delta, deviceId) {
    if (calendarView.value === 'month') {
      handleChangeCalendarMonth(delta, deviceId)
    } else {
      const d = new Date(calendarCurrentDate.value)
      d.setDate(d.getDate() + delta * (calendarView.value === 'week' ? 7 : 1))
      calendarCurrentDate.value = d
      calendarYear.value = d.getFullYear()
      calendarMonth.value = d.getMonth() + 1
      loadCalendarEvents(deviceId)
    }
  }

  function goToToday(deviceId) {
    const today = new Date()
    calendarCurrentDate.value = today
    calendarYear.value = today.getFullYear()
    calendarMonth.value = today.getMonth() + 1
    loadCalendarData(deviceId)
  }

  function selectDay(dateStr, deviceId) {
    if (!dateStr) return
    const d = new Date(dateStr)
    calendarCurrentDate.value = d
    calendarYear.value = d.getFullYear()
    calendarMonth.value = d.getMonth() + 1
    calendarView.value = 'day'
    loadCalendarEvents(deviceId)
  }

  return {
    showCalendar, calendarTab, calendarLoading, calendarData,
    weeklyReport, monthlyReport, calendarYear, calendarMonth, calendarDays,
    toggleCalendarPanel, handleCalendarTabChange, handleChangeCalendarMonth,
    loadCalendarData, loadWeeklyReport, loadMonthlyReport,
    calendarEvents, calendarOccurrences, eventFilter, filteredEvents, filteredOccurrences,
    calendarView, calendarCurrentDate, weekDays, dayEvents, weekOfMonth,
    changeCalendarView, navigateCalendar, goToToday, selectDay,
    loadCalendarEvents, createCalendarEvent, createFromCarePlan,
    editingEvent, editEventForm, openEditEvent, closeEditEvent, saveEditEvent,
    selectedEvent, showEventDetail, openEventDetail, closeEventDetail, deleteCalendarEvent,
    loadOperationLogs, operationLogs,
    loadCalendarOccurrences,
  }
}
