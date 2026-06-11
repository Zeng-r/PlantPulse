<template>
  <div class="plant-library-view" style="flex:1;overflow-y:auto;">
    <div class="search-bar" v-if="libPlants.length > 0">
      <el-input
        v-model="searchQuery"
        placeholder="搜索植物名称、科属..."
        size="small"
        clearable
        :prefix-icon="Search"
        style="max-width: 300px;"
      />
    </div>
    <PlantLibrary
      :plants="filteredPlants"
      :stats="libStats"
      :loading="libLoading"
      :activeTab="libActiveTab"
      :activeStatus="libActiveStatus"
      :activeCategory="libActiveCategory"
      :showDetail="libShowDetail"
      :detailPlant="libDetailPlant"
      :categoryOptions="libCategoryOptions"
      :tabs="libTabs"
      :statusOptions="libStatusOptions"
      :waterCount="libWaterCount"
      :deviceId="deviceStore.deviceId"
      @updateTab="onUpdateTab"
      @updateStatus="onUpdateStatus"
      @updateCategory="onUpdateCategory"
      @openDetail="libOpenDetail"
      @closeDetail="libShowDetail = false"
      @openAddPlant="openAddPlant"
      @quickWater="onQuickWater"
      @editLocation="onEditLocation"
      @viewRecords="onViewRecords"
      @refresh="onPlantRefresh"
    />
    <AddPlant
      v-if="libShowAddPlant"
      :show="libShowAddPlant"
      :step="libAddPlantStep"
      :form="libAddPlantForm"
      @close="libShowAddPlant = false"
      @nextStep="nextStep"
      @prevStep="prevStep"
      @submit="onSubmitPlant"
    />

    <!-- 位置编辑弹窗 -->
    <el-dialog v-model="editLocationShow" title="设置位置" width="360px" append-to-body>
      <div class="location-presets">
        <span
          v-for="loc in locationPresetOptions"
          :key="loc"
          class="location-preset-tag"
          :class="{ active: editLocationVal === loc }"
          @click="editLocationVal = loc"
        >{{ loc }}</span>
      </div>
      <el-input v-model="editLocationVal" placeholder="自定义位置" style="margin-top:12px;" />
      <template #footer>
        <el-button @click="editLocationShow = false">取消</el-button>
        <el-button type="primary" @click="onSaveLocation">保存</el-button>
      </template>
    </el-dialog>

    <!-- 养护记录弹窗 -->
    <el-dialog v-model="recordsShow" :title="(recordsPlant?.name || '植物') + ' 养护记录'" width="520px" append-to-body>
      <div v-if="recordsLoading" style="text-align:center;padding:20px;color:#909399;">加载中...</div>
      <div v-else-if="recordsList.length === 0" style="text-align:center;padding:20px;color:#c0c4cc;">暂无养护记录</div>
      <div v-else class="records-timeline">
        <div v-for="r in recordsList" :key="r.timestamp" class="records-tl-row">
          <span class="records-tl-dot" :class="'dot-' + r.action"></span>
          <span class="records-tl-action">{{ { water: '浇水', fertilize: '施肥', repot: '换盆', prune: '修剪' }[r.action] || r.action }}</span>
          <span class="records-tl-time">{{ formatRecordTime(r.timestamp) }}</span>
          <span class="records-tl-notes" v-if="r.notes">{{ r.notes }}</span>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Search } from '@element-plus/icons-vue'
import { useDeviceStore } from '../stores/device.js'
import { usePlantStore } from '../stores/plants.js'
import { usePlantLibrary } from '../composables/usePlantLibrary.js'
import http from '../api/http.js'
import PlantLibrary from '../components/PlantLibrary.vue'
import AddPlant from '../components/AddPlant.vue'

const deviceStore = useDeviceStore()
const plantStore = usePlantStore()

const searchQuery = ref('')

const filteredPlants = computed(() => {
  const q = searchQuery.value.trim().toLowerCase()
  if (!q) return libPlants.value
  return libPlants.value.filter(p =>
    p.name?.toLowerCase().includes(q) ||
    p.species?.toLowerCase().includes(q) ||
    p.family?.toLowerCase().includes(q) ||
    p.genus?.toLowerCase().includes(q) ||
    p.location?.toLowerCase().includes(q)
  )
})

const {
  plants: libPlants, stats: libStats, loading: libLoading,
  activeTab: libActiveTab, activeStatus: libActiveStatus, activeCategory: libActiveCategory,
  showDetail: libShowDetail, detailPlant: libDetailPlant,
  showAddPlant: libShowAddPlant, addPlantStep: libAddPlantStep, addPlantForm: libAddPlantForm,
  loadPlants, openDetail: libOpenDetail,
  openAddPlant, closeAddPlant, nextStep, prevStep,
  submitNewPlant,
  categoryOptions: libCategoryOptions, tabs: libTabs, statusOptions: libStatusOptions, waterCount: libWaterCount,
} = usePlantLibrary()

