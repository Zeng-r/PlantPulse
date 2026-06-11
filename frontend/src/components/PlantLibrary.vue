<template>
  <div class="plant-library">
    <!-- 顶部Tab -->
    <div class="lib-tabs">
      <span
        v-for="t in tabs"
        :key="t"
        class="lib-tab"
        :class="{ active: activeTab === t }"
        @click="$emit('updateTab', t)"
      >
        {{ t }} ({{ t === '全部' ? stats.total : t === '植物' ? stats.plants : stats.devices || 0 }})
      </span>
    </div>

    <!-- 二级状态筛选（动态隐藏空标签） -->
    <div class="lib-status-filter">
      <span
        v-for="s in visibleStatusOptions"
        :key="s.label"
        class="status-tag"
        :class="{ active: activeStatus === s.label }"
        @click="$emit('updateStatus', s.label)"
      >
        {{ s.label }}{{ s.count !== undefined ? ' (' + s.count + ')' : '' }}
      </span>
    </div>

    <!-- 排序 -->
    <div class="lib-toolbar">
      <el-select v-model="sortBy" size="small" placeholder="排序" style="width: 120px;">
        <el-option label="默认" value="default" />
        <el-option label="按健康度" value="health" />
        <el-option label="按上次浇水" value="lastWater" />
        <el-option label="按添加时间" value="addedAt" />
      </el-select>
    </div>

    <!-- 植物卡片网格 -->
    <div v-if="loading" class="lib-loading">加载中...</div>
    <div v-else class="lib-grid">
      <div
        v-for="p in sortedPlants"
        :key="p.id"
        class="plant-card"
        @click="$emit('openDetail', p)"
      >
        <!-- 养护状态标签 -->
        <span class="card-status-badge" :class="'badge-' + plantStatus(p)">{{ plantStatusLabel(p) }}</span>
        <div class="plant-card-img">
          <img v-if="p.image" :src="p.image" :alt="p.name" loading="lazy" />
          <span v-else class="plant-card-placeholder">🌱</span>
        </div>
        <div class="plant-card-info">
          <div class="plant-card-name">{{ p.name }}</div>
          <div class="plant-card-meta">
            {{ p.category || '其他' }} ·
            <span class="location-link" @click.stop="$emit('editLocation', p)">{{ p.location || '设置位置' }}</span>
          </div>
          <div class="plant-card-last" v-if="p.lastWatered">上次浇水: {{ formatDate(p.lastWatered) }}</div>
          <!-- 健康度指示条 -->
          <div class="health-bar">
            <div class="health-fill" :class="healthClass(p)" :style="{ width: (p.healthScore || 80) + '%' }"></div>
          </div>
          <div class="plant-card-actions">
            <span class="card-btn water" @click.stop="onQuickWater(p)">💧浇水</span>
            <span class="card-btn edit" @click.stop="$emit('openDetail', p)">✏️编辑</span>
            <el-dropdown trigger="click" @command="cmd => onMoreCmd(cmd, p)" @click.stop>
              <span class="card-btn more" @click.stop>⋮</span>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item command="records">养护记录</el-dropdown-item>
                  <el-dropdown-item command="calendar">同步到日历</el-dropdown-item>
                  <el-dropdown-item command="delete" style="color:#f56c6c">删除</el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </div>
      </div>
      <div v-if="plants.length === 0" class="lib-empty">
        <p>暂无植物</p>
        <p class="lib-empty-hint">点击右下角 + 添加你的第一株植物</p>
      </div>
    </div>

    <!-- 植物详情弹窗 -->
    <PlantDetail
      :model-value="showDetail"
      @update:modelValue="$emit('closeDetail')"
      :plant="detailPlant"
      :deviceId="deviceId"
      @refresh="$emit('refresh')"
    />

    <!-- 新增植物按钮 -->
    <button class="fab-add" @click="$emit('openAddPlant')">+</button>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import axios from 'axios'
import { ElMessage } from 'element-plus'
import { API_BASE_URL } from '../config.js'
import PlantDetail from './PlantDetail.vue'

