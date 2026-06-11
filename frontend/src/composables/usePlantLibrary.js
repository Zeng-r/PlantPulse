import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'

export function usePlantLibrary() {
  const plants = ref([])
  const categories = ref([])
  const stats = ref({})
  const loading = ref(false)
  const activeTab = ref('全部')
  const activeStatus = ref('全部')
  const activeCategory = ref('')
  const showDetail = ref(false)
  const detailPlant = ref(null)
  const showAddPlant = ref(false)
  const addPlantStep = ref(0)
  const addPlantForm = ref({
    image: '', name: '', category1: '', category2: '', location: '',
    dateOffset: 0, tasks: []
  })

  async function loadPlants(deviceId, tab = '全部', status = '全部', category = '') {
    if (!deviceId) return
    loading.value = true
    try {
      const params = {}
      if (tab === '植物') params.tab = 'plants'
      else if (tab === '设备') params.tab = 'devices'
      if (status !== '全部') params.status = status === '缺水' ? 'urgent' : 'pending'
      if (category) params.category = category
      const res = await axios.get(`${API_BASE_URL}/api/plants-library/${deviceId}`, { params })
      plants.value = res.data?.data?.plants || []
      categories.value = res.data?.data?.categories || []
      stats.value = res.data?.data?.stats || {}
    } catch (e) {
      console.log('植物库加载失败:', e)
      ElMessage.error('植物库加载失败')
    } finally {
      loading.value = false
    }
  }

  function openDetail(plant) {
    detailPlant.value = plant
    showDetail.value = true
  }

  function closeDetail() {
    detailPlant.value = null
    showDetail.value = false
  }

  function openAddPlant() {
    addPlantStep.value = 0
    addPlantForm.value = { image: '', name: '', confidence: 0, category1: '', category2: '', location: '', dateOffset: 0, tasks: [] }
    showAddPlant.value = true
  }

  function closeAddPlant() {
    showAddPlant.value = false
  }

  function nextStep() {
    if (addPlantStep.value < 1) addPlantStep.value++
  }

  function prevStep() {
    if (addPlantStep.value > 0) addPlantStep.value--
  }

  function addTask() {
    addPlantForm.value.tasks.push({ type: 'water', frequency: '7天', nextTime: '' })
  }

  function removeTask(idx) {
    addPlantForm.value.tasks.splice(idx, 1)
  }

  async function submitNewPlant(deviceId) {
    const f = addPlantForm.value
    if (!f.name) { ElMessage.warning('请输入植物名称'); return }
    try {
      await axios.post(`${API_BASE_URL}/api/memory/${deviceId}/plant`, {
        name: f.name,
        image: f.image || '',
        category: f.category1,
        subCategory: f.category2,
        location: f.location,
        dateOffset: f.dateOffset,
        tasks: f.tasks,
      })
      ElMessage.success('添加成功')
      closeAddPlant()
      await loadPlants(deviceId, activeTab.value, activeStatus.value, activeCategory.value)
    } catch (e) {
      ElMessage.error('添加失败')
    }
  }

  const categoryOptions = computed(() => [
    { name: '食虫植物', icon: '🪴' },
    { name: '微景观/雨林缸', icon: '🌿' },
    { name: '兰花/蕨类', icon: '🌺' },
    { name: '多肉/块根', icon: '🌵' },
    { name: '秋海棠', icon: '🌸' },
    { name: '天南星科', icon: '🍃' },
    { name: '非洲堇/苦苣苔', icon: '💐' },
    { name: '设备', icon: '📡' },
  ])

  const tabs = ref(['全部', '植物', '设备'])
  const statusOptions = ref(['全部', '急需', '待办', '缺水'])

  const waterCount = computed(() => stats.value?.needsWater || 0)

  return {
    plants, categories, stats, loading,
    activeTab, activeStatus, activeCategory,
    showDetail, detailPlant,
    showAddPlant, addPlantStep, addPlantForm,
    loadPlants, openDetail, closeDetail,
    openAddPlant, closeAddPlant, nextStep, prevStep,
    addTask, removeTask, submitNewPlant,
    categoryOptions, tabs, statusOptions, waterCount,
  }
}