function onUpdateTab(t) { libActiveTab.value = t; loadPlants(deviceStore.deviceId, t, libActiveStatus.value, libActiveCategory.value) }
function onUpdateStatus(s) { libActiveStatus.value = s; loadPlants(deviceStore.deviceId, libActiveTab.value, s, libActiveCategory.value) }
function onUpdateCategory(c) { libActiveCategory.value = c; loadPlants(deviceStore.deviceId, libActiveTab.value, libActiveStatus.value, c) }

function onQuickWater(p) {
  if (!p?.id || !deviceStore.deviceId) return
  http.post(`/api/memory/${deviceStore.deviceId}/care-record`, {
    plantId: p.id, action: 'water', notes: '快速浇水'
  }).then((res) => {
    const tasks = res?.completedTasks || 0
    const extra = tasks > 0 ? `，已同步完成 ${tasks} 个浇水日程` : ''
    ElMessage.success(`${p.name} 浇水已记录${extra}`)
    loadPlants(deviceStore.deviceId, libActiveTab.value, libActiveStatus.value, libActiveCategory.value)
    plantStore.loadPlants(deviceStore.deviceId)
  }).catch(() => { ElMessage.error('浇水记录失败') })
}

function onSubmitPlant() {
  submitNewPlant(deviceStore.deviceId).then(() => {
    plantStore.loadPlants(deviceStore.deviceId)
  })
}

async function onPlantRefresh() {
  await loadPlants(deviceStore.deviceId, libActiveTab.value, libActiveStatus.value, libActiveCategory.value)
  // 刷新后重新绑定当前查看的植物，让新数据即时显示
  if (libDetailPlant.value) {
    const updated = libPlants.value.find(p => p.id === libDetailPlant.value.id)
    if (updated) libDetailPlant.value = updated
  }
}

// 位置编辑
const locationPresetOptions = ['室内', '阳台', '客厅', '卧室', '书房', '窗台', '庭院', '办公室']
const editLocationShow = ref(false)
const editLocationVal = ref('')
const editLocationPlant = ref(null)

function onEditLocation(p) {
  editLocationPlant.value = p
  editLocationVal.value = p.location || ''
  editLocationShow.value = true
}

async function onSaveLocation() {
  const p = editLocationPlant.value
  if (!p?.id || !deviceStore.deviceId) return
  try {
    await http.put(`/api/memory/${deviceStore.deviceId}/plants/${p.id}`, { location: editLocationVal.value })
    ElMessage.success('位置已更新')
    editLocationShow.value = false
    loadPlants(deviceStore.deviceId, libActiveTab.value, libActiveStatus.value, libActiveCategory.value)
    plantStore.loadPlants(deviceStore.deviceId)
  } catch { ElMessage.error('位置更新失败') }
}

// 养护记录
const recordsShow = ref(false)
const recordsPlant = ref(null)
const recordsList = ref([])
const recordsLoading = ref(false)

function onViewRecords(p) {
  recordsPlant.value = p
  recordsList.value = []
  recordsShow.value = true
  recordsLoading.value = true
  http.get(`/api/memory/${deviceStore.deviceId}`).then(res => {
    const allRecords = res?.careRecords || []
    recordsList.value = allRecords.filter(r => r.plantId === p.id || r.plantName === p.name).sort((a, b) => new Date(b.timestamp) - new Date(a.timestamp))
  }).catch(() => { ElMessage.error('获取养护记录失败') }).finally(() => { recordsLoading.value = false })
}

function formatRecordTime(ts) {
  if (!ts) return ''
  try {
    const d = new Date(ts)
    return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`
  } catch { return '' }
}

watch(() => deviceStore.deviceId, (id) => {
  if (id) loadPlants(id, libActiveTab.value, libActiveStatus.value, libActiveCategory.value)
}, { immediate: true })
</script>

<style scoped>
.search-bar {
  padding: 12px 20px;
  background: var(--bg-secondary);
  border-bottom: 1px solid var(--border-light);
}

.location-presets { display: flex; flex-wrap: wrap; gap: 8px; }
.location-preset-tag {
  padding: 6px 14px;
  border-radius: 16px;
  font-size: 13px;
  cursor: pointer;
  background: #f5f7fa;
  color: #606266;
  transition: all 0.2s;
}
.location-preset-tag:hover { background: #ecf5ff; color: #409eff; }
.location-preset-tag.active { background: #409eff; color: white; }

.records-timeline { max-height: 400px; overflow-y: auto; }
.records-tl-row {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 0;
  border-bottom: 1px solid #f2f3f5;
}
.records-tl-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}
.dot-water { background: #409eff; }
.dot-fertilize { background: #67c23a; }
.dot-repot { background: #e6a23c; }
.dot-prune { background: #909399; }
.records-tl-action { font-weight: 600; font-size: 13px; color: #303133; }
.records-tl-time { font-size: 12px; color: #909399; }
.records-tl-notes { font-size: 12px; color: #c0c4cc; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