const props = defineProps({
  plants: Array,
  categories: Array,
  stats: Object,
  loading: Boolean,
  activeTab: String,
  activeStatus: String,
  activeCategory: String,
  showDetail: Boolean,
  detailPlant: Object,
  categoryOptions: Array,
  tabs: Array,
  statusOptions: Array,
  waterCount: Number,
  deviceId: String,
})

const emit = defineEmits([
  'updateTab', 'updateStatus', 'updateCategory',
  'openDetail', 'closeDetail', 'openAddPlant', 'quickWater',
  'editLocation', 'viewRecords', 'syncToCalendar', 'deletePlant', 'refresh',
])

const sortBy = ref('default')

const visibleStatusOptions = computed(() => {
  const all = [{ label: '全部' }, { label: '急需' }]
  if (props.waterCount > 0) all.push({ label: '缺水', count: props.waterCount })
  for (const s of props.statusOptions) {
    if (!['全部', '急需', '缺水', '待办'].includes(s)) all.push({ label: s })
  }
  if (props.stats?.pending > 0) all.push({ label: '待办' })
  return all
})

const sortedPlants = computed(() => {
  const list = [...(props.plants || [])]
  if (sortBy.value === 'health') list.sort((a, b) => (a.healthScore || 80) - (b.healthScore || 80))
  else if (sortBy.value === 'lastWater') list.sort((a, b) => {
    const ta = a.lastWatered ? new Date(a.lastWatered).getTime() : 0
    const tb = b.lastWatered ? new Date(b.lastWatered).getTime() : 0
    return ta - tb
  })
  else if (sortBy.value === 'addedAt') list.sort((a, b) => {
    const ta = a.addedAt ? new Date(a.addedAt).getTime() : 0
    const tb = b.addedAt ? new Date(b.addedAt).getTime() : 0
    return tb - ta
  })
  return list
})

function plantStatus(p) {
  if ((p.healthScore || 80) < 60) return 'alert'
  if (p.needsWater) return 'todo'
  if (p.pendingTaskCount > 0) return 'pending'
  return 'ok'
}

function plantStatusLabel(p) {
  const s = plantStatus(p)
  if (s === 'alert') return '需关注'
  if (s === 'todo') return '待浇水'
  if (s === 'pending') return '待办'
  return '健康'
}

function healthClass(p) {
  const s = p.healthScore || 80
  if (s >= 80) return 'green'
  if (s >= 60) return 'yellow'
  return 'red'
}

function formatDate(ts) {
  if (!ts) return ''
  try {
    const d = new Date(ts)
    return `${d.getMonth() + 1}/${d.getDate()}`
  } catch { return '' }
}

function onQuickWater(p) {
  emit('quickWater', p)
}

function onMoreCmd(cmd, p) {
  if (cmd === 'records') emit('viewRecords', p)
  else if (cmd === 'calendar') emit('syncToCalendar', p)
  else if (cmd === 'delete') emit('deletePlant', p)
}
</script>

<style scoped>
.plant-library {
  padding: 24px;
  max-width: 1000px;
  margin: 0 auto;
  position: relative;
  min-height: calc(100vh - 80px);
  height: calc(100vh - 80px);
  overflow-y: auto;
}

