import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import http from '../api/http.js'

export const usePlantStore = defineStore('plants', () => {
  const plants = ref([])
  const loading = ref(false)

  const activePlants = computed(() => plants.value.filter(p => !p.archived))
  const plantMap = computed(() => {
    const map = {}
    plants.value.forEach(p => { map[p.id] = p })
    return map
  })

  async function loadPlants(deviceId) {
    if (!deviceId) return
    loading.value = true
    try {
      const data = await http.get(`/api/memory/${deviceId}`)
      plants.value = data?.plants || data?.memory?.plants || []
    } catch (e) {
      console.log('加载植物列表失败:', e)
    } finally {
      loading.value = false
    }
  }

  async function addPlant(deviceId, plantData) {
    const response = await http.post(`/api/memory/${deviceId}/plants`, plantData)
    await loadPlants(deviceId)
    return response
  }

  async function updatePlant(deviceId, plantId, plantData) {
    const response = await http.put(`/api/memory/${deviceId}/plants/${plantId}`, plantData)
    await loadPlants(deviceId)
    return response
  }

  async function deletePlant(deviceId, plantId) {
    const response = await http.delete(`/api/memory/${deviceId}/plants/${plantId}`)
    await loadPlants(deviceId)
    return response
  }

  function getPlantById(id) {
    return plants.value.find(p => p.id === id) || null
  }

  return { plants, loading, activePlants, plantMap, loadPlants, addPlant, updatePlant, deletePlant, getPlantById }
})
