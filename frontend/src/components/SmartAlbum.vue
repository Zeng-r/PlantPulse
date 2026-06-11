<template>
  <div class="smart-album">
    <!-- 顶部操作栏 -->
    <div class="album-toolbar">
      <el-button size="small" type="primary" @click="triggerUpload" :loading="loading">
        <el-icon><Camera /></el-icon> 拍照/上传
      </el-button>
      <input ref="uploadInput" type="file" accept="image/*" style="display:none" @change="onFilePicked" />

      <el-button-group size="small">
        <el-button :type="viewMode === 'timeline' ? 'primary' : ''" @click="viewMode = 'timeline'">时间线</el-button>
        <el-button :type="viewMode === 'grid' ? 'primary' : ''" @click="viewMode = 'grid'">网格</el-button>
      </el-button-group>

      <el-select v-model="filterTag" size="small" placeholder="分类筛选" clearable style="width: 120px;" @change="$emit('filterChange', filterTag)">
        <el-option v-for="t in availableTags" :key="t" :label="t" :value="t" />
      </el-select>

      <el-button
        v-if="selectedForCompare.length === 2"
        size="small"
        type="warning"
        @click="onCompare"
        :loading="compareLoading"
      >
        对比选中 ({{ selectedForCompare.length }})
      </el-button>
    </div>

    <!-- 时间线视图 -->
    <div v-if="viewMode === 'timeline'" class="album-timeline">
      <div v-if="loading" class="album-loading">加载中...</div>
      <div v-else-if="!filteredEntries.length" class="album-empty">
        <p>📸 暂无照片</p>
        <p class="hint">上传第一张照片，AI 将自动分析植物健康状态</p>
      </div>
      <div v-else class="timeline-list">
        <div
          v-for="entry in filteredEntries"
          :key="entry.id"
          class="timeline-item"
          :class="{ 'selected-for-compare': selectedForCompare.includes(entry.id) }"
        >
          <div class="timeline-dot" :class="'dot-' + (entry.healthStatus || 'unknown')"></div>
          <div class="timeline-card">
            <div class="card-photo" @click="previewPhoto = entry.photo">
              <img v-if="entry.photo" :src="entry.photo" :alt="entry.timestamp" />
              <span v-else class="no-photo">🌱</span>
            </div>
            <div class="card-body">
              <div class="card-header">
                <span class="card-date">{{ formatDate(entry.timestamp) }}</span>
                <el-tag v-if="entry.healthScore != null" size="small" :type="healthTagType(entry.healthScore)">
                  {{ healthEmoji(entry.healthStatus) }} {{ entry.healthScore }}分
                </el-tag>
                <span v-else class="card-pending-tag card-pending-failed">
                  ⚠️ 分析未完成
                  <el-button size="small" link type="primary" @click="onReanalyze(entry.id)" :loading="reanalyzingId === entry.id">重新分析</el-button>
                </span>
              </div>

              <div class="card-meta" v-if="entry.heightCm != null || entry.leafCount != null">
                <span v-if="entry.heightCm != null" class="meta-item">📏 {{ entry.heightCm }} cm</span>
                <span v-if="entry.leafCount != null" class="meta-item">🍃 {{ entry.leafCount }} 片</span>
              </div>

              <div class="card-tags" v-if="entry.autoTags?.length">
                <el-tag v-for="t in entry.autoTags" :key="t" size="small" type="success" effect="plain">{{ t }}</el-tag>
              </div>

              <div class="card-issues" v-if="entry.healthIssues?.length">
                <span v-for="issue in entry.healthIssues" :key="issue" class="issue-chip">⚠️ {{ issue }}</span>
              </div>

              <div class="card-notes" v-if="entry.notes">{{ entry.notes }}</div>

              <div class="card-actions">
                <el-button size="small" text @click="openEdit(entry)">✏️ 编辑</el-button>
                <el-button size="small" text :type="selectedForCompare.includes(entry.id) ? 'warning' : ''" @click="toggleCompareSelect(entry.id)">
                  {{ selectedForCompare.includes(entry.id) ? '✓ 已选' : '☐ 对比' }}
                </el-button>
                <el-button size="small" text type="danger" @click="onDelete(entry.id)">🗑 删除</el-button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 网格视图 -->
    <div v-if="viewMode === 'grid'" class="album-grid">
      <div v-if="loading" class="album-loading">加载中...</div>
      <div v-else-if="!filteredEntries.length" class="album-empty">暂无照片</div>
      <div v-else class="grid-container">
        <div
          v-for="entry in filteredEntries"
          :key="entry.id"
          class="grid-item"
          :class="{ 'selected-for-compare': selectedForCompare.includes(entry.id) }"
          @click="previewPhoto = entry.photo"
        >
          <img v-if="entry.photo" :src="entry.photo" :alt="entry.timestamp" />
          <span v-else class="no-photo">🌱</span>
          <div class="grid-overlay">
            <span v-if="entry.healthScore != null" class="grid-score" :class="'score-' + (entry.healthStatus || '')">{{ entry.healthScore }}</span>
            <el-button size="small" circle @click.stop="toggleCompareSelect(entry.id)" class="grid-compare-btn">
              {{ selectedForCompare.includes(entry.id) ? '✓' : '☐' }}
            </el-button>
          </div>
          <div class="grid-date">{{ formatDateShort(entry.timestamp) }}</div>
        </div>
      </div>
    </div>

    <!-- 编辑弹窗 -->
    <el-dialog v-model="showEdit" title="编辑记录" width="360px" append-to-body>
      <el-form v-if="editingEntry" label-width="80px" size="small">
        <el-form-item label="高度(cm)">
          <el-input-number v-model="editForm.heightCm" :min="0" :max="500" :precision="1" style="width: 100%;" />
        </el-form-item>
        <el-form-item label="叶片数">
          <el-input-number v-model="editForm.leafCount" :min="0" :max="999" style="width: 100%;" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="editForm.notes" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showEdit = false">取消</el-button>
        <el-button type="primary" @click="onSaveEdit">保存</el-button>
      </template>
    </el-dialog>

    <!-- 照片预览 -->
    <el-dialog :model-value="!!previewPhoto" @update:model-value="previewPhoto = null" title="照片预览" width="500px" append-to-body>
      <img v-if="previewPhoto" :src="previewPhoto" style="width:100%;border-radius:12px" />
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Camera } from '@element-plus/icons-vue'
import { useAlbum } from '../composables/useAlbum.js'

