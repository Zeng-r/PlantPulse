import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'

export function useAlbum() {
  const entries = ref([])
  const loading = ref(false)
  const viewMode = ref('timeline')  // 'timeline' | 'grid' | 'compare'
  const filterTag = ref('')
  const selectedForCompare = ref([])  // up to 2 entry IDs
  const compareResult = ref(null)
  const compareLoading = ref(false)

  const api = (deviceId, plantId) => `${API_BASE_URL}/api/album/${deviceId}/${plantId}`

  async function loadEntries(deviceId, plantId) {
    if (!deviceId || !plantId) return
    loading.value = true
    try {
      const params = {}
      if (filterTag.value) params.tag = filterTag.value
      const res = await axios.get(`${api(deviceId, plantId)}/entries`, { params })
      entries.value = res.data?.entries || []
    } catch (e) {
      console.log('加载相册失败:', e)
      entries.value = []
    } finally {
      loading.value = false
    }
  }

  async function uploadPhoto(deviceId, plantId, image, opts = {}) {
    if (!deviceId || !plantId || !image) return null
    loading.value = true
    try {
      const res = await axios.post(`${api(deviceId, plantId)}/upload`, {
        image,
        notes: opts.notes || '',
        heightCm: opts.heightCm ?? null,
        leafCount: opts.leafCount ?? null,
      })
      if (res.data?.success) {
        ElMessage.success('照片已添加' + (res.data.entry?.healthScore != null ? '，AI 分析完成' : ''))
        await loadEntries(deviceId, plantId)
        return res.data.entry
      }
      return null
    } catch (e) {
      ElMessage.error('上传失败')
      return null
    } finally {
      loading.value = false
    }
  }

  async function deleteEntry(deviceId, plantId, entryId) {
    if (!deviceId || !plantId || !entryId) return false
    try {
      const res = await axios.delete(`${api(deviceId, plantId)}/entries/${entryId}`)
      if (res.data?.success) {
        ElMessage.success('已删除')
        selectedForCompare.value = selectedForCompare.value.filter(id => id !== entryId)
        await loadEntries(deviceId, plantId)
        return true
      }
      return false
    } catch (e) {
      ElMessage.error('删除失败')
      return false
    }
  }

  async function reanalyzeEntry(deviceId, plantId, entryId) {
    if (!deviceId || !plantId || !entryId) return null
    loading.value = true
    try {
      const res = await axios.post(`${api(deviceId, plantId)}/entries/${entryId}/reanalyze`)
      if (res.data?.success) {
        ElMessage.success('AI 分析完成')
        await loadEntries(deviceId, plantId)
        return res.data.entry
      }
      return null
    } catch (e) {
      ElMessage.error('AI 分析失败，请检查 API Key 配置')
      return null
    } finally {
      loading.value = false
    }
  }

  async function updateEntry(deviceId, plantId, entryId, data) {
    if (!deviceId || !plantId || !entryId) return null
    try {
      const res = await axios.put(`${api(deviceId, plantId)}/entries/${entryId}`, {
        notes: data.notes ?? null,
        heightCm: data.heightCm ?? null,
        leafCount: data.leafCount ?? null,
      })
      if (res.data?.success) {
        ElMessage.success('已更新')
        await loadEntries(deviceId, plantId)
        return res.data.entry
      }
      return null
    } catch (e) {
      ElMessage.error('更新失败')
      return null
    }
  }

  async function comparePhotos(deviceId, plantId, entryId1, entryId2, useAI = false) {
    if (!deviceId || !plantId || !entryId1 || !entryId2) return null
    compareLoading.value = true
    try {
      const res = await axios.post(`${api(deviceId, plantId)}/compare`, {
        entryId1, entryId2, useAI,
      })
      if (res.data?.success) {
        compareResult.value = res.data
        return res.data
      }
      return null
    } catch (e) {
      ElMessage.error('对比失败')
      return null
    } finally {
      compareLoading.value = false
    }
  }

  function toggleCompareSelect(entryId) {
    if (selectedForCompare.value.includes(entryId)) {
      selectedForCompare.value = selectedForCompare.value.filter(id => id !== entryId)
    } else if (selectedForCompare.value.length < 2) {
      selectedForCompare.value.push(entryId)
    }
  }

  function clearCompare() {
    selectedForCompare.value = []
    compareResult.value = null
  }

  const filteredEntries = computed(() => {
    if (!filterTag.value) return entries.value
    return entries.value.filter(e => (e.autoTags || []).includes(filterTag.value))
  })

  const availableTags = computed(() => {
    const tags = new Set()
    for (const e of entries.value) {
      for (const t of (e.autoTags || [])) {
        tags.add(t)
      }
    }
    return [...tags]
  })

  return {
    entries, loading, viewMode, filterTag,
    selectedForCompare, compareResult, compareLoading,
    filteredEntries, availableTags,
    loadEntries, uploadPhoto, deleteEntry, updateEntry, reanalyzeEntry,
    comparePhotos, toggleCompareSelect, clearCompare,
  }
}
