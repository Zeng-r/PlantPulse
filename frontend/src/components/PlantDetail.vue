<template>
  <el-dialog
    :model-value="modelValue"
    :title="plant?.name || '植物详情'"
    width="620px"
    @close="$emit('update:modelValue', false)"
    append-to-body
  >
    <template v-if="plant">
      <!-- Tab 导航 -->
      <div class="detail-tabs">
        <span
          v-for="t in tabs"
          :key="t.key"
          class="detail-tab"
          :class="{ active: activeTab === t.key }"
          @click="activeTab = t.key"
        >{{ t.label }}</span>
      </div>

      <!-- ========== Tab 1: 详情 ========== -->
      <div v-if="activeTab === 'info'" class="tab-content">
        <div class="detail-hero">
          <img v-if="mainPhoto" :src="mainPhoto" :alt="plant.name" />
          <div v-else class="detail-hero-placeholder">🌱</div>
        </div>
        <div class="detail-stats">
          <div class="detail-stat">
            <span class="stat-val">{{ plant.pendingTaskCount || 0 }}</span>
            <span class="stat-lbl">待办任务</span>
          </div>
          <div class="detail-stat">
            <span class="stat-val" :class="healthColor">{{ plant.healthScore || 80 }}%</span>
            <span class="stat-lbl">健康度</span>
          </div>
          <div class="detail-stat">
            <span class="stat-val">{{ companionDays }}</span>
            <span class="stat-lbl">陪伴天数</span>
          </div>
          <div class="detail-stat" v-if="albumSummary">
            <span class="stat-val">{{ albumSummary }}</span>
            <span class="stat-lbl">相册</span>
          </div>
        </div>
        <div class="detail-meta">
          <p v-if="plant.category"><strong>分类：</strong>{{ plant.category }}</p>
          <p v-if="plant.location"><strong>位置：</strong>{{ plant.location }}</p>
          <p v-if="plant.family"><strong>科属：</strong>{{ plant.family }}<template v-if="plant.genusC"> / {{ plant.genusC }}</template></p>
        </div>
        <!-- 最近养护记录 -->
        <div class="detail-records" v-if="plant.recentRecords?.length">
          <h4>最近养护</h4>
          <div v-for="r in plant.recentRecords.slice(0, 5)" :key="r.timestamp" class="record-row">
            <span class="record-action">{{ actionLabel(r.action) }}</span>
            <span class="record-time">{{ formatDate(r.timestamp) }}</span>
          </div>
        </div>

        <!-- 生长趋势迷你图（有高度数据时显示） -->
        <div class="growth-chart" v-if="albumEntriesWithHeight.length >= 2">
          <h4>📈 生长趋势</h4>
          <div class="chart-container">
            <svg :viewBox="`0 0 ${chartW} ${chartH}`" class="growth-svg">
              <line v-for="i in 5" :key="'g'+i" :x1="0" :y1="chartPad + i * chartStep" :x2="chartW" :y2="chartPad + i * chartStep" stroke="#eee" stroke-width="1" />
              <polyline :points="chartPoints" fill="none" stroke="#2d5a27" stroke-width="2.5" stroke-linejoin="round" />
              <circle v-for="(pt, idx) in chartDots" :key="'d'+idx" :cx="pt.x" :cy="pt.y" r="4" fill="#2d5a27" stroke="white" stroke-width="2" />
              <text v-for="(pt, idx) in chartDots" :key="'t'+idx" :x="pt.x" :y="pt.y - 10" text-anchor="middle" font-size="11" fill="#2d5a27" font-weight="600">{{ pt.label }}</text>
              <text v-for="(lbl, idx) in chartXLables" :key="'x'+idx" :x="chartPad + idx * chartStepX" :y="chartH - 6" text-anchor="middle" font-size="9" fill="#999">{{ lbl }}</text>
            </svg>
          </div>
        </div>
      </div>

      <!-- ========== Tab 2: 智能相册 ========== -->
      <div v-if="activeTab === 'smartAlbum'" class="tab-content tab-album">
        <SmartAlbum
          ref="smartAlbumRef"
          :deviceId="deviceId"
          :plantId="plant?.id"
          @refresh="emit('refresh')"
          @compareReady="onCompareReady"
        />
      </div>
    </template>
  </el-dialog>

  <!-- 照片对比弹窗 -->
  <PhotoCompare v-model="compareVisible" :data="compareData" />
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import SmartAlbum from './SmartAlbum.vue'
import PhotoCompare from './PhotoCompare.vue'

const props = defineProps({
  modelValue: Boolean,
  plant: Object,
  deviceId: String,
})

const emit = defineEmits(['update:modelValue', 'refresh'])

// ===== Tabs =====
const tabs = [
  { key: 'info', label: '📋 详情' },
  { key: 'smartAlbum', label: '📸 智能相册' },
]
const activeTab = ref('info')

const smartAlbumRef = ref(null)

// ===== 对比 =====
const compareVisible = ref(false)
const compareData = ref(null)

function onCompareReady(data) {
  compareData.value = data
  compareVisible.value = true
}

// ===== 主图 =====
const mainPhoto = computed(() => {
  if (!props.plant) return null
  const entries = props.plant.albumEntries || []
  if (entries.length) return entries[0]?.photo || null
  return props.plant.image || null
})

// ===== 相册摘要 =====
const albumSummary = computed(() => {
  const entries = props.plant?.albumEntries || []
  if (!entries.length) return null
  return `${entries.length}张`
})