const props = defineProps({
  deviceId: { type: String, required: true },
  plantId: { type: String, required: true },
})

const emit = defineEmits(['refresh'])

const {
  entries, loading, viewMode: albumViewMode, filterTag: albumFilterTag,
  selectedForCompare, compareResult, compareLoading,
  filteredEntries, availableTags,
  loadEntries, uploadPhoto, deleteEntry, updateEntry, reanalyzeEntry,
  comparePhotos, toggleCompareSelect, clearCompare,
} = useAlbum()

const reanalyzingId = ref(null)

// 本地引用，双向绑定
const viewMode = ref('timeline')
const filterTag = ref('')
const uploadInput = ref(null)
const previewPhoto = ref(null)
const showEdit = ref(false)
const editingEntry = ref(null)
const editForm = ref({ heightCm: null, leafCount: null, notes: '' })

// 同步 composable 状态
watch(viewMode, (v) => { albumViewMode.value = v })
watch(filterTag, (v) => { albumFilterTag.value = v })
watch(() => props.plantId, (id) => {
  if (id) loadEntries(props.deviceId, id)
}, { immediate: true })

function triggerUpload() {
  uploadInput.value?.click()
}

function onFilePicked(e) {
  const file = e.target.files[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = async (ev) => {
    const image = ev.target.result
    await uploadPhoto(props.deviceId, props.plantId, image)
    emit('refresh')
  }
  reader.readAsDataURL(file)
  uploadInput.value.value = ''
}

async function onCompare() {
  if (selectedForCompare.value.length !== 2) return
  const [id1, id2] = selectedForCompare.value
  const result = await comparePhotos(props.deviceId, props.plantId, id1, id2)
  if (result) {
    emit('compareReady', result)
  }
}

async function onReanalyze(entryId) {
  reanalyzingId.value = entryId
  try {
    await reanalyzeEntry(props.deviceId, props.plantId, entryId)
    emit('refresh')
  } finally {
    reanalyzingId.value = null
  }
}

async function onDelete(entryId) {
  try {
    await ElMessageBox.confirm('确定删除这张照片吗？', '确认', { type: 'warning' })
    await deleteEntry(props.deviceId, props.plantId, entryId)
    emit('refresh')
  } catch { /* cancelled */ }
}

function openEdit(entry) {
  editingEntry.value = entry
  editForm.value = {
    heightCm: entry.heightCm ?? null,
    leafCount: entry.leafCount ?? null,
    notes: entry.notes || '',
  }
  showEdit.value = true
}

async function onSaveEdit() {
  if (!editingEntry.value) return
  await updateEntry(props.deviceId, props.plantId, editingEntry.value.id, editForm.value)
  showEdit.value = false
  editingEntry.value = null
  emit('refresh')
}

function formatDate(ts) {
  if (!ts) return ''
  try {
    const d = new Date(ts)
    return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`
  } catch { return ts.substring(0, 16) }
}

function formatDateShort(ts) {
  if (!ts) return ''
  try {
    const d = new Date(ts)
    return `${d.getMonth()+1}/${d.getDate()}`
  } catch { return '' }
}

function healthTagType(score) {
  if (score >= 80) return 'success'
  if (score >= 50) return 'warning'
  return 'danger'
}

function healthEmoji(status) {
  if (status === 'healthy') return '🟢'
  if (status === 'warning') return '🟡'
  if (status === 'critical') return '🔴'
  return '⚪'
}

defineExpose({ loadEntries })
</script>

<style scoped>
.smart-album { padding: 0; }

.album-toolbar {
  display: flex;
  gap: 8px;
  margin-bottom: 16px;
  align-items: center;
  flex-wrap: wrap;
}

.album-timeline, .album-grid { min-height: 120px; }

.album-loading, .album-empty {
  text-align: center;
  padding: 32px;
  color: var(--text-muted);
  font-size: 14px;
}
.album-empty .hint {
  font-size: 12px;
  color: var(--text-muted);
  margin-top: 8px;
}

/* 时间线 */
.timeline-list { position: relative; padding-left: 20px; }

.timeline-list::before {
  content: '';
  position: absolute;
  left: 8px;
  top: 0;
  bottom: 0;
  width: 2px;
  background: var(--border-light);
}

.timeline-item {
  position: relative;
  margin-bottom: 16px;
  transition: all 0.3s;
}
.timeline-item.selected-for-compare .timeline-card {
  border: 2px solid var(--accent-orange);
  box-shadow: 0 0 12px rgba(230, 162, 60, 0.3);
}

.timeline-dot {
  position: absolute;
  left: -16px;
  top: 16px;
  width: 12px;
  height: 12px;
  border-radius: 50%;
  background: var(--border-medium);
  border: 2px solid white;
  z-index: 1;
}
.dot-healthy { background: #67c23a; }
.dot-warning { background: #e6a23c; }
.dot-critical { background: #f56c6c; }
.dot-unknown { background: #c0c4cc; }

.timeline-card {
  display: flex;
  gap: 12px;
  background: white;
  border-radius: 12px;
  padding: 12px;
  border: 1px solid var(--border-light);
  transition: all 0.3s;
}
.timeline-card:hover {
  box-shadow: 0 4px 16px rgba(0,0,0,0.08);
}

.card-photo {
  width: 80px;
  height: 80px;
  flex-shrink: 0;
  border-radius: 10px;
  overflow: hidden;
  cursor: pointer;
  background: #f5f7fa;
  display: flex;
  align-items: center;
  justify-content: center;
}
.card-photo img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.no-photo { font-size: 28px; }

.card-body { flex: 1; min-width: 0; }

.card-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.card-date { font-size: 13px; font-weight: 600; color: var(--text-primary); }
.card-pending-tag { font-size: 11px; color: var(--text-muted); display: inline-flex; align-items: center; gap: 4px; }
.card-pending-failed { color: #e6a23c; }

.card-meta {
  display: flex;
  gap: 12px;
  margin-bottom: 4px;
}
.meta-item { font-size: 12px; color: var(--text-secondary); }

.card-tags { display: flex; gap: 4px; margin-bottom: 4px; flex-wrap: wrap; }

.card-issues { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 4px; }
.issue-chip {
  font-size: 11px;
  color: #e6a23c;
  background: #fdf6ec;
  padding: 2px 8px;
  border-radius: 10px;
}

.card-notes { font-size: 12px; color: var(--text-muted); margin-bottom: 4px; }

.card-actions {
  display: flex;
  gap: 4px;
  margin-top: 4px;
}

/* 网格 */
.grid-container {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(120px, 1fr));
  gap: 10px;
}

.grid-item {
  position: relative;
  aspect-ratio: 1;
  border-radius: 10px;
  overflow: hidden;
  cursor: pointer;
  border: 2px solid transparent;
  transition: all 0.3s;
  background: #f5f7fa;
}
.grid-item img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.grid-item:hover { transform: scale(1.03); }
.grid-item.selected-for-compare { border-color: var(--accent-orange); }

.grid-overlay {
  position: absolute;
  top: 4px;
  right: 4px;
  display: flex;
  gap: 4px;
  align-items: center;
}
.grid-score {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 6px;
  border-radius: 8px;
  color: white;
}
.score-healthy { background: #67c23a; }
.score-warning { background: #e6a23c; }
.score-critical { background: #f56c6c; }

.grid-compare-btn { opacity: 0; }
.grid-item:hover .grid-compare-btn { opacity: 1; }

.grid-date {
  position: absolute;
  bottom: 4px;
  left: 4px;
  font-size: 10px;
  color: white;
  background: rgba(0,0,0,0.5);
  padding: 1px 6px;
  border-radius: 6px;
}
</style>
