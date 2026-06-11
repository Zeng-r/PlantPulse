<template>
  <div class="diagnosis-card">
    <!-- 植物名称 -->
    <div class="diag-header" v-if="plantName">
      <span class="diag-plant-icon">🌿</span>
      <span class="diag-plant-name">{{ plantName }}</span>
      <el-tag v-if="archived" size="small" type="success" effect="plain">已归档</el-tag>
    </div>

    <!-- 严重度 -->
    <div class="diag-severity-row">
      <span class="diag-label">⚠️ 严重程度：</span>
      <el-tag :type="severityType" size="small">{{ severityLabel }}</el-tag>
    </div>

    <!-- 追问模式 -->
    <div v-if="mode === 'followup'" class="diag-followup">
      <div class="diag-followup-findings" v-if="preliminaryFindings">
        <h5>🔎 初步判断</h5>
        <p>{{ preliminaryFindings }}</p>
      </div>
      <div class="diag-followup-questions" v-if="followupQuestions.length">
        <h5>❓ 需要更多信息</h5>
        <div v-for="(q, i) in followupQuestions" :key="i" class="followup-q-item">
          <span class="followup-q-num">{{ i + 1 }}.</span>
          <span class="followup-q-text">{{ q }}</span>
        </div>
      </div>
      <div class="diag-followup-input">
        <el-input
          v-model="followupAnswer"
          type="textarea"
          :rows="2"
          placeholder="请回答以上问题，补充更多细节..."
          size="small"
        />
        <el-button size="small" type="primary" @click="onSubmitFollowup" :loading="followupSubmitting">
          补充信息并重新诊断
        </el-button>
      </div>
    </div>

    <!-- 环境数据展示 -->
    <div class="diag-env-data" v-if="envData.length">
      <h5>🌍 环境参考</h5>
      <div v-for="(d, i) in envData" :key="i" class="env-data-item">{{ d }}</div>
    </div>

    <!-- 病因列表 -->
    <div class="diag-section" v-if="causes.length">
      <h5>🔍 可能病因</h5>
      <div v-for="(c, i) in causes" :key="i" class="diag-cause-item">
        <span class="diag-cause-rank">{{ ['🥇','🥈','🥉'][i] || '▪' }}</span>
        <span class="diag-cause-text">{{ c.cause }}</span>
        <span class="diag-cause-prob" v-if="c.probability">{{ (c.probability * 100).toFixed(0) }}%</span>
      </div>
    </div>

    <!-- 解决方案 -->
    <div class="diag-section" v-if="solutions.length">
      <h5>💊 处理建议</h5>
      <div v-for="(s, i) in solutions" :key="i" class="diag-solution-item">
        <span class="diag-solution-num">{{ i + 1 }}</span>
        <span class="diag-solution-text">{{ s }}</span>
      </div>
    </div>

    <!-- 预防 -->
    <div class="diag-section diag-prevention" v-if="prevention">
      <h5>📝 预防措施</h5>
      <p>{{ prevention }}</p>
    </div>

    <!-- 操作按钮 -->
    <div class="diag-actions" v-if="!archived && plantId">
      <el-button size="small" type="primary" @click="$emit('archive', { plantId, diagnosis })">
        归档到植物档案
      </el-button>
      <el-button size="small" @click="$emit('addToAlbum', { plantId, diagnosis })">
        📸 加入相册
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  plantName: { type: String, default: '' },
  plantId: { type: String, default: '' },
  diagnosis: { type: Object, default: () => ({}) },
  archived: { type: Boolean, default: false },
  mode: { type: String, default: 'final' },  // 'final' | 'followup'
  preliminaryFindings: { type: String, default: '' },
  followupQuestions: { type: Array, default: () => [] },
  envData: { type: Array, default: () => [] },
})

const emit = defineEmits(['archive', 'addToAlbum', 'answerFollowup'])

const followupAnswer = ref('')
const followupSubmitting = ref(false)

function onSubmitFollowup() {
  const answer = followupAnswer.value.trim()
  if (!answer) return
  followupSubmitting.value = true
  emit('answerFollowup', answer)
}

const severityLabel = computed(() => {
  const map = { mild: '轻度', medium: '中度', severe: '重度', urgent: '紧急' }
  return map[props.diagnosis?.severity] || '中度'
})

const severityType = computed(() => {
  const map = { mild: 'success', medium: 'warning', severe: 'danger', urgent: 'danger' }
  return map[props.diagnosis?.severity] || 'warning'
})

const causes = computed(() => props.diagnosis?.causes || [])
const solutions = computed(() => props.diagnosis?.solutions || [])
const prevention = computed(() => props.diagnosis?.prevention || '')
</script>

<style scoped>
.diagnosis-card {
  background: linear-gradient(135deg, #fffbf0 0%, #fef9e7 100%);
  border: 1px solid #f5d76e;
  border-radius: 14px;
  padding: 16px;
  margin: 8px 0;
}

.diag-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}
.diag-plant-icon { font-size: 20px; }
.diag-plant-name { font-weight: 700; font-size: 15px; color: #303133; }

.diag-severity-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
  padding: 8px 12px;
  background: rgba(255,255,255,0.7);
  border-radius: 8px;
}
.diag-label { font-size: 13px; font-weight: 600; color: #606266; }

.diag-section { margin-bottom: 14px; }
.diag-section h5 {
  margin: 0 0 8px 0;
  font-size: 13px;
  font-weight: 700;
  color: #303133;
}

.diag-cause-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  background: white;
  border-radius: 8px;
  margin-bottom: 4px;
}
.diag-cause-text { flex: 1; font-size: 13px; color: #303133; }
.diag-cause-prob {
  font-size: 12px;
  font-weight: 600;
  color: #e6a23c;
  background: #fdf6ec;
  padding: 2px 8px;
  border-radius: 10px;
}

.diag-solution-item {
  display: flex;
  gap: 8px;
  padding: 4px 0;
  font-size: 13px;
  color: #606266;
  line-height: 1.6;
}
.diag-solution-num {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--primary-color);
  color: white;
  font-size: 11px;
  font-weight: 700;
  text-align: center;
  line-height: 20px;
  flex-shrink: 0;
}

.diag-prevention {
  background: #f0fdf4;
  border-radius: 10px;
  padding: 10px 14px;
}
.diag-prevention p { margin: 0; font-size: 13px; color: #2d5a27; line-height: 1.6; }

.diag-followup {
  background: #f0f9ff;
  border-radius: 12px;
  padding: 14px;
  margin-bottom: 14px;
  border: 1px dashed #91caff;
}
.diag-followup-findings { margin-bottom: 10px; }
.diag-followup-findings h5 { margin: 0 0 4px; font-size: 13px; }
.diag-followup-findings p { margin: 0; font-size: 13px; color: #606266; line-height: 1.5; }

.diag-followup-questions { margin-bottom: 10px; }
.diag-followup-questions h5 { margin: 0 0 6px; font-size: 13px; }
.followup-q-item { display: flex; gap: 6px; padding: 4px 0; font-size: 13px; color: #303133; }
.followup-q-num { font-weight: 700; color: #409eff; }

.diag-followup-input { display: flex; gap: 8px; align-items: flex-start; }

.diag-env-data {
  background: #f5f7fa;
  border-radius: 10px;
  padding: 10px 14px;
  margin-bottom: 14px;
}
.diag-env-data h5 { margin: 0 0 4px; font-size: 12px; color: #909399; }
.env-data-item { font-size: 11px; color: #909399; line-height: 1.5; }

.diag-actions {
  display: flex;
  gap: 8px;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #f0e5c0;
}
</style>
