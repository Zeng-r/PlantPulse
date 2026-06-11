import { ref } from 'vue'

export function useDevice() {
  const deviceId = ref('')

  function initDevice() {
    let storedDeviceId = localStorage.getItem('plantPulse_deviceId')
    if (!storedDeviceId) {
      storedDeviceId = generateDeviceId()
      localStorage.setItem('plantPulse_deviceId', storedDeviceId)
    }
    deviceId.value = storedDeviceId
  }

  function generateDeviceId() {
    const timestamp = Date.now().toString(36)
    const randomStr = Math.random().toString(36).substring(2, 15)
    return `device_${timestamp}_${randomStr}`
  }

  return { deviceId, initDevice, generateDeviceId }
}
