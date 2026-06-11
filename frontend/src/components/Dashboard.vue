<template>
  <div class="dashboard">
    <!-- 环境感知卡片 -->
    <div class="env-cards">
      <div class="env-card outdoor">
        <div class="env-card-header">
          <span class="env-icon">🌤</span>
          <span class="env-label">室外天气</span>
          <span class="env-city" v-if="city">{{ city }}</span>
        </div>
        <div class="env-card-body" v-if="weather?.weather">
          <div class="env-temp">{{ weather.weather.temp }}°C</div>
          <div class="env-humidity">湿度 {{ weather.weather.humidity }}%</div>
          <div class="env-desc">{{ weather.weather.text }} {{ weather.weather.windDir }}{{ weather.weather.windScale }}级</div>
        </div>
        <div class="env-card-body" v-else>
          <div class="env-temp">--°C</div>
          <div class="env-humidity">请设置城市</div>
        </div>
      </div>
      <div class="env-card indoor">
        <div class="env-card-header">
          <span class="env-icon">🏠</span>
          <span class="env-label">室内环境</span>
          <span class="env-badge green" @click="showEnvEdit = !showEnvEdit" style="cursor:pointer">设置</span>
        </div>
        <div class="env-card-body" v-if="!showEnvEdit">
          <div class="env-temp">{{ indoorTemp != null ? indoorTemp : '--' }}°C</div>
          <div class="env-humidity">湿度 {{ indoorHumidity != null ? indoorHumidity : '--' }}%</div>
          <div class="env-tip" v-if="indoorTemp != null">{{ humidityTip }}</div>
          <div class="env-tip" v-else>点击"设置"输入室内温湿度</div>
        </div>
        <div class="env-card-body env-edit" v-else>
          <div class="env-edit-row">
            <span>温度</span>
            <el-input-number v-model="editTemp" :min="-10" :max="50" size="small" controls-position="right" />
            <span>°C</span>
          </div>
          <div class="env-edit-row">
            <span>湿度</span>
            <el-input-number v-model="editHumidity" :min="0" :max="100" size="small" controls-position="right" />
            <span>%</span>
          </div>
          <div class="env-edit-row">
            <span>光照</span>
            <el-select v-model="editLight" size="small" style="width:100px">
              <el-option label="很弱" value="very_low" />
              <el-option label="偏弱" value="low" />
              <el-option label="适中" value="medium" />
              <el-option label="偏强" value="high" />
              <el-option label="很强" value="very_high" />
            </el-select>
          </div>
          <el-button size="small" type="primary" @click="onSaveEnv" style="margin-top:8px;width:100%">保存</el-button>
        </div>
      </div>
    </div>

    <!-- 今日速览 -->
    <div class="today-peek">
      <span class="today-peek-icon">📋</span>
      <span class="today-peek-label">今日速览</span>
      <div class="today-peek-content" v-if="todaySummary">
        <span class="today-peek-count">{{ todaySummary.count }}</span>项任务：
        <span class="today-peek-items">{{ todaySummary.items.slice(0, 4).join('、') }}{{ todaySummary.items.length > 4 ? '...' : '' }}</span>
      </div>
      <div class="today-peek-content" v-else>
        今天没有养护任务，植物们都在休息 🌿
      </div>
    </div>

    <!-- 统计指标 -->
    <div class="stats-row" v-if="statsCards">
      <div class="stat-card">
        <div class="stat-value">{{ statsCards.totalPlants || 0 }}</div>
        <div class="stat-label">植物总数</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ statsCards.monthCareCount || 0 }}</div>
        <div class="stat-label">本月已养护</div>
      </div>
      <div class="stat-card">
        <div class="stat-value">{{ statsCards.streakDays || 0 }}</div>
        <div class="stat-label">连续天数</div>
      </div>
    </div>
    <div class="stats-row stats-empty" v-else>
      <span>暂无统计数据</span>
    </div>

    <!-- 分类筛选区 -->
    <div class="category-section">
      <div class="category-scroll">
        <span
          v-for="cat in categoryOptions"
          :key="cat.name"
          class="category-tag"
          :class="{ active: selectedCategory === cat.name }"
          @click="$emit('update:selectedCategory', cat.name)"
        >
          {{ cat.name }} ({{ cat.count }})
        </span>
      </div>
    </div>

    <!-- 待办动作筛选 -->
    <div class="action-filter">
      <span
        v-for="act in actionOptions"
        :key="act.name"
        class="action-tag"
        :class="{ active: selectedAction === act.name }"
        @click="$emit('update:selectedAction', act.name)"
      >
        {{ act.name }} ({{ act.count }})
      </span>
    </div>

    <!-- 紧急任务区 -->
    <div class="task-sections">
      <div class="task-panel urgent" :class="{ 'has-items': filteredOverdue.length > 0 }">
        <div class="task-panel-header">
          <span class="task-panel-icon">🔴</span>
          <span class="task-panel-title">急需处理</span>
          <span class="task-panel-count">{{ filteredOverdue.length }}</span>
        </div>
        <div class="task-panel-body" v-if="filteredOverdue.length > 0">
          <div v-for="t in filteredOverdue" :key="t.id" class="task-item urgent-item">
            <span class="task-plant">{{ t.plantName }}</span>
            <span class="task-action">{{ actionLabel(t.action) }}</span>
            <span class="task-time">{{ formatTaskDate(t.scheduledAt) }}</span>
            <span class="task-days">逾期{{ t.overdueDays }}天</span>
            <el-button size="small" type="danger" @click="$emit('handleOverdue', t)">已处理</el-button>
          </div>
        </div>
        <div class="task-panel-ok" v-else>
          <div class="ok-icon">🎉</div>
          <div class="ok-text">所有任务都在掌控中</div>
        </div>
      </div>

      <div class="task-panel upcoming">
        <div class="task-panel-header">
          <span class="task-panel-icon">🟢</span>
          <span class="task-panel-title">本周计划</span>
          <span class="task-panel-count">{{ filteredUpcoming.length }}</span>
        </div>
        <div class="task-panel-body">
          <div
            v-for="(t, i) in filteredUpcoming"
            :key="t.id + '-' + (t.scheduledAt || i)"
            class="task-item upcoming-item"
            @click="$emit('goToCalendar', t)"
          >
            <span class="task-plant">{{ t.plantName }}</span>
            <span class="task-action">{{ actionLabel(t.action) }}</span>
            <span class="task-time">{{ formatTaskDate(t.scheduledAt) }}</span>
            <span class="task-days" v-if="t.daysLeft !== undefined">{{ t.daysLeft === 0 ? '今天' : t.daysLeft + '天后' }}</span>
            <el-button
              v-if="t.daysLeft === 0"
              size="small"
              type="success"
              @click.stop="$emit('handleOverdue', t)"
            >已处理</el-button>
          </div>
          <div class="task-panel-empty" v-if="filteredUpcoming.length === 0">本周暂无任务</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { actionLabel, formatTaskDate } from '../composables/useUtils.js'

