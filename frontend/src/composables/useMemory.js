import { ref, nextTick } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'
import { fileToDataUrl } from './useUtils.js'

export function useMemory() {
  const sessions = ref([])
  const currentSessionId = ref(null)
  const plants = ref([])
  const messages = ref([])
  const messagesContainer = ref(null)

  const showEditDialog = ref(false)
  const editingPlant = ref(null)
  const editForm = ref({ name: '', image: '' })

  async function loadMemory(deviceId) {
    try {
      const response = await axios.get(`${API_BASE_URL}/api/memory/${deviceId}`)
      if (response.data.plants) {
        console.log('植物数据:', response.data.plants)
        plants.value = response.data.plants
      }
      if (response.data.currentSessionId) {
        currentSessionId.value = response.data.currentSessionId
      }
      if (currentSessionId.value) {
        try {
          const sessionResp = await axios.get(`${API_BASE_URL}/api/memory/${deviceId}/sessions/${currentSessionId.value}`)
          if (sessionResp.data.session) {
            messages.value = sessionResp.data.session.messages || []
          }
        } catch {
          messages.value = response.data.conversationHistory || []
        }
      } else {
        messages.value = response.data.conversationHistory || []
      }
      await nextTick()
      await scrollToBottom()
      await loadSessions(deviceId)
    } catch (error) {
      console.log('首次访问,暂无记忆数据')
    }
  }

  async function loadSessions(deviceId) {
    try {
      const response = await axios.get(`${API_BASE_URL}/api/memory/${deviceId}/sessions`)
      if (response.data.sessions) {
        sessions.value = response.data.sessions
      }
    } catch (error) {
      console.log('加载会话列表失败:', error)
    }
  }

  async function createNewSession(deviceId, title = null) {
    try {
      const response = await axios.post(`${API_BASE_URL}/api/memory/${deviceId}/sessions`, title ? { title } : {})
      if (response.data.session) {
        currentSessionId.value = response.data.session.id
        messages.value = []
        await loadSessions(deviceId)
      }
    } catch (error) {
      ElMessage.error('创建对话失败')
    }
  }

  async function switchToSession(sessionId, deviceId) {
    try {
      await axios.put(`${API_BASE_URL}/api/memory/${deviceId}/sessions/${sessionId}/current`)
      currentSessionId.value = sessionId
      const response = await axios.get(`${API_BASE_URL}/api/memory/${deviceId}/sessions/${sessionId}`)
      if (response.data.session) {
        messages.value = response.data.session.messages || []
        await nextTick()
        await scrollToBottom()
      }
    } catch (error) {
      ElMessage.error('切换对话失败')
    }
  }

  async function deleteSession(sessionId, deviceId) {
    try {
      await ElMessageBox.confirm('确定删除此对话？', '删除确认', { type: 'warning' })
      await axios.delete(`${API_BASE_URL}/api/memory/${deviceId}/sessions/${sessionId}`)
      if (currentSessionId.value === sessionId) {
        currentSessionId.value = null
        messages.value = []
      }
      await loadSessions(deviceId)
      ElMessage.success('对话已删除')
    } catch (error) {
      if (error !== 'cancel') {
        ElMessage.error('删除失败')
      }
    }
  }

  function openEditDialog(plant) {
    editingPlant.value = plant
    editForm.value = { name: plant.name, image: plant.image || '' }
    showEditDialog.value = true
  }

  async function handleAvatarUpload(file) {
    const imageBase64 = await fileToDataUrl(file)
    editForm.value.image = imageBase64
    return false
  }

  async function savePlantEdit(deviceId, currentPlant, onAfterSave) {
    if (!editForm.value.name.trim()) {
      ElMessage.warning('请输入植物名称')
      return
    }
    try {
      const nameChanged = editForm.value.name !== editingPlant.value.name
      await axios.put(`${API_BASE_URL}/api/memory/${deviceId}/plants/${editingPlant.value.id}`, {
        name: editForm.value.name,
        image: editForm.value.image
      })
      ElMessage.success('植物信息已更新')
      showEditDialog.value = false
      if (currentPlant && currentPlant.value && currentPlant.value.id === editingPlant.value.id) {
        currentPlant.value = { ...currentPlant.value, name: editForm.value.name, image: editForm.value.image }
      }
      await loadMemory(deviceId)
      if (nameChanged && onAfterSave) {
        await onAfterSave()
      }
    } catch (error) {
      ElMessage.error('保存失败')
      console.error(error)
    }
  }

  async function deletePlant(plant, deviceId, currentPlant, onAfterDelete) {
    try {
      await ElMessageBox.confirm(
        `确定要删除植物"${plant.name}"吗？`,
        '删除确认',
        { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
      )
      await axios.delete(`${API_BASE_URL}/api/memory/${deviceId}/plants/${plant.id}`)
      ElMessage.success('植物已删除')
      if (currentPlant && currentPlant.value && currentPlant.value.id === plant.id) {
        currentPlant.value = null
      }
      await loadMemory(deviceId)
      if (onAfterDelete) await onAfterDelete()
    } catch (error) {
      if (error !== 'cancel') {
        ElMessage.error('删除失败')
        console.error(error)
      }
    }
  }

  async function scrollToBottom() {
    await nextTick()
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = messagesContainer.value.scrollHeight
    }
  }

  async function scrollToTop() {
    await nextTick()
    if (messagesContainer.value) {
      messagesContainer.value.scrollTop = 0
    }
  }

  return {
    sessions, currentSessionId, plants, messages, messagesContainer,
    showEditDialog, editingPlant, editForm,
    loadMemory, loadSessions, createNewSession, switchToSession, deleteSession,
    openEditDialog, handleAvatarUpload, savePlantEdit, deletePlant,
    scrollToBottom, scrollToTop
  }
}
