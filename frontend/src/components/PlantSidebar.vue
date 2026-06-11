<template>
  <div class="sidebar">
    <!-- 对话历史 -->
    <div class="session-section">
      <div class="session-header">
        <h3>对话历史</h3>
        <el-button size="small" type="primary" @click="$emit('newSession')" :icon="Plus" circle />
      </div>
      <div v-if="sessions.length === 0" class="empty-tip">暂无对话，开始新对话吧</div>
      <div class="session-list">
        <div
          v-for="s in sessions"
          :key="s.id"
          class="session-item"
          :class="{ 'is-active': s.id === currentSessionId }"
          @click="$emit('switchSession', s.id)"
        >
          <div class="session-info">
            <span class="session-title">{{ s.title }}</span>
            <span class="session-meta">{{ s.messageCount }}条消息 · {{ formatTime(s.updatedAt) }}</span>
          </div>
          <el-button
            size="small"
            type="danger"
            :icon="Delete"
            circle
            class="session-delete"
            @click.stop="$emit('deleteSession', s.id)"
          />
        </div>
      </div>
    </div>

    <h3>我的植物</h3>
    <el-menu v-if="plants.length > 0">
      <el-menu-item
        v-for="plant in plants"
        :key="plant.id"
        :index="plant.id"
        @click="$emit('selectPlant', plant)"
        class="plant-menu-item"
      >
        <template #default>
          <div class="plant-item-content">
            <div class="plant-avatar">
              <img
                :src="plant.image || defaultAvatarUrl"
                :alt="plant.name"
              />
            </div>
            <span>{{ plant.name }}</span>
            <span v-if="plant.healthStatus === 'warning'" class="health-badge warning">!</span>
            <span v-else-if="plant.healthStatus === 'critical'" class="health-badge critical">!!</span>
            <div class="plant-actions">
              <el-button
                size="small"
                type="danger"
                circle
                @click.stop="$emit('diagnosePlant', plant)"
                class="diagnose-button"
                title="病情诊断"
              >
                🏥
              </el-button>
              <el-button
                size="small"
                type="primary"
                circle
                @click.stop="$emit('editPlant', plant)"
                class="edit-button"
              >
                <el-icon><Edit /></el-icon>
              </el-button>
              <el-button
                size="small"
                type="danger"
                circle
                @click.stop="$emit('deletePlant', plant)"
                class="delete-button"
              >
                <el-icon><Delete /></el-icon>
              </el-button>
            </div>
          </div>
        </template>
      </el-menu-item>
    </el-menu>
    <p v-else class="empty-tip">暂无植物，上传图片识别吧</p>

    <!-- 智能预警面板（可折叠） -->
    <div class="collapsible-section">
      <h3 @click="$emit('toggleAlerts')" style="cursor: pointer;">
        智能预警
        <el-badge v-if="activeAlerts.length > 0" :value="activeAlerts.length" type="danger" style="margin-left:8px" />
        <el-icon :class="{ 'is-rotated': showAlertsPanel }" style="transition: transform 0.3s;margin-left:auto;"><ArrowRight /></el-icon>
      </h3>
      <div v-if="showAlertsPanel">
        <el-button size="small" type="primary" @click="$emit('detectAlerts')" :loading="alertLoading" style="margin-bottom: 12px; width: 100%;">
          检测异常
        </el-button>
        <div v-if="activeAlerts.length === 0" class="empty-tip">
          暂无异常，养护行为正常
        </div>
        <div v-for="alert in activeAlerts" :key="alert.id" class="smart-alert-item" :class="'alert-' + alert.severity">
          <div class="alert-header-row">
            <el-tag :type="alert.severity === 'high' ? 'danger' : alert.severity === 'medium' ? 'warning' : 'info'" size="small">
              {{ alert.severity === 'high' ? '严重' : alert.severity === 'medium' ? '注意' : '提示' }}
            </el-tag>
            <span class="alert-plant">{{ alert.plantName }}</span>
          </div>
          <p class="alert-msg">{{ alert.message }}</p>
          <p class="alert-detail">{{ alert.detail }}</p>
          <div class="alert-actions">
            <el-button v-for="(s, i) in alert.suggestions" :key="i" size="small" :type="i === 0 ? 'primary' : 'default'" @click="$emit('resolveAlert', alert, s.action)">
              {{ s.label }}
            </el-button>
          </div>
        </div>
      </div>
    </div>

    <!-- 提醒面板（可折叠） -->
    <div class="collapsible-section">
      <h3 @click="$emit('toggleReminders')" style="cursor: pointer;">
        养护提醒
        <el-icon :class="{ 'is-rotated': showReminders }" style="transition: transform 0.3s;"><ArrowRight /></el-icon>
      </h3>
      <div v-if="showReminders">
        <div class="sub-tab-buttons" style="margin-bottom: 12px; display: flex; gap: 4px;">
          <el-button size="small" :type="reminderTab === 'pending' ? 'primary' : ''" @click="$emit('toggleReminderTab', 'pending')">待处理</el-button>
          <el-button size="small" :type="reminderTab === 'history' ? 'primary' : ''" @click="$emit('toggleReminderTab', 'history')">已完成</el-button>
        </div>

        <template v-if="reminderTab === 'pending'">
        <el-button size="small" type="primary" @click="$emit('checkReminders')" :loading="reminderLoading" style="margin-bottom: 12px; width: 100%;">
          检查提醒
        </el-button>
        <div v-if="pendingReminders.length === 0" class="empty-tip">
          暂无待处理提醒
        </div>
        <div
          v-for="r in pendingReminders"
          :key="r.id"
          class="reminder-item"
          :class="'reminder-' + r.action"
        >
          <div class="reminder-icon">{{ r.action === 'water' ? '💧' : r.action === 'fertilize' ? '🧪' : '🪴' }}</div>
          <div class="reminder-body">
            <p class="reminder-msg">{{ r.message }}</p>
            <span class="reminder-time">{{ formatTime(r.scheduledAt) }}</span>
          </div>
          <div class="reminder-actions">
            <el-button size="small" type="success" @click="$emit('markReminderDone', r)">完成</el-button>
            <el-button size="small" @click="$emit('markReminderDismissed', r)">忽略</el-button>
          </div>
        </div>
        </template>

        <template v-if="reminderTab === 'history'">
        <div v-if="reminderHistoryLoading" style="text-align: center; padding: 12px;">
          <el-icon class="is-loading"><Loading /></el-icon>
        </div>
        <div v-else-if="reminderHistory.length === 0" class="empty-tip">
          暂无已完成提醒
        </div>
        <div
          v-for="r in reminderHistory"
          :key="r.id"
          class="reminder-item reminder-done"
        >
          <div class="reminder-icon">{{ r.action === 'water' ? '💧' : r.action === 'fertilize' ? '🧪' : '🪴' }}</div>
          <div class="reminder-body">
            <p class="reminder-msg">{{ r.message }}</p>
            <span class="reminder-time">{{ formatTime(r.scheduledAt) }}</span>
          </div>
          <el-tag size="small" :type="r.status === 'done' ? 'success' : 'info'">
            {{ r.status === 'done' ? '已完成' : r.status === 'dismissed' ? '已忽略' : r.status }}
          </el-tag>
        </div>
        </template>
      </div>
    </div>

    <!-- 长期记忆面板（可折叠） -->
    <div class="collapsible-section">
      <h3 @click="$emit('toggleLtm')" style="cursor: pointer;">
        长期记忆
        <el-icon :class="{ 'is-rotated': showLtm }" style="transition: transform 0.3s;"><ArrowRight /></el-icon>
      </h3>
      <div v-if="showLtm">
        <div class="sub-tab-buttons" style="margin-bottom: 12px; display: flex; gap: 4px;">
          <el-button size="small" :type="ltmTab === 'feedback' ? 'primary' : ''" @click="$emit('updateLtmTab', 'feedback')">养护经验</el-button>
          <el-button size="small" :type="ltmTab === 'memory' ? 'primary' : ''" @click="$emit('updateLtmTab', 'memory')">记忆索引</el-button>
        </div>

        <template v-if="ltmTab === 'feedback'">
        <div v-if="feedbackMemories.length > 0" class="feedback-list">
          <div v-for="fb in feedbackMemories" :key="fb.filename" class="feedback-item">
            <div class="feedback-rule">{{ fb.rule }}</div>
            <div class="feedback-why">原因: {{ fb.why }}</div>
            <div class="feedback-apply">应用: {{ fb.howToApply }}</div>
            <el-tag size="small" :type="fb.source === 'user_correction' ? 'danger' : fb.source === 'user_confirmation' ? 'success' : 'info'">
              {{ fb.source === 'user_correction' ? '纠正' : fb.source === 'user_confirmation' ? '确认' : '默认认可' }}
            </el-tag>
          </div>
        </div>
        <div v-else class="empty-tip">暂无反馈记忆</div>
        <el-button size="small" @click="$emit('showAddFeedback')" style="margin-top: 8px; width: 100%;">
          添加养护经验
        </el-button>
        </template>

        <template v-if="ltmTab === 'memory'">
        <div v-if="memoryIndexLoading" style="text-align: center; padding: 12px;">
          <el-icon class="is-loading"><Loading /></el-icon>
        </div>
        <div v-else-if="!memoryIndexContent" class="empty-tip">暂无记忆索引</div>
        <div v-else class="memory-index-content" v-html="renderMemoryIndex(memoryIndexContent)"></div>
        </template>
      </div>
    </div>

    <!-- 每日日志面板（可折叠） -->
    <div class="collapsible-section">
      <h3 @click="showDaily = !showDaily" style="cursor: pointer;">
        每日日志
        <el-icon :class="{ 'is-rotated': showDaily }" style="transition: transform 0.3s;"><ArrowRight /></el-icon>
      </h3>
      <div v-if="showDaily">
        <div v-if="dailyLogsLoading" style="text-align: center; padding: 12px;">
          <el-icon class="is-loading"><Loading /></el-icon>
        </div>
        <div v-else-if="dailyLogs.length === 0" class="empty-tip">
          暂无每日日志，开始对话后自动生成
        </div>
        <div v-else class="daily-list">
          <div v-for="entry in dailyLogs" :key="entry.date" class="daily-item">
            <div class="daily-date">{{ entry.date }}</div>
            <div class="daily-body">{{ entry.body }}</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { Edit, Delete, Loading, Plus, ArrowRight } from '@element-plus/icons-vue'