// ===== 生长曲线图 (从 albumEntries 中取有高度的数据) =====
const albumEntriesWithHeight = computed(() => {
  const entries = props.plant?.albumEntries || []
  return entries.filter(e => e.heightCm != null).sort((a, b) => (a.timestamp || '').localeCompare(b.timestamp || ''))
})

const chartPad = 30, chartH = 140, chartW = 500
const chartStep = (chartH - chartPad * 2) / 4

const chartDots = computed(() => {
  const records = albumEntriesWithHeight.value
  if (records.length < 2) return []
  const heights = records.map(r => r.heightCm)
  const minH = Math.min(...heights)
  const maxH = Math.max(...heights)
  const range = maxH - minH || 1
  const stepX = (chartW - chartPad * 2) / (records.length - 1)
  return records.map((r, i) => ({
    x: chartPad + i * stepX,
    y: chartH - chartPad - ((r.heightCm - minH) / range) * (chartH - chartPad * 2),
    label: r.heightCm.toFixed(1),
  }))
})

const chartPoints = computed(() => chartDots.value.map(d => `${d.x},${d.y}`).join(' '))

const chartXLables = computed(() => {
  const records = albumEntriesWithHeight.value
  const stepX = (chartW - chartPad * 2) / (Math.max(records.length - 1, 1))
  return records.map((r, i) => {
    try { const d = new Date(r.timestamp); return `${d.getMonth() + 1}/${d.getDate()}` } catch { return '' }
  })
})

const chartStepX = computed(() => {
  const records = albumEntriesWithHeight.value
  return records.length > 1 ? (chartW - chartPad * 2) / (records.length - 1) : 0
})

// ===== 陪伴天数 =====
function calcCompanionDays(addedAt) {
  if (!addedAt) return 1
  try {
    const normalized = String(addedAt).includes('T') ? addedAt : String(addedAt).replace(' ', 'T')
    const added = new Date(normalized)
    if (Number.isNaN(added.getTime())) return 1
    const today = new Date()
    today.setHours(0, 0, 0, 0)
    added.setHours(0, 0, 0, 0)
    const diff = Math.floor((today - added) / 86400000)
    return Math.max(1, diff + 1)
  } catch {
    return 1
  }
}

const companionDays = computed(() => {
  if (!props.plant) return 1
  if (props.plant.daysCount != null) return props.plant.daysCount
  return calcCompanionDays(props.plant.addedAt)
})

// ===== 辅助 =====
const healthColor = computed(() => {
  const s = props.plant?.healthScore || 80
  return s >= 80 ? 'green' : s >= 60 ? 'yellow' : 'red'
})

function actionLabel(a) {
  return { water: '浇水', fertilize: '施肥', repot: '换盆', prune: '修剪' }[a] || a
}

function formatDate(ts) {
  if (!ts) return ''
  try { const d = new Date(ts); return `${d.getMonth() + 1}/${d.getDate()}` } catch { return '' }
}

watch(() => props.modelValue, (v) => {
  if (v) { activeTab.value = 'info' }
})
</script>

<style scoped>
.detail-tabs {
  display: flex;
  gap: 4px;
  border-bottom: 1px solid var(--border-light);
  padding-bottom: 10px;
  margin-bottom: 16px;
}
.detail-tab {
  padding: 6px 16px;
  border-radius: 8px;
  font-size: 13px;
  cursor: pointer;
  color: var(--text-muted);
  font-weight: 500;
  transition: all 0.2s;
}
.detail-tab:hover { background: #f0f4f0; color: var(--primary-color); }
.detail-tab.active { background: var(--primary-color); color: white; }

.tab-content { min-height: 280px; }
.tab-album { min-height: 320px; }

/* 详情 */
.detail-hero {
  width: 100%;
  height: 200px;
  border-radius: 14px;
  overflow: hidden;
  margin-bottom: 16px;
  background: linear-gradient(135deg, #e8f5e9, #c8e6c9);
  display: flex;
  align-items: center;
  justify-content: center;
}
.detail-hero img { width: 100%; height: 100%; object-fit: cover; }
.detail-hero-placeholder { font-size: 64px; color: var(--primary-light); }
.detail-stats { display: flex; gap: 12px; margin-bottom: 16px; }
.detail-stat {
  flex: 1;
  text-align: center;
  padding: 14px 8px;
  background: linear-gradient(135deg, #f8faf8, #f0f4f0);
  border-radius: 12px;
  border: 1px solid var(--border-light);
}
.stat-val { display: block; font-size: 22px; font-weight: 700; color: var(--text-primary); }
.stat-val.green { color: #67c23a; }
.stat-val.yellow { color: #e6a23c; }
.stat-val.red { color: #f56c6c; }
.stat-lbl { font-size: 11px; color: var(--text-muted); margin-top: 4px; }
.detail-meta { margin-bottom: 12px; }
.detail-meta p { margin: 4px 0; font-size: 13px; color: var(--text-secondary); }
.detail-records h4 { font-size: 14px; margin-bottom: 8px; color: var(--text-primary); }
.record-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 0;
  border-bottom: 1px solid #f5f5f5;
  font-size: 13px;
}
.record-action { font-weight: 600; color: var(--primary-color); }
.record-time { color: var(--text-muted); font-size: 12px; }

/* 生长趋势迷你图 */
.growth-chart {
  background: white;
  border-radius: 12px;
  padding: 14px;
  margin-top: 16px;
  border: 1px solid var(--border-light);
}
.growth-chart h4 { margin: 0 0 10px 0; font-size: 14px; }
.chart-container { width: 100%; }
.growth-svg { width: 100%; height: auto; }
</style>