const props = defineProps({
  weather: Object,
  city: String,
  indoorTemp: [Number, null],
  indoorHumidity: [Number, null],
  humidityTip: String,
  categoryOptions: Array,
  actionOptions: Array,
  selectedCategory: String,
  selectedAction: String,
  filteredOverdue: Array,
  filteredUpcoming: Array,
  todaySummary: Object,
  statsCards: Object,
})

const emit = defineEmits(['update:selectedCategory', 'update:selectedAction', 'handleOverdue', 'goToCalendar', 'saveEnv'])

const showEnvEdit = ref(false)
const editTemp = ref(props.indoorTemp || 25)
const editHumidity = ref(props.indoorHumidity || 50)
const editLight = ref('medium')

watch(() => props.indoorTemp, v => { if (v != null) editTemp.value = v })
watch(() => props.indoorHumidity, v => { if (v != null) editHumidity.value = v })

function onSaveEnv() {
  emit('saveEnv', { temperature: editTemp.value, humidity: editHumidity.value, lightLevel: editLight.value })
  showEnvEdit.value = false
}
</script>

<style scoped>
.dashboard {
  padding: 24px;
  max-width: 900px;
  margin: 0 auto;
}

.env-cards {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 16px;
  margin-bottom: 16px;
}

.env-card {
  border-radius: 20px;
  padding: 22px;
  color: white;
  box-shadow: 0 8px 24px rgba(0,0,0,0.12);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.env-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 32px rgba(0,0,0,0.18);
}