.detail-hero {
  aspect-ratio: 16/9;
  border-radius: 16px;
  overflow: hidden;
  background: linear-gradient(135deg, #f0fdf4 0%, #e8f5e9 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
  position: relative;
  max-height: 300px;
}

.detail-hero img {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.detail-hero-placeholder {
  font-size: 72px;
}

.photo-nav {
  position: absolute;
  bottom: 12px;
  right: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.photo-counter {
  background: rgba(0,0,0,0.6);
  color: #fff;
  font-size: 12px;
  padding: 4px 12px;
  border-radius: 20px;
}

.photo-prev, .photo-next {
  background: rgba(0,0,0,0.6);
  color: #fff;
  border: none;
  font-size: 20px;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  cursor: pointer;
}

.detail-thumbnails {
  display: flex;
  gap: 8px;
  overflow-x: auto;
  margin-bottom: 16px;
  padding: 4px 0;
}

.thumbnail-item {
  width: 72px;
  height: 72px;
  border-radius: 12px;
  overflow: hidden;
  cursor: pointer;
  border: 3px solid transparent;
  flex-shrink: 0;
}

.thumbnail-item.active {
  border-color: var(--primary-color);
}

.thumbnail-item img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.thumbnail-add {
  width: 72px;
  height: 72px;
  border-radius: 12px;
  border: 3px dashed var(--border-light);
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  flex-shrink: 0;
  font-size: 24px;
  color: var(--text-muted);
  transition: all 0.2s;
}

.thumbnail-add:hover {
  border-color: var(--primary-color);
  color: var(--primary-color);
}

.detail-upload-row {
  margin-bottom: 16px;
  text-align: center;
}

.detail-header h2 {
  margin: 0 0 6px 0;
  font-size: 22px;
  color: var(--text-primary);
}

.detail-path {
  font-size: 14px;
  color: var(--text-muted);
}

.detail-stats {
  display: flex;
  gap: 16px;
  margin-top: 20px;
  padding: 20px;
  background: linear-gradient(135deg, #f8faf8 0%, #f0f4f0 100%);
  border-radius: 16px;
  border: 1px solid var(--border-light);
}

.detail-stat {
  text-align: center;
  flex: 1;
}

.stat-val {
  font-size: 28px;
  font-weight: 700;
  color: var(--text-primary);
  display: block;
}

.stat-val.green {
  color: var(--primary-color);
}

.stat-val.yellow {
  color: var(--accent-orange);
}

.stat-val.red {
  color: #f56c6c;
}

.stat-lbl {
  display: block;
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 4px;
  font-weight: 500;
}

.detail-records {
  margin-top: 20px;
}

.detail-records h4 {
  font-size: 16px;
  color: var(--text-primary);
  margin-bottom: 12px;
  font-weight: 700;
}

.record-row {
  display: flex;
  gap: 10px;
  padding: 10px 0;
  font-size: 13px;
  color: var(--text-secondary);
  border-bottom: 1px solid var(--border-light);
}

.record-action {
  font-weight: 600;
  color: var(--primary-color);
}

.record-time {
  color: var(--text-muted);
}

.record-notes {
  color: var(--text-muted);
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lib-empty {
  grid-column: 1/-1;
  text-align: center;
  padding: 60px 20px;
  color: var(--text-muted);
}

.lib-empty p {
  margin: 6px 0;
}

.lib-empty-hint {
  font-size: 14px;
}

.lib-loading {
  text-align: center;
  padding: 40px;
  color: var(--text-muted);
  font-weight: 500;
}

.fab-add {
  position: fixed;
  bottom: 36px;
  right: 36px;
  width: 64px;
  height: 64px;
  border-radius: 50%;
  border: none;
  background: linear-gradient(135deg, var(--primary-color) 0%, var(--primary-light) 100%);
  color: white;
  font-size: 36px;
  cursor: pointer;
  box-shadow: 0 6px 20px rgba(45, 90, 39, 0.35);
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 100;
}

.fab-add:hover {
  transform: scale(1.1);
}

.lib-tabs {
  display: flex;
  gap: 4px;
  margin-bottom: 20px;
  background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%);
  border-radius: 14px;
  padding: 5px;
}

.lib-tab {
  flex: 1;
  text-align: center;
  padding: 10px;
  border-radius: 10px;
  font-size: 14px;
  cursor: pointer;
  color: var(--text-secondary);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  font-weight: 500;
}

.lib-tab.active {
  background: white;
  color: var(--primary-color);
  font-weight: 700;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}

.lib-tab:not(.active):hover {
  color: var(--primary-color);
  background: rgba(255, 255, 255, 0.5);
}

.lib-status-filter {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
}

.status-tag {
  padding: 6px 16px;
  border-radius: 20px;
  font-size: 12px;
  cursor: pointer;
  background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%);
  color: var(--text-muted);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  font-weight: 500;
}

.status-tag:hover {
  background: linear-gradient(135deg, #e8f5e9 0%, #d4edda 100%);
  color: var(--primary-color);
}

.status-tag.active {
  background: linear-gradient(135deg, var(--accent-orange) 0%, #ff9a56 100%);
  color: white;
  box-shadow: 0 4px 12px rgba(255, 154, 86, 0.3);
}

.lib-toolbar {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 14px;
  margin-bottom: 20px;
}

.lib-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 18px;
}

.plant-card {
  border-radius: 20px;
  overflow: hidden;
  background: white;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.06);
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  border: 1px solid var(--border-light);
}

.plant-card:hover {
  transform: translateY(-6px);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.12);
  border-color: var(--primary-color);
}

.card-status-badge {
  position: absolute;
  top: 10px;
  left: 10px;
  padding: 3px 10px;
  border-radius: 12px;
  font-size: 10px;
  color: white;
  z-index: 1;
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
}

.badge-ok { background: linear-gradient(135deg, var(--primary-color) 0%, var(--primary-light) 100%); }
.badge-todo { background: linear-gradient(135deg, var(--accent-orange) 0%, #ff9a56 100%); }
.badge-pending { background: linear-gradient(135deg, #409eff 0%, #66b1ff 100%); }
.badge-alert { background: linear-gradient(135deg, #f56c6c 0%, #e74c3c 100%); }

.plant-card-img {
  aspect-ratio: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #f0fdf4 0%, #e8f5e9 100%);
  overflow: hidden;
}

.plant-card-img img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  transition: transform 0.3s ease;
}

.plant-card:hover .plant-card-img img {
  transform: scale(1.05);
}

.plant-card-placeholder {
  font-size: 56px;
}

.plant-card-info {
  padding: 14px;
}

.plant-card-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.plant-card-meta {
  font-size: 12px;
  color: var(--text-muted);
  margin-bottom: 4px;
}

.location-link {
  color: var(--accent-blue);
  cursor: pointer;
  text-decoration: none;
  font-weight: 500;
  transition: color 0.2s;
}

.location-link:hover {
  color: var(--primary-color);
  text-decoration: underline;
}

.plant-card-last {
  font-size: 11px;
  color: var(--text-muted);
  margin-bottom: 8px;
}

.health-bar {
  height: 4px;
  background: #f0f2f5;
  border-radius: 4px;
  margin-bottom: 10px;
  overflow: hidden;
}

.health-fill {
  height: 100%;
  border-radius: 4px;
  transition: width 0.5s cubic-bezier(0.4, 0, 0.2, 1);
}

.health-fill.green {
  background: linear-gradient(90deg, var(--primary-color) 0%, var(--primary-light) 100%);
}

.health-fill.yellow {
  background: linear-gradient(90deg, var(--accent-orange) 0%, #ff9a56 100%);
}

.health-fill.red {
  background: linear-gradient(90deg, #f56c6c 0%, #e74c3c 100%);
}

.plant-card-actions {
  display: flex;
  gap: 6px;
}

.card-btn {
  flex: 1;
  text-align: center;
  padding: 6px 0;
  border-radius: 10px;
  font-size: 11px;
  cursor: pointer;
  transition: all 0.2s;
  font-weight: 500;
}

.card-btn.water {
  background: linear-gradient(135deg, #e3f2fd 0%, #d6e9ff 100%);
  color: var(--accent-blue);
}

.card-btn.water:hover {
  background: linear-gradient(135deg, var(--accent-blue) 0%, #4facfe 100%);
  color: white;
  transform: translateY(-2px);
}

.card-btn.edit {
  background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%);
  color: var(--text-muted);
}

.card-btn.edit:hover {
  background: linear-gradient(135deg, var(--primary-color) 0%, var(--primary-light) 100%);
  color: white;
  transform: translateY(-2px);
}

.card-btn.more {
  flex: 0 0 28px;
  background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%);
  color: var(--text-muted);
}

.card-btn.more:hover {
  background: linear-gradient(135deg, var(--accent-blue) 0%, #4facfe 100%);
  color: white;
}
</style>
