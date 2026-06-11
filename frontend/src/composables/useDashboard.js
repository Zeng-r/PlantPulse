import { ref, computed } from 'vue'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'
import { actionLabel, formatTaskDate } from './useUtils.js'

export function useDashboard() {
  const dashboardData = ref(null)
  const loading = ref(false)
  const selectedCategory = ref('全部')
  const selectedAction = ref('全部')
  const indoorTemp = ref(null)
  const indoorHumidity = ref(null)
  const indoorLightLevel = ref(null)

  async function loadIndoorEnvironment(deviceId) {
    if (!deviceId) return
    try {
      const res = await axios.get(`${API_BASE_URL}/api/environment/${deviceId}`)
      const env = res.data?.environment || {}
      if (env.temperature != null) indoorTemp.value = env.temperature
      if (env.humidity != null) indoorHumidity.value = env.humidity
      if (env.lightLevel) indoorLightLevel.value = env.lightLevel
    } catch {}
  }

  async function updateIndoorEnvironment(deviceId, data) {
    if (!deviceId) return
    try {
      await axios.put(`${API_BASE_URL}/api/environment/${deviceId}`, data)
      if (data.temperature != null) indoorTemp.value = data.temperature
      if (data.humidity != null) indoorHumidity.value = data.humidity
      if (data.lightLevel) indoorLightLevel.value = data.lightLevel
    } catch {}
  }

  async function loadDashboard(deviceId) {
    if (!deviceId) return
    loading.value = true
    try {
      const res = await axios.get(`${API_BASE_URL}/api/dashboard/${deviceId}`)
      dashboardData.value = res.data?.data || null
    } catch (e) {
      console.log('Dashboard加载失败:', e)
    } finally {
      loading.value = false
    }
  }

  const summary = computed(() => dashboardData.value?.summary || {})
  const weather = computed(() => dashboardData.value?.weather || null)
  const city = computed(() => dashboardData.value?.city || '')
  const overdueTasks = computed(() => (dashboardData.value?.overdueTasks || []))
  const upcomingTasks = computed(() => (dashboardData.value?.upcomingTasks || []))
  const actionCounts = computed(() => dashboardData.value?.actionCounts || {})
  const plantCategories = computed(() => dashboardData.value?.plantCategories || [])
  const allPlants = computed(() => dashboardData.value?.plants || [])
  const careRecords = computed(() => dashboardData.value?.careRecords || [])

  const categoryOptions = computed(() => [
    { name: '全部', count: allPlants.value.length },
    ...plantCategories.value,
  ])

  const actionOptions = computed(() => {
    const counts = actionCounts.value
    const entries = [
      { name: '浇水', count: counts.water || 0, action: 'water' },
      { name: '施肥', count: counts.fertilize || 0, action: 'fertilize' },
      { name: '换盆', count: counts.repot || 0, action: 'repot' },
    ]
    const visible = entries.filter(e => e.count > 0)
    const total = visible.reduce((s, e) => s + e.count, 0)
    return [
      { name: '全部', count: total, action: '' },
      ...visible,
    ]
  })

  const todayTasks = computed(() => {
    const todayStr = new Date().toISOString().substring(0, 10)
    return [...overdueTasks.value, ...upcomingTasks.value].filter(t => {
      const sa = t.scheduledAt || ''
      return sa.startsWith(todayStr) || t.daysLeft === 0
    })
  })

  const todaySummary = computed(() => {
    const tasks = todayTasks.value
    if (!tasks.length) return null
    const actionLabels = { water: '浇水', fertilize: '施肥', repot: '换盆' }
    const items = tasks.map(t => `${actionLabels[t.action] || t.action}·${t.plantName || ''}`)
    return { count: tasks.length, items }
  })

  const statsCards = computed(() => {
    const s = summary.value
    return {
      totalPlants: s.totalPlants || allPlants.value.length || 0,
      monthCareCount: s.monthCareCount || 0,
      streakDays: s.streakDays || 0,
    }
  })

  const filteredUpcoming = computed(() => {
    let tasks = upcomingTasks.value
    if (selectedAction.value !== '全部') {
      const actionMap = { '浇水': 'water', '施肥': 'fertilize', '换盆': 'repot' }
      const target = actionMap[selectedAction.value]
      if (target) tasks = tasks.filter(t => t.action === target)
    }
    if (selectedCategory.value !== '全部') {
      tasks = tasks.filter(t => t.plantCategory === selectedCategory.value)
    }
    return tasks
  })

  const filteredOverdue = computed(() => {
    let tasks = overdueTasks.value
    if (selectedAction.value !== '全部') {
      const actionMap = { '浇水': 'water', '施肥': 'fertilize', '换盆': 'repot' }
      const target = actionMap[selectedAction.value]
      if (target) tasks = tasks.filter(t => t.action === target)
    }
    if (selectedCategory.value !== '全部') {
      tasks = tasks.filter(t => t.plantCategory === selectedCategory.value)
    }
    return tasks
  })

  const filteredPlantsByCategory = computed(() => {
    if (selectedCategory.value === '全部') return allPlants.value
    return allPlants.value.filter(p => p.category === selectedCategory.value)
  })

  const humidityTip = computed(() => {
    const h = indoorHumidity.value
    if (h < 30) return '您这湿度，猪笼草渴得想喝奶茶了 ☕'
    if (h < 45) return '湿度偏低，秋海棠在偷偷抹眼泪 😢'
    if (h <= 65) return '湿度刚好，植物们表示很满意 👍'
    if (h <= 80) return '湿度偏高，注意通风别让霉菌开派对 🎉'
    return '湿度过高！快开窗，不然蘑菇要长出来了 🍄'
  })

  return {
    dashboardData, loading, loadDashboard,
    summary, weather, city, overdueTasks, upcomingTasks,
    actionCounts, plantCategories, allPlants, careRecords,
    categoryOptions, actionOptions,
    selectedCategory, selectedAction,
    filteredUpcoming, filteredOverdue, filteredPlantsByCategory,
    todayTasks, todaySummary, statsCards,
    indoorTemp, indoorHumidity, indoorLightLevel, humidityTip,
    loadIndoorEnvironment, updateIndoorEnvironment,
    actionLabel, formatTaskDate,
  }
}