.env-card.outdoor {
  background: linear-gradient(135deg, #4facfe 0%, #00f2fe 100%);
}

.env-card.indoor {
  background: linear-gradient(135deg, #43e97b 0%, #38f9d7 100%);
}

.env-card-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
  font-size: 14px;
}

.env-icon { font-size: 22px; }
.env-label { font-weight: 600; }
.env-city { margin-left: auto; font-size: 12px; opacity: 0.9; }
.env-badge {
  margin-left: auto;
  font-size: 10px;
  padding: 3px 10px;
  border-radius: 12px;
}
.env-badge.green { background: rgba(255,255,255,0.3); }

.env-temp { font-size: 40px; font-weight: 700; }
.env-humidity { font-size: 15px; opacity: 0.85; margin-top: 6px; }
.env-desc { font-size: 13px; opacity: 0.8; margin-top: 4px; }
.env-tip { font-size: 12px; opacity: 0.85; margin-top: 8px; font-style: italic; }
.env-edit { padding-top: 10px; }
.env-edit-row { display: flex; align-items: center; gap: 10px; margin-bottom: 10px; font-size: 13px; }
.env-edit-row span:first-child { width: 36px; text-align: right; }

.today-peek {
  display: flex;
  align-items: center;
  gap: 12px;
  background: linear-gradient(135deg, #ffffff 0%, #f8faf8 100%);
  border-radius: 16px;
  padding: 16px 20px;
  margin-bottom: 16px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.06);
  font-size: 14px;
  color: var(--text-primary);
  border: 1px solid var(--border-light);
  transition: all 0.3s ease;
}

.today-peek:hover {
  box-shadow: 0 6px 20px rgba(0,0,0,0.08);
  transform: translateY(-2px);
}

.today-peek-icon { font-size: 22px; }
.today-peek-label { font-weight: 700; white-space: nowrap; color: var(--text-primary); }
.today-peek-content { color: var(--text-secondary); }
.today-peek-count { font-weight: 700; color: var(--primary-color); }
.today-peek-items { color: var(--text-muted); font-size: 13px; }

.stats-row {
  display: grid;
  grid-template-columns: 1fr 1fr 1fr;
  gap: 14px;
  margin-bottom: 20px;
}

.stats-empty {
  display: flex;
  justify-content: center;
  align-items: center;
  color: var(--text-muted);
  font-size: 13px;
  padding: 20px;
}

.stat-card {
  background: linear-gradient(135deg, #ffffff 0%, #f8faf8 100%);
  border-radius: 16px;
  padding: 18px 16px;
  text-align: center;
  border: 1px solid var(--border-light);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.stat-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 8px 24px rgba(0,0,0,0.08);
  border-color: var(--primary-color);
}

.stat-value { font-size: 28px; font-weight: 700; color: var(--text-primary); }
.stat-label { font-size: 12px; color: var(--text-muted); margin-top: 4px; font-weight: 500; }

.category-section { margin-bottom: 16px; }

.category-scroll {
  display: flex;
  gap: 10px;
  overflow-x: auto;
  padding-bottom: 6px;
}

.category-scroll::-webkit-scrollbar { height: 4px; }
.category-scroll::-webkit-scrollbar-thumb { background: var(--border-medium); border-radius: 4px; }

.category-tag {
  flex-shrink: 0;
  padding: 8px 16px;
  border-radius: 24px;
  font-size: 13px;
  cursor: pointer;
  background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%);
  color: var(--text-secondary);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  white-space: nowrap;
  border: 1px solid transparent;
}

.category-tag:hover {
  background: linear-gradient(135deg, #e3f2fd 0%, #d6e9ff 100%);
  color: var(--accent-blue);
  transform: translateY(-2px);
}

.category-tag.active {
  background: linear-gradient(135deg, var(--primary-color) 0%, var(--primary-light) 100%);
  color: white;
  box-shadow: 0 4px 12px rgba(45, 90, 39, 0.25);
}

.action-filter {
  display: flex;
  gap: 10px;
  margin-bottom: 24px;
  flex-wrap: wrap;
}

.action-tag {
  padding: 6px 14px;
  border-radius: 16px;
  font-size: 12px;
  cursor: pointer;
  background: linear-gradient(135deg, #f5f7fa 0%, #e8eaf0 100%);
  color: var(--text-muted);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  border: 1px solid transparent;
}

.action-tag:hover {
  background: linear-gradient(135deg, #e8f5e9 0%, #d4edda 100%);
  color: var(--primary-color);
}

.action-tag.active {
  background: linear-gradient(135deg, var(--primary-color) 0%, var(--primary-light) 100%);
  color: white;
  box-shadow: 0 4px 12px rgba(45, 90, 39, 0.2);
}

.task-sections {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.task-panel {
  border-radius: 20px;
  padding: 20px;
  background: white;
  box-shadow: 0 4px 16px rgba(0,0,0,0.06);
  border: 1px solid var(--border-light);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.task-panel:hover {
  box-shadow: 0 8px 28px rgba(0,0,0,0.1);
}

.task-panel.urgent { border-left: 5px solid #f56c6c; }
.task-panel.urgent.has-items { background: linear-gradient(135deg, #fff5f5 0%, #fef0f0 100%); }
.task-panel.upcoming { border-left: 5px solid var(--primary-color); }

.task-panel-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
  font-weight: 600;
}

.task-panel-icon { font-size: 18px; }
.task-panel-title { font-size: 15px; color: var(--text-primary); font-weight: 700; }
.task-panel-count {
  margin-left: auto;
  background: linear-gradient(135deg, #f0f2f5 0%, #e8eaf0 100%);
  padding: 4px 12px;
  border-radius: 14px;
  font-size: 12px;
  color: var(--text-secondary);
}

.task-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
  border-radius: 12px;
  margin-bottom: 8px;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.3s ease;
  background: #fafbfc;
}

.task-item:hover {
  transform: translateX(4px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.06);
}

.urgent-item { background: linear-gradient(135deg, #fff5f5 0%, #fef0f0 100%); }
.upcoming-item { background: linear-gradient(135deg, #f0fdf4 0%, #e8f5e9 100%); }
.task-plant { font-weight: 700; color: var(--text-primary); }
.task-action { color: var(--text-secondary); }
.task-time { color: var(--text-muted); font-size: 11px; }
.task-days { color: var(--text-muted); font-size: 12px; }

.task-panel-ok {
  text-align: center;
  padding: 20px 0;
}

.ok-icon { font-size: 32px; }
.ok-text { color: var(--primary-color); font-size: 14px; margin-top: 6px; font-weight: 600; }

.task-panel-empty {
  text-align: center;
  color: var(--text-muted);
  font-size: 13px;
  padding: 16px;
}
</style>