import axios from 'axios'
import { API_BASE_URL } from '../config.js'
import { formatTime } from '../composables/useUtils.js'

const showDaily = ref(false)

const props = defineProps({
  deviceId: { type: String, default: '' },
  sessions: { type: Array, default: () => [] },
  currentSessionId: { type: String, default: null },
  plants: { type: Array, default: () => [] },
  defaultAvatarUrl: { type: String, default: '' },
  showReminders: { type: Boolean, default: false },
  pendingReminders: { type: Array, default: () => [] },
  reminderLoading: { type: Boolean, default: false },
  reminderTab: { type: String, default: 'pending' },
  reminderHistory: { type: Array, default: () => [] },
  reminderHistoryLoading: { type: Boolean, default: false },
  showLtm: { type: Boolean, default: false },
  ltmTab: { type: String, default: 'feedback' },
  feedbackMemories: { type: Array, default: () => [] },
  memoryIndexContent: { type: String, default: '' },
  memoryIndexLoading: { type: Boolean, default: false },
  dailyLogs: { type: Array, default: () => [] },
  dailyLogsLoading: { type: Boolean, default: false },
  showAlertsPanel: { type: Boolean, default: false },
  activeAlerts: { type: Array, default: () => [] },
  alertLoading: { type: Boolean, default: false },
})

