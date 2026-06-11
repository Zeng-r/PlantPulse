<template>
  <div class="dashboard-view-container" v-loading="dashLoading">
    <Dashboard
      :weather="weatherStore.weatherNow"
      :city="weatherStore.weatherNow?.city || ''"
      :indoorTemp="indoorTemp"
      :indoorHumidity="indoorHumidity"
      :humidityTip="humidityTip"
      :categoryOptions="dashboardCategoryOptions"
      :actionOptions="dashboardActionOptions"
      :selectedCategory="dashboardSelectedCategory"
      :selectedAction="dashboardSelectedAction"
      :filteredOverdue="dashboardFilteredOverdue"
      :filteredUpcoming="dashboardFilteredUpcoming"
      :todaySummary="dashboardTodaySummary"
      :statsCards="dashboardStatsCards"
      @update:selectedCategory="dashboardSelectedCategory = $event"
      @update:selectedAction="dashboardSelectedAction = $event"
      @handleOverdue="onHandleOverdue"
      @goToCalendar="onGoToCalendar"
      @saveEnv="onSaveEnv"
    />
  </div>
</template>

<script setup>
import { watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useDeviceStore } from '../stores/device.js'
import { useWeatherStore } from '../stores/weather.js'
import { useDashboard } from '../composables/useDashboard.js'
import http from '../api/http.js'
import Dashboard from '../components/Dashboard.vue'

const router = useRouter()
const deviceStore = useDeviceStore()
const weatherStore = useWeatherStore()

const {
  loading: dashLoading,
  categoryOptions: dashboardCategoryOptions,
  actionOptions: dashboardActionOptions,
  selectedCategory: dashboardSelectedCategory,
  selectedAction: dashboardSelectedAction,
  filteredOverdue: dashboardFilteredOverdue,
  filteredUpcoming: dashboardFilteredUpcoming,
  todaySummary: dashboardTodaySummary,
  statsCards: dashboardStatsCards,
  indoorTemp, indoorHumidity, humidityTip,
  loadDashboard, loadIndoorEnvironment, updateIndoorEnvironment,
} = useDashboard()

function onHandleOverdue(task) {
  if (!deviceStore.deviceId || !task.eventId || !task.scheduledAt) return
  http.post(`/api/calendar/${deviceStore.deviceId}/events/${task.eventId}/complete-occurrence`, {
    occurrenceTime: task.scheduledAt,
  }).then(() => {
    ElMessage.success('已标记完成')
    deviceStore.bumpDashboard()
    deviceStore.bumpCalendar()
  }).catch(() => {
    ElMessage.error('操作失败')
  })
}

function onGoToCalendar() {
  router.push('/calendar')
}

function onSaveEnv(data) {
  if (!deviceStore.deviceId) return
  updateIndoorEnvironment(deviceStore.deviceId, data)
}

watch(() => deviceStore.deviceId, (id) => {
  if (id) {
    loadDashboard(id)
    loadIndoorEnvironment(id)
  }
}, { immediate: true })

watch(() => deviceStore.dashboardVersion, () => {
  if (deviceStore.deviceId) {
    loadDashboard(deviceStore.deviceId)
    loadIndoorEnvironment(deviceStore.deviceId)
  }
})
</script>

<style scoped>
.dashboard-view-container {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
}
</style>
