import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'

export function useLtm() {
  const showLtm = ref(false)
  const ltmTab = ref('feedback')
  const feedbackMemories = ref([])
  const memoryIndexContent = ref('')
  const memoryIndexLoading = ref(false)
  const dailyLogs = ref([])
  const dailyLogsLoading = ref(false)
  const showAddFeedback = ref(false)
  const newFeedback = ref({ rule: '', why: '', howToApply: '', plantName: '' })

  function parseDailyLogsContent(content) {
    if (!content) return []
    const entries = []
    const sections = content.split(/(?=## \d{4}-\d{2}-\d{2})/)
    for (const section of sections) {
      const trimmed = section.trim()
      if (!trimmed) continue
      const dateMatch = trimmed.match(/^## (\d{4}-\d{2}-\d{2})/)
      const date = dateMatch ? dateMatch[1] : ''
      const body = dateMatch ? trimmed.substring(dateMatch[0].length).trim() : trimmed
      entries.push({ date, body: body.substring(0, 300) })
    }
    return entries
  }

  function toggleLtmPanel() {
    showLtm.value = !showLtm.value
  }

  async function loadFeedbackMemories(deviceId) {
    if (!deviceId) return
    try {
      const response = await axios.get(`${API_BASE_URL}/api/ltm/${deviceId}/feedback`)
      if (response.data.memories) {
        feedbackMemories.value = response.data.memories
      }
    } catch (error) {
      console.log('加载反馈记忆失败:', error)
      ElMessage.error('加载反馈记忆失败')
    }
  }

  async function loadMemoryIndex(deviceId) {
    if (!deviceId) return
    memoryIndexLoading.value = true
    try {
      const response = await axios.get(`${API_BASE_URL}/api/ltm/${deviceId}/index`)
      memoryIndexContent.value = response.data?.content || ''
    } catch (error) {
      console.log('加载记忆索引失败:', error)
      ElMessage.error('加载记忆索引失败')
    } finally {
      memoryIndexLoading.value = false
    }
  }

  async function loadDailyLogs(deviceId) {
    if (!deviceId) return
    dailyLogsLoading.value = true
    try {
      const response = await axios.get(`${API_BASE_URL}/api/ltm/${deviceId}/daily/recent?days=7`)
      const content = response.data?.content || ''
      dailyLogs.value = parseDailyLogsContent(content)
    } catch (error) {
      console.log('加载每日日志失败:', error)
      ElMessage.error('加载每日日志失败')
    } finally {
      dailyLogsLoading.value = false
    }
  }

  async function submitFeedback(deviceId) {
    if (!newFeedback.value.rule || !newFeedback.value.why || !newFeedback.value.howToApply) {
      ElMessage.warning('请填写规则、原因和应用场景')
      return
    }
    try {
      await axios.post(`${API_BASE_URL}/api/ltm/${deviceId}/feedback`, {
        rule: newFeedback.value.rule,
        why: newFeedback.value.why,
        howToApply: newFeedback.value.howToApply,
        source: 'user_correction',
        plantName: newFeedback.value.plantName || null
      })
      ElMessage.success('养护经验已保存到长期记忆')
      showAddFeedback.value = false
      newFeedback.value = { rule: '', why: '', howToApply: '', plantName: '' }
      await loadFeedbackMemories(deviceId)
    } catch (error) {
      ElMessage.error('保存失败')
      console.error(error)
    }
  }

  return {
    showLtm, ltmTab, feedbackMemories, memoryIndexContent, memoryIndexLoading,
    dailyLogs, dailyLogsLoading, showAddFeedback, newFeedback,
    toggleLtmPanel, loadFeedbackMemories, loadMemoryIndex, loadDailyLogs, submitFeedback
  }
}