defineEmits([
  'newSession', 'switchSession', 'deleteSession',
  'selectPlant', 'editPlant', 'deletePlant', 'diagnosePlant',
  'toggleAlerts', 'detectAlerts', 'resolveAlert',
  'toggleReminders', 'checkReminders', 'markReminderDone', 'markReminderDismissed',
  'toggleReminderTab',
  'toggleLtm', 'updateLtmTab', 'showAddFeedback',
])

function renderMemoryIndex(content) {
  if (!content) return ''
  let html = content
    .replace(/^# (.+)$/gm, '<h4 class="mi-h1">$1</h4>')
    .replace(/^## (.+)$/gm, '<h5 class="mi-h2">$1</h5>')
    .replace(/^### (.+)$/gm, '<h6 class="mi-h3">$1</h6>')
    .replace(/^- (.+)$/gm, '<div class="mi-item">$1</div>')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/\n{2,}/g, '</div><div class="mi-block">')
  html = '<div class="mi-block">' + html + '</div>'
  return html
}
</script>

<style scoped>
.sidebar {
  padding: 20px;
  background: white;
  height: 100%;
  max-height: 100vh;
  border-right: 1px solid var(--border-light);
  box-shadow: 4px 0 20px rgba(0, 0, 0, 0.03);
  overflow-y: auto;
  overflow-x: hidden;
}

.sidebar h3 {
  margin-bottom: 16px;
  color: var(--text-primary);
  font-size: 15px;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: linear-gradient(135deg, #f0fdf4 0%, #e8f5e9 100%);
  border-radius: 10px;
}

.sidebar h3::before {
  content: '🌿';
  font-size: 18px;
}

.empty-tip {
  color: var(--text-muted);
  font-size: 13px;
  text-align: center;
  padding: 16px 0;
}

.collapsible-section {
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px solid var(--border-light);
}

.collapsible-section h3 {
  margin-bottom: 12px;
  color: var(--text-primary);
  font-size: 14px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 8px;
  user-select: none;
  padding: 8px 12px;
  background: linear-gradient(135deg, #f8f9fa 0%, #f0f2f5 100%);
  border-radius: 10px;
  transition: all 0.3s ease;
}

.collapsible-section h3:hover {
  background: linear-gradient(135deg, #e8f5e9 0%, #d4edda 100%);
}

.reminder-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px;
  margin-bottom: 8px;
  border-radius: 12px;
  background: linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%);
  border-left: 3px solid var(--accent-orange);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.reminder-item:hover {
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08);
  transform: translateX(4px);
}

.reminder-item.reminder-water {
  background: linear-gradient(135deg, #ecf5ff 0%, #d6e9ff 100%);
  border-left-color: var(--accent-blue);
}

.reminder-item.reminder-fertilize {
  background: linear-gradient(135deg, #f0f9eb 0%, #d9f7be 100%);
  border-left-color: var(--primary-color);
}

.reminder-item.reminder-repot {
  background: linear-gradient(135deg, #fdf6ec 0%, #fdebd0 100%);
  border-left-color: var(--accent-orange);
}

.reminder-icon {
  font-size: 22px;
  flex-shrink: 0;
}

.reminder-body {
  flex: 1;
  min-width: 0;
}

.reminder-msg {
  margin: 0 0 6px 0;
  font-size: 13px;
  color: var(--text-primary);
  line-height: 1.5;
}

.reminder-time {
  font-size: 11px;
  color: var(--text-muted);
}

.reminder-actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex-shrink: 0;
}

.reminder-actions .el-button {
  padding: 5px 10px;
  font-size: 11px;
}

.is-rotated {
  transform: rotate(90deg);
}

.feedback-list {
  max-height: 280px;
  overflow-y: auto;
}

.feedback-item {
  padding: 12px;
  margin-bottom: 8px;
  border-radius: 12px;
  background: linear-gradient(135deg, #f0f9eb 0%, #e8f5e9 100%);
  border-left: 3px solid var(--primary-color);
  font-size: 13px;
}

.feedback-rule {
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 6px;
}

.feedback-why {
  color: var(--text-muted);
  font-size: 12px;
  margin-bottom: 4px;
}

.feedback-apply {
  color: var(--primary-color);
  font-size: 12px;
  margin-bottom: 8px;
}

.plant-menu-item {
  padding: 12px !important;
  border-radius: 12px !important;
  margin: 4px 0 !important;
}

.plant-item-content {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
}

.plant-avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  overflow: hidden;
  flex-shrink: 0;
  border: 2px solid var(--border-light);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  display: flex;
  align-items: center;
  justify-content: center;
  background-color: #f5f7fa;
}

.plant-avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.plant-menu-item:hover .plant-avatar {
  border-color: var(--primary-color);
  transform: scale(1.1);
  box-shadow: 0 4px 12px rgba(45, 90, 39, 0.2);
}

.plant-menu-item.is-active .plant-avatar {
  border-color: var(--primary-color);
  box-shadow: 0 0 0 3px rgba(45, 90, 39, 0.15);
}

.plant-actions {
  display: flex;
  gap: 6px;
  margin-left: auto;
  opacity: 0;
  transition: all 0.3s ease;
}

.plant-menu-item:hover .plant-actions {
  opacity: 1;
}

.edit-button, .delete-button {
  padding: 5px;
  min-width: 28px;
  height: 28px;
}

.delete-button {
  background-color: #f56c6c;
  border-color: #f56c6c;
}

.delete-button:hover {
  background-color: #f78989;
  border-color: #f78989;
}

.health-badge {
  display: inline-block;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  text-align: center;
  line-height: 22px;
  font-size: 14px;
  font-weight: bold;
  color: #fff;
  margin-left: 6px;
}
.health-badge.warning { background: var(--accent-orange); }
.health-badge.critical { background: #f56c6c; }
.health-button { padding: 0; min-width: 28px; height: 28px; font-size: 16px; line-height: 28px; }

.session-section {
  margin-bottom: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--border-light);
}

.session-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.session-header h3 {
  margin: 0;
  color: var(--text-primary);
  font-size: 15px;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: linear-gradient(135deg, #f0f9ff 0%, #e3f2fd 100%);
  border-radius: 10px;
}

.session-header h3::before {
  content: '💬';
  font-size: 16px;
}

.session-list {
  margin-top: 10px;
  max-height: 180px;
  overflow-y: auto;
}

.session-item {
  display: flex;
  align-items: center;
  padding: 10px 12px;
  margin-bottom: 6px;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  background: #fafbfc;
}

.session-item:hover {
  background: linear-gradient(135deg, #f0fdf4 0%, #e8f5e9 100%);
  transform: translateX(4px);
}

.session-item.is-active {
  background: linear-gradient(135deg, #e8f5e9 0%, #d4edda 100%);
  border-left: 3px solid var(--primary-color);
}

.session-info {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}

.session-title {
  display: block;
  font-size: 13px;
  color: var(--text-primary);
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.session-meta {
  display: block;
  font-size: 11px;
  color: var(--text-muted);
  margin-top: 4px;
}

.session-delete {
  opacity: 0;
  flex-shrink: 0;
  background: #f56c6c;
  border-color: #f56c6c;
}

.session-item:hover .session-delete {
  opacity: 1;
}

.reminder-done {
  opacity: 0.6;
  background: #f5f7fa !important;
  border-left-color: var(--border-medium) !important;
}

.memory-index-content {
  font-size: 12px;
  line-height: 1.6;
  color: var(--text-secondary);
  max-height: 300px;
  overflow-y: auto;
  padding: 8px;
  background: #fafbfc;
  border-radius: 10px;
}

.mi-h1 { font-size: 14px; font-weight: 700; color: var(--text-primary); margin: 12px 0 8px; }
.mi-h2 { font-size: 13px; font-weight: 600; color: var(--text-primary); margin: 10px 0 6px; }
.mi-h3 { font-size: 12px; font-weight: 600; color: var(--text-secondary); margin: 8px 0 4px; }
.mi-item { padding: 3px 0; color: var(--text-secondary); }
.mi-block { margin-bottom: 8px; }

.daily-list {
  max-height: 200px;
  overflow-y: auto;
}

.daily-item {
  padding: 10px;
  margin-bottom: 8px;
  border-radius: 10px;
  background: #fafbfc;
  border-left: 3px solid var(--accent-blue);
}

.daily-date {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 4px;
}

.daily-body {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.5;
}

@media (max-width: 768px) {
  .sidebar {
    padding: 16px;
  }
}

.smart-alert-item {
  background: #fafafa;
  border-radius: 8px;
  padding: 10px;
  margin-bottom: 8px;
  border-left: 3px solid #909399;
}
.smart-alert-item.alert-high { border-left-color: #f56c6c; background: #fef0f0; }
.smart-alert-item.alert-medium { border-left-color: #e6a23c; background: #fdf6ec; }
.smart-alert-item.alert-low { border-left-color: #409eff; background: #ecf5ff; }
.alert-header-row { display: flex; align-items: center; gap: 8px; margin-bottom: 4px; }
.alert-plant { font-size: 13px; font-weight: 500; color: #303133; }
.alert-msg { font-size: 12px; color: #303133; margin: 4px 0 2px; }
.alert-detail { font-size: 11px; color: #909399; margin: 0 0 6px; }
.alert-actions { display: flex; gap: 6px; }
</style>