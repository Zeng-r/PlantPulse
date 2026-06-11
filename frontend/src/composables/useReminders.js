import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'

export async function requestNotificationPermission() {
  if (!('Notification' in window)) return 'denied'
  if (Notification.permission === 'granted') return 'granted'
  if (Notification.permission === 'denied') return 'denied'
  try { return await Notification.requestPermission() } catch { return 'denied' }
}

export function useReminders() {
  const showReminders = ref(false)
  const pendingReminders = ref([])
  const reminderLoading = ref(false)
  const reminderHistory = ref([])
  const reminderHistoryLoading = ref(false)
  const reminderTab = ref('pending')

  async function loadReminders(deviceId) {
    if (!deviceId) return
    try {
      const response = await axios.get(`${API_BASE_URL}/api/calendar/${deviceId}/pending-tasks`)
      const data = response.data
      const overdue = data.overdue || []
      const today = data.today || []
      const all = [...overdue, ...today]
      const actionLabels = { water: '浇水', fertilize: '施肥', repot: '换盆' }
      pendingReminders.value = all.map(t => ({
        id: `${t.eventId}_${t.scheduledAt}`,
        eventId: t.eventId,
        plantId: t.plantId,
        plantName: t.plantName,
        action: t.action,
        message: t.overdueDays > 0
          ? `您的${t.plantName}已经超过${t.overdueDays}天没有${actionLabels[t.action] || t.action}了，建议尽快${actionLabels[t.action] || t.action}！`
          : `您的${t.plantName}今天该${actionLabels[t.action] || t.action}了，记得及时${actionLabels[t.action] || t.action}哦！`,
        scheduledAt: t.scheduledAt,
        status: 'pending',
        sourceType: 'calendar',
        _overdueDays: t.overdueDays || 0,
      }))
    } catch (error) {
      console.error('加载提醒失败:', error)
    }
  }

  async function checkReminders(deviceId) {
    if (!deviceId || reminderLoading.value) return
    reminderLoading.value = true
    try {
      const notifResp = await axios.post(`${API_BASE_URL}/api/calendar/${deviceId}/check-notifications`).catch(() => null)
      const notifCount = notifResp?.data?.count || 0
      const notifications = notifResp?.data?.notifications || []
      if (notifCount > 0) {
        ElMessage.success(`生成了 ${notifCount} 条日历提醒`)
        for (const n of notifications) {
          const title = 'PlantPulse 日程提醒'
          if ('Notification' in window && Notification.permission === 'granted') {
            new Notification(title, { body: n.message, icon: '🌱', tag: n.id })
          }
          ElMessage({ message: n.message, type: 'warning', duration: 8000, showClose: true })
        }
      } else {
        ElMessage.info('暂无新提醒')
      }
      await loadReminders(deviceId)
    } catch (error) {
      ElMessage.error('检查提醒失败')
      console.error(error)
    } finally {
      reminderLoading.value = false
    }
  }

  async function markReminderDone(reminder, deviceId) {
    try {
      if (reminder.eventId && reminder.scheduledAt) {
        await axios.post(`${API_BASE_URL}/api/calendar/${deviceId}/events/${reminder.eventId}/complete-occurrence`, {
          occurrenceTime: reminder.scheduledAt,
        })
      }
      pendingReminders.value = pendingReminders.value.filter(r => r.id !== reminder.id)
      await loadReminders(deviceId)
      await loadAllReminders(deviceId)
      ElMessage.success('已标记完成')
    } catch (error) {
      ElMessage.error('操作失败')
    }
  }

  async function markReminderDismissed(reminder, deviceId) {
    try {
      if (reminder.eventId && reminder.scheduledAt) {
        await axios.post(`${API_BASE_URL}/api/calendar/${deviceId}/events/${reminder.eventId}/dismiss-occurrence`, {
          occurrenceTime: reminder.scheduledAt,
        })
      }
      pendingReminders.value = pendingReminders.value.filter(r => r.id !== reminder.id)
      await loadReminders(deviceId)
      ElMessage.success('已忽略')
    } catch (error) {
      ElMessage.error('操作失败')
    }
  }

  async function loadAllReminders(deviceId) {
    if (!deviceId) return
    reminderHistoryLoading.value = true
    try {
      const response = await axios.get(`${API_BASE_URL}/api/calendar/${deviceId}/completed-tasks`)
      const data = response.data
      reminderHistory.value = data.completed || []
    } catch (error) {
      console.error('加载提醒历史失败:', error)
    } finally {
      reminderHistoryLoading.value = false
    }
  }

  function toggleReminderPanel() {
    showReminders.value = !showReminders.value
  }

  const lastSeenReminderIds = ref(new Set())

  async function checkAndNotifyCalendarReminders(deviceId) {
    if (!deviceId) return false
    try {
      const resp = await axios.post(`${API_BASE_URL}/api/calendar/${deviceId}/check-notifications`).catch(() => null)
      const notifications = resp?.data?.notifications || []
      let shown = 0
      for (const n of notifications) {
        const dedupeId = n.id || `${n.eventId}_${n.eventTime}`
        if (lastSeenReminderIds.value.has(dedupeId)) continue
        lastSeenReminderIds.value.add(dedupeId)
        const title = 'PlantPulse 日程提醒'
        if ('Notification' in window && Notification.permission === 'granted') {
          new Notification(title, {
            body: n.message,
            icon: '🌱',
            tag: n.id,
          })
        }
        ElMessage({
          message: n.message,
          type: 'warning',
          duration: 8000,
          showClose: true,
        })
        shown += 1
      }
      return shown > 0
    } catch {
      return false
    }
  }

  async function checkActivePushes(deviceId) {
    if (!deviceId) return false
    try {
      const resp = await axios.get(`${API_BASE_URL}/api/memory/${deviceId}/active-pushes`).catch(() => null)
      const pushes = resp?.data || []
      if (pushes.length > 0) {
        for (const p of pushes) {
          const title = p.type === 'watering_frequency' ? '浇水频率警告' : '养护提醒'
          const icon = p.type === 'watering_frequency' ? '⚠️' : '🌱'
          if ('Notification' in window && Notification.permission === 'granted') {
            new Notification(title, {
              body: p.message,
              icon: icon,
              tag: p.timestamp,
            })
          }
          ElMessage({
            message: p.message,
            type: p.type === 'watering_frequency' ? 'error' : 'info',
            duration: 10000,
            showClose: true,
          })
        }
        await axios.post(`${API_BASE_URL}/api/memory/${deviceId}/active-pushes/mark-read`).catch(() => {})
        return true
      }
      return false
    } catch {
      return false
    }
  }

  return {
    showReminders, pendingReminders, reminderLoading,
    reminderHistory, reminderHistoryLoading, reminderTab,
    loadReminders, checkReminders, markReminderDone, markReminderDismissed,
    loadAllReminders, toggleReminderPanel, checkAndNotifyCalendarReminders,
    checkActivePushes
  }
}
