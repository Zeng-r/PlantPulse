import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

function generateDeviceId() {
  const chars = 'abcdefghijklmnopqrstuvwxyz0123456789'
  let result = 'device_'
  for (let i = 0; i < 8; i++) result += chars.charAt(Math.floor(Math.random() * chars.length))
  result += '_'
  for (let i = 0; i < 8; i++) result += chars.charAt(Math.floor(Math.random() * chars.length))
  return result
}

export const useDeviceStore = defineStore('device', () => {
  const STORAGE_KEY = 'plantPulse_deviceId'

  const deviceId = ref(localStorage.getItem(STORAGE_KEY) || '')

  const isReady = computed(() => !!deviceId.value)

  const calendarVersion = ref(0)
  const dashboardVersion = ref(0)

  function initDevice() {
    if (!deviceId.value) {
      deviceId.value = generateDeviceId()
      localStorage.setItem(STORAGE_KEY, deviceId.value)
    }
  }

  function resetDevice() {
    deviceId.value = ''
    localStorage.removeItem(STORAGE_KEY)
  }

  function bumpCalendar() { calendarVersion.value++ }
  function bumpDashboard() { dashboardVersion.value++ }

  return { deviceId, isReady, initDevice, resetDevice, calendarVersion, dashboardVersion, bumpCalendar, bumpDashboard }
})
