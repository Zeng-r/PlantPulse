<template>
  <el-dialog
    :model-value="modelValue"
    @update:model-value="$emit('update:modelValue', $event)"
    :title="'照片对比' + (data?.entry1?.timestamp ? ' | ' + formatDate(data.entry1.timestamp) + ' ← vs → ' + formatDate(data.entry2.timestamp) : '')"
    width="720px"
    append-to-body
  >
    <div v-if="data" class="compare-container">
      <!-- 双栏对比 -->
      <div class="compare-panels">
        <div class="compare-panel">
          <div class="compare-label">照片 A</div>
          <div class="compare-photo">
            <img v-if="data.entry1?.photo" :src="data.entry1.photo" alt="照片 A" />
            <span v-else>无照片</span>
          </div>
          <div class="compare-stats">
            <div class="stat" v-if="data.entry1?.healthScore != null">
              <span class="stat-label">健康</span>
              <span class="stat-value" :class="healthColor(data.entry1.healthScore)">{{ data.entry1.healthScore }}分</span>
            </div>
            <div class="stat" v-if="data.entry1?.heightCm != null">
              <span class="stat-label">高度</span>
              <span class="stat-value">{{ data.entry1.heightCm }}cm</span>
            </div>
            <div class="stat" v-if="data.entry1?.leafCount != null">
              <span class="stat-label">叶片</span>
              <span class="stat-value">{{ data.entry1.leafCount }}片</span>
            </div>
          </div>
        </div>

        <div class="compare-divider">
          <span class="vs-badge">VS</span>
        </div>

        <div class="compare-panel">
          <div class="compare-label">照片 B</div>
          <div class="compare-photo">
            <img v-if="data.entry2?.photo" :src="data.entry2.photo" alt="照片 B" />
            <span v-else>无照片</span>
          </div>
          <div class="compare-stats">
            <div class="stat" v-if="data.entry2?.healthScore != null">
              <span class="stat-label">健康</span>
              <span class="stat-value" :class="healthColor(data.entry2.healthScore)">{{ data.entry2.healthScore }}分</span>
            </div>
            <div class="stat" v-if="data.entry2?.heightCm != null">
              <span class="stat-label">高度</span>
              <span class="stat-value">{{ data.entry2.heightCm }}cm</span>
            </div>
            <div class="stat" v-if="data.entry2?.leafCount != null">
              <span class="stat-label">叶片</span>
              <span class="stat-value">{{ data.entry2.leafCount }}片</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 差异面板 -->
      <div class="diff-panel">
        <h4>差异分析</h4>
        <div class="diff-items">
          <div class="diff-item" v-if="data.diff?.healthDelta !== undefined">
            <span class="diff-label">健康变化</span>
            <span class="diff-value" :class="data.diff.healthDelta > 0 ? 'positive' : data.diff.healthDelta < 0 ? 'negative' : ''">
              {{ data.diff.healthDelta > 0 ? '+' : '' }}{{ data.diff.healthDelta }} 分
            </span>
          </div>
          <div class="diff-item" v-if="data.diff?.heightDelta !== undefined">
            <span class="diff-label">高度变化</span>
            <span class="diff-value" :class="data.diff.heightDelta > 0 ? 'positive' : ''">
              {{ data.diff.heightDelta > 0 ? '+' : '' }}{{ data.diff.heightDelta }} cm
            </span>
          </div>
          <div class="diff-item" v-if="data.diff?.leafDelta !== undefined">
            <span class="diff-label">叶片变化</span>
            <span class="diff-value" :class="data.diff.leafDelta > 0 ? 'positive' : ''">
              {{ data.diff.leafDelta > 0 ? '+' : '' }}{{ data.diff.leafDelta }} 片
            </span>
          </div>
          <div class="diff-summary" v-if="data.diff?.summary">
            📊 {{ data.diff.summary }}
          </div>
          <div class="diff-summary ai-summary" v-if="data.diff?.aiSummary">
            🤖 {{ data.diff.aiSummary }}
          </div>
        </div>
      </div>
    </div>
    <div v-else class="compare-empty">对比数据加载中...</div>
  </el-dialog>
</template>

<script setup>
defineProps({
  modelValue: { type: Boolean, default: false },
  data: { type: Object, default: null },
})

defineEmits(['update:modelValue'])

function healthColor(score) {
  if (score >= 80) return 'text-success'
  if (score >= 50) return 'text-warning'
  return 'text-danger'
}

function formatDate(ts) {
  if (!ts) return ''
  try { return new Date(ts).toLocaleDateString('zh-CN') } catch { return ts.substring(0, 10) }
}
</script>

<style scoped>
.compare-container { display: flex; flex-direction: column; gap: 20px; }

.compare-panels {
  display: flex;
  gap: 0;
  align-items: flex-start;
}

.compare-panel {
  flex: 1;
  text-align: center;
}

.compare-label {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
  margin-bottom: 10px;
}

.compare-photo {
  width: 100%;
  aspect-ratio: 1;
  border-radius: 12px;
  overflow: hidden;
  background: #f5f7fa;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 2px solid var(--border-light);
}
.compare-photo img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.compare-divider {
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 0 16px;
}
.vs-badge {
  font-size: 14px;
  font-weight: 700;
  color: var(--accent-orange);
  background: #fdf6ec;
  padding: 6px 12px;
  border-radius: 20px;
}

.compare-stats {
  display: flex;
  gap: 12px;
  justify-content: center;
  margin-top: 10px;
  flex-wrap: wrap;
}
.stat {
  display: flex;
  flex-direction: column;
  align-items: center;
}
.stat-label { font-size: 11px; color: var(--text-muted); }
.stat-value { font-size: 14px; font-weight: 700; color: var(--text-primary); }
.text-success { color: #67c23a; }
.text-warning { color: #e6a23c; }
.text-danger { color: #f56c6c; }

.diff-panel {
  background: linear-gradient(135deg, #f0f9ff 0%, #e8f5e9 100%);
  border-radius: 12px;
  padding: 16px;
}
.diff-panel h4 {
  margin: 0 0 12px 0;
  font-size: 15px;
  color: var(--text-primary);
}

.diff-items { display: flex; flex-direction: column; gap: 8px; }

.diff-item {
  display: flex;
  justify-content: space-between;
  padding: 8px 12px;
  background: white;
  border-radius: 8px;
}
.diff-label { font-size: 13px; color: var(--text-secondary); }
.diff-value { font-size: 14px; font-weight: 700; }
.positive { color: #67c23a; }
.negative { color: #f56c6c; }

.diff-summary {
  margin-top: 4px;
  padding: 10px;
  font-size: 13px;
  color: var(--text-primary);
  background: white;
  border-radius: 8px;
  font-weight: 500;
}
.ai-summary {
  background: linear-gradient(135deg, #fff8e1, #fff3e0);
  border-left: 3px solid var(--accent-orange);
}

.compare-empty {
  text-align: center;
  padding: 32px;
  color: var(--text-muted);
}
</style>
