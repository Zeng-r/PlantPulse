import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'

function loadDismissedAlertIds(deviceId) {
  try {
    const raw = localStorage.getItem(`plantpulse_dismissed_alerts_${deviceId}`)
    return raw ? new Set(JSON.parse(raw)) : new Set()
  } catch {
    return new Set()
  }
}

function saveDismissedAlertIds(deviceId, ids) {
  try {
    const trimmed = [...ids].slice(-200)
    localStorage.setItem(`plantpulse_dismissed_alerts_${deviceId}`, JSON.stringify(trimmed))
  } catch { /* ignore */ }
}

export function useSmartAlert() {
  const alerts = ref([])
  const alertLoading = ref(false)
  const showAlerts = ref(false)
  const dismissedIds = ref(new Set())

  async function detectAlerts(deviceId) {
    if (!deviceId) return
    alertLoading.value = true
    try {
      dismissedIds.value = loadDismissedAlertIds(deviceId)
      const resp = await axios.get(`${API_BASE_URL}/api/alerts/${deviceId}`)
      const result = resp.data?.alerts || []
      alerts.value = result.filter(a => !dismissedIds.value.has(a.id))
      return alerts.value
    } catch (e) {
      console.log('智能预警检测失败:', e)
      return []
    } finally {
      alertLoading.value = false
    }
  }

  function persistDismiss(deviceId, alertId) {
    dismissedIds.value.add(alertId)
    saveDismissedAlertIds(deviceId, dismissedIds.value)
  }

  async function resolveAlert(deviceId, alert, action) {
    if (action === 'dismiss') {
      alert.dismissed = true
      persistDismiss(deviceId, alert.id)
      return
    }

    try {
      const resp = await axios.post(`${API_BASE_URL}/api/smart-alerts/${deviceId}/resolve`, {
        alertType: alert.type,
        plantId: alert.plantId,
        action,
      })
      if (resp.data.success) {
        alert.dismissed = true
        persistDismiss(deviceId, alert.id)
        ElMessage.success(resp.data.message || '操作成功')
      }
      return resp.data
    } catch (e) {
      ElMessage.error('操作失败')
      return null
    }
  }

  async function dismissAlert(alert, deviceId) {
    alert.dismissed = true
    if (deviceId && alert?.id) {
      persistDismiss(deviceId, alert.id)
      try {
        await axios.post(`${API_BASE_URL}/api/smart-alerts/${deviceId}/resolve`, {
          alertType: alert.type, plantId: alert.plantId, action: 'dismiss',
        })
      } catch { /* backend sync is best-effort */ }
    }
  }

  const activeAlerts = computed(() => alerts.value.filter(a => !a.dismissed))
  const hasAlerts = computed(() => activeAlerts.value.length > 0)

  return {
    alerts, alertLoading, showAlerts,
    activeAlerts, hasAlerts,
    detectAlerts, resolveAlert, dismissAlert,
    toggleAlertPanel: () => { showAlerts.value = !showAlerts.value },
  }
}
