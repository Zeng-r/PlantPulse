<template>
  <div id="app">
    <el-container>
      <el-header>
        <div class="header-content">
          <h1>植物养护助手</h1>
          <div class="header-nav">
            <span
              v-for="tab in navTabs"
              :key="tab.key"
              class="nav-tab"
              :class="{ active: isActiveRoute(tab.key) }"
              @click="navigateTo(tab.key)"
            >{{ tab.label }}</span>
          </div>
          <div class="header-right">
            <el-tag size="small" type="info" v-if="deviceStore.deviceId">
              设备ID: {{ deviceStore.deviceId.substring(0, 8) }}...
            </el-tag>
          </div>
        </div>
      </el-header>
      <router-view />
    </el-container>
  </div>
</template>

<script setup>
import { onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useDeviceStore } from './stores/device.js'

const router = useRouter()
const route = useRoute()
const deviceStore = useDeviceStore()

const navTabs = [
  { key: 'chat', label: '🧠 助手' },
  { key: 'dashboard', label: '📊 控制台' },
  { key: 'plants', label: '🌿 植物库' },
  { key: 'calendar', label: '📅 日历' },
]

function isActiveRoute(key) {
  return route.path === `/${key}`
}

function navigateTo(key) {
  router.push(`/${key}`)
}

onMounted(() => {
  if (!deviceStore.deviceId) {
    deviceStore.initDevice()
  }
})
</script>

<style scoped>
#app {
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
}

.el-container {
  flex: 1;
  overflow: hidden;
}

.el-header {
  background: linear-gradient(135deg, #1a472a 0%, #2d5a27 50%, #3d7a3d 100%);
  color: white;
  display: flex;
  align-items: center;
  padding: 0 24px;
  box-shadow: 0 4px 20px rgba(45, 90, 39, 0.3);
  min-height: 64px;
  position: relative;
  z-index: 100;
}

.el-header::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 3px;
  background: linear-gradient(90deg, #38f9d7, #4facfe, #38f9d7);
  opacity: 0.8;
}

.header-content {
  width: 100%;
  display: flex;
  justify-content: space-between;
  align-items: center;
  max-width: 1400px;
  margin: 0 auto;
}

.header-content h1 {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: 0.5px;
  display: flex;
  align-items: center;
  gap: 10px;
  text-shadow: 0 2px 4px rgba(0, 0, 0, 0.2);
}

.header-content h1::before {
  content: '🌿';
  font-size: 26px;
  animation: float 3s ease-in-out infinite;
}

@keyframes float {
  0%, 100% { transform: translateY(0) rotate(0deg); }
  25% { transform: translateY(-3px) rotate(-3deg); }
  75% { transform: translateY(3px) rotate(3deg); }
}

.header-nav {
  display: flex;
  gap: 4px;
  background: rgba(255,255,255,0.1);
  backdrop-filter: blur(10px);
  -webkit-backdrop-filter: blur(10px);
  border-radius: 12px;
  padding: 4px;
  border: 1px solid rgba(255,255,255,0.15);
}

.nav-tab {
  padding: 8px 20px;
  border-radius: 10px;
  font-size: 14px;
  cursor: pointer;
  color: rgba(255,255,255,0.75);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  white-space: nowrap;
  font-weight: 500;
  position: relative;
  overflow: hidden;
}

.nav-tab::before {
  content: '';
  position: absolute;
  bottom: 0;
  left: 50%;
  width: 0;
  height: 3px;
  background: linear-gradient(90deg, #38f9d7, #4facfe);
  border-radius: 2px;
  transition: all 0.3s ease;
  transform: translateX(-50%);
}

.nav-tab:hover {
  color: white;
  background: rgba(255,255,255,0.1);
}

.nav-tab:hover::before {
  width: 60%;
}

.nav-tab.active {
  background: rgba(255,255,255,0.2);
  color: white;
  font-weight: 600;
  backdrop-filter: blur(10px);
}

.nav-tab.active::before {
  width: 80%;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}
</style>
