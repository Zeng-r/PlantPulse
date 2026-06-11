<template>
  <div class="calendar-view-container">
    <CareCalendar
      :deviceId="deviceStore.deviceId"
      :plants="plantStore.plants"
    />
  </div>
</template>

<script setup>
import { watch } from 'vue'
import { useDeviceStore } from '../stores/device.js'
import { usePlantStore } from '../stores/plants.js'
import CareCalendar from '../components/CareCalendar.vue'

const deviceStore = useDeviceStore()
const plantStore = usePlantStore()

watch(() => deviceStore.deviceId, (id) => {
  if (id) plantStore.loadPlants(id)
}, { immediate: true })

watch(() => deviceStore.calendarVersion, () => {
  if (deviceStore.deviceId) plantStore.loadPlants(deviceStore.deviceId)
})
</script>

<style scoped>
.calendar-view-container {
  flex: 1;
  overflow-y: auto;
}
</style>
