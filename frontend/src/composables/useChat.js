import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'
import { fileToDataUrl } from './useUtils.js'

function convertImageToJpegDataUrl(file) {
  return new Promise((resolve, reject) => {
    const objectUrl = URL.createObjectURL(file)
    const img = new Image()

    img.onload = () => {
      try {
        const canvas = document.createElement('canvas')
        canvas.width = img.naturalWidth || img.width
        canvas.height = img.naturalHeight || img.height
        const ctx = canvas.getContext('2d')
        if (!ctx) {
          URL.revokeObjectURL(objectUrl)
          reject(new Error('Canvas不可用'))
          return
        }
        ctx.drawImage(img, 0, 0)
        const jpegDataUrl = canvas.toDataURL('image/jpeg', 0.92)
        URL.revokeObjectURL(objectUrl)
        resolve(jpegDataUrl)
      } catch (err) {
        URL.revokeObjectURL(objectUrl)
        reject(err)
      }
    }

    img.onerror = () => {
      URL.revokeObjectURL(objectUrl)
      reject(new Error('图片解码失败'))
    }

    img.src = objectUrl
  })
}

export function useChat() {
  const userInput = ref('')
  const loading = ref(false)
  const currentPlant = ref(null)
  let pendingAbortController = null

  async function selectPlant(plant, messages, deviceId, currentSessionIdRef, loadSessionsFn) {
    currentPlant.value = plant
    messages.push({
      role: 'user',
      content: `查看${plant.name}的养护信息`
    })
    return getAIResponse(`查看${plant.name}的养护信息`, null, messages, deviceId, currentSessionIdRef, loadSessionsFn)
  }

  async function sendMessage(messages, deviceId, currentSessionIdRef, createNewSessionFn, scrollToBottom, loadSessionsFn) {
    if (!userInput.value.trim() || loading.value) return

    if (!currentSessionIdRef.value) {
      await createNewSessionFn(deviceId)
    }

    const message = userInput.value.trim()
    userInput.value = ''

    messages.push({ role: 'user', content: message })

    await scrollToBottom()
    return getAIResponse(message, null, messages, deviceId, currentSessionIdRef, loadSessionsFn, scrollToBottom)
  }

  async function handleImageUpload(file, messages, deviceId, currentSessionIdRef, scrollToBottom, loadSessionsFn) {
    const allowedTypes = ['image/jpeg', 'image/png']
    let imageBase64 = ''

    if (allowedTypes.includes(file.type)) {
      imageBase64 = await fileToDataUrl(file)
    } else {
      try {
        imageBase64 = await convertImageToJpegDataUrl(file)
        ElMessage.info('已自动将图片转换为JPEG格式进行识别')
      } catch (e) {
        ElMessage.error('该图片格式暂不支持自动转换，请上传 JPG/JPEG 或 PNG')
        return false
      }
    }

    messages.push({
      role: 'user',
      content: '请识别这株植物',
      image: imageBase64
    })

    await scrollToBottom()
    return getAIResponse('请识别这株植物', imageBase64, messages, deviceId, currentSessionIdRef, loadSessionsFn, scrollToBottom)
  }

  async function getAIResponse(message, imageBase64, messages, deviceId, currentSessionIdRef, loadSessionsFn, scrollToBottom) {
    if (pendingAbortController) {
      pendingAbortController.abort()
    }
    const controller = new AbortController()
    pendingAbortController = controller
    loading.value = true

    try {
      const response = await axios.post(`${API_BASE_URL}/api/chat`, {
        deviceId: deviceId,
        message: message,
        image: imageBase64,
        currentPlant: currentPlant.value,
        sessionId: currentSessionIdRef.value
      }, { signal: controller.signal })

      const aiMessage = { role: 'assistant', content: response.data.response }

      if (response.data.plantInfo) {
        aiMessage.plantInfo = response.data.plantInfo
        if (response.data.plantInfo.awaitingPlanConfirmation || response.data.plantInfo.id) {
          currentPlant.value = { ...response.data.plantInfo }
        }
      }
      if (response.data.carePlan) {
        aiMessage.carePlan = response.data.carePlan
        const syncKey = `planSynced_${deviceId}_${response.data.carePlan.plantName || ''}`
        if (localStorage.getItem(syncKey)) {
          aiMessage._syncedToCalendar = true
        }
      }
      if (response.data.weatherInfo) {
        aiMessage.weatherInfo = response.data.weatherInfo
      }

      messages.push(aiMessage)

      if (response.data.postProcessLog && response.data.postProcessLog.length > 0) {
        for (const log of response.data.postProcessLog) {
          ElMessage.success(log)
        }
      }

      if (scrollToBottom) await scrollToBottom()
      if (loadSessionsFn) await loadSessionsFn(deviceId)

      return {
        plants: response.data.plants,
        reminders: response.data.reminders,
        weatherInfo: response.data.weatherInfo,
        calendarSynced: !!response.data.carePlan && response.data.response && response.data.response.includes('日历日程')
      }
    } catch (error) {
      if (axios.isCancel(error) || error.name === 'CanceledError') {
        return
      }
      const status = error?.response?.status
      const detail = error?.response?.data?.detail
      let errorMessage = '获取响应失败,请检查后端服务是否启动'

      if (detail) {
        if (status === 400) {
          errorMessage = `请求错误: ${detail}`
        } else if (status === 502) {
          errorMessage = `植物识别服务异常: ${detail}`
        } else {
          errorMessage = `请求失败(${status || '未知状态'}): ${detail}`
        }
      } else if (error?.message) {
        errorMessage = `请求失败: ${error.message}`
      }

      ElMessage.error(errorMessage)
      console.error(error)
    } finally {
      loading.value = false
      if (pendingAbortController === controller) {
        pendingAbortController = null
      }
    }
  }

  return {
    userInput, loading, currentPlant,
    selectPlant, sendMessage, handleImageUpload, getAIResponse
  }
}
