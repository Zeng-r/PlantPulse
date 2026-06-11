# Findings & Decisions

## Requirements
- 输入栏拍照按钮支持两种模式：识别植物 / 诊断病害
- 使用 Element Plus `el-dropdown` split-button 实现
- 模式切换后按钮文字、图标、颜色跟随变化
- 诊断模式下拍照直接调用 `/api/diagnose`，不再走 `/api/chat`
- 侧边栏 🏥 入口保持不变

## Research Findings
- 现有 `el-upload` 包裹在 `input-area` 中（ChatView.vue:173-175）
- `handleImageUpload` 中有复杂的条件判断：`pendingDiagnosePlant` → `detectDiseaseIntent` → 默认识别
- 后端 `/api/diagnose/{device_id}` 接口已完整实现（diagnose.py）
- Element Plus `el-dropdown` 支持 `split-button` 属性（v2.2.0+）
- `DiagnosisCard` 组件已完整，支持 final/followup 两种模式
- `needConfirm` 植物选择器 UI 已存在（ChatView.vue:152-159）

## Technical Decisions
| Decision | Rationale |
|----------|-----------|
| 使用 el-dropdown split-button | 原生支持，无需造轮子 |
| photoMode 默认 'identify' | 向后兼容 |
| 诊断模式 type="warning" | 视觉区分 |
| detectDiseaseIntent 保留在 sendMessage | 文字诊断快捷入口仍有用 |

## Issues Encountered
| Issue | Resolution |
|-------|------------|
|       |            |

## Resources
- Design spec: `docs/superpowers/specs/2026-06-08-photo-diagnosis-mode-design.md`
- ChatView: `frontend/src/views/ChatView.vue`
- DiagnosisCard: `frontend/src/components/DiagnosisCard.vue`
- Backend diagnose: `backend/routers/diagnose.py`
- Element Plus dropdown: https://element-plus.org/en-US/component/dropdown.html
