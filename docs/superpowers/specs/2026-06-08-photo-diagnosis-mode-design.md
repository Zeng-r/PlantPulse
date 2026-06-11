# 拍照模式切换 — 识别植物 / 诊断病害

**日期**: 2026-06-08  
**状态**: 已确认  
**范围**: 前端 ChatView 输入栏按钮重构

---

## 目标

将 ChatView 输入栏的单一"拍照识别"按钮重构为**可切换模式的下拉按钮**，支持两种拍照模式：

| 模式 | 图标 | 行为 |
|------|------|------|
| 识别植物 | 📷 | 拍照 → PlantNet 识别 → 返回植物信息 + 养护建议 |
| 诊断病害 | 🏥 | 拍照 → PlantNet 自动匹配植物 → LLM 病情诊断 → DiagnosisCard |

---

## 用户故事

1. **在家养护用户**看到植物叶子发黄 → 切换到"诊断病害"模式 → 拍照 → 获得病因+处理建议
2. **逛花市用户**看到不认识的植物 → 默认"识别植物"模式 → 拍照 → 知道是什么植物
3. **从侧边栏进入**：点击植物旁的 🏥 → 自动创建诊断会话 → 拍照/描述症状 → 诊断结果关联到该植物

---

## UI 设计

### 按钮外观

```
输入栏: [📷 识别植物 ▾] [🎤 语音] [________________输入框________________] [发送]
```

- 使用 Element Plus `el-dropdown` split-button
- **点击主按钮**：执行当前选中模式
- **点击箭头 ▾**：展开下拉菜单切换模式
- 切换后按钮文字和图标随之更新
- 记住上次选择的模式（session 内持久化）

### 下拉菜单

```
┌─────────────────┐
│ 📷 识别植物      │  ← 当前选中项高亮
│ 🏥 诊断病害      │
└─────────────────┘
```

### 模式视觉区分

- "识别植物"模式：按钮保持现有绿色 primary 风格
- "诊断病害"模式：按钮使用 warning 色调（橙黄色），暗示"诊断/警告"语义

---

## 数据流

### 识别植物流程（不变）

```
拍照 → /api/chat (image) → PlantNet 识别 → LLM 养护建议 → plantInfo card
```

### 诊断病害流程

```
拍照 → /api/diagnose/{device_id} (image, symptoms?, plantId?)
         │
         ├─ plantId 存在（侧边栏入口）→ 直接诊断
         └─ plantId 为空（按钮入口）
              └─ PlantNet 识别 → 匹配植物库
                   ├─ 匹配成功 → 自动关联，诊断
                   └─ 匹配失败/模糊 → needConfirm=true
                        └─ 前端展示植物选择器 → 用户选择 → 诊断
         │
         └─ 返回 DiagnosisCard（final 或 followup 模式）
```

---

## 改动清单

### [ChatView.vue](frontend/src/views/ChatView.vue)

**模板改动**：
- 移除现有 `<el-upload>` 包裹的"拍照识别"按钮
- 替换为 `<el-dropdown split-button>` 结构：
  - 主按钮：`@click` 触发当前模式的拍照
  - 下拉菜单：两个 `el-dropdown-item`，切换 `photoMode`
- 按钮 `type` 和图标随 `photoMode` 动态变化

**脚本改动**：
- 新增 `photoMode` ref：`'identify'` | `'diagnose'`，默认 `'identify'`
- 新增 `switchPhotoMode(mode)` 函数
- 简化 `handleImageUpload`：
  - 移除 `detectDiseaseIntent` 判断（意图由模式决定）
  - `photoMode === 'diagnose'` 时直接走诊断流程
  - `photoMode === 'identify'` 时走现有识别流程
  - `pendingDiagnosePlant` 仍保留给侧边栏入口

**保留的逻辑**：
- `detectDiseaseIntent()` 函数（行 768-772）：**保留**，`sendMessage` 中文字症状检测继续使用
- `sendMessage()` 中 `pendingDiagnosePlant` + `detectDiseaseIntent` 判断（行 394-410）：**保留**，文字症状描述仍有价值

**移除的逻辑**：
- `handleImageUpload` 中 `detectDiseaseIntent` 判断：拍照意图改为由 `photoMode` 决定，不再靠关键词猜测

### 无需改动的文件

| 文件 | 原因 |
|------|------|
| `useChat.js` | 路由逻辑已在 ChatView 层处理 |
| `DiagnosisCard.vue` | 组件已完整 |
| `PlantSidebar.vue` | 侧边栏 🏥 入口已实现 |
| `backend/routers/diagnose.py` | 接口已完整 |
| `backend/models/schemas.py` | DiagnoseRequest 已定义 |

---

## 边界情况

| 场景 | 处理 |
|------|------|
| 诊断模式下未拍照仅输入文字症状 | 保留现有 `sendMessage` 中的 `detectDiseaseIntent` → `triggerDiagnosis` |
| 诊断模式下拍照 + 文字 | 一起发送到 `/api/diagnose` |
| 识别模式下输入症状文字 | 走正常聊天流程（非诊断），LLM 自行处理 |
| PlantNet 识别失败 | `needConfirm=true`，展示植物选择器 |
| 植物库为空 | 诊断结果中 `plant` 为 null，不归档 |
| 快速连续切换模式 | 无影响，仅改变 ref 值 |

---

## 自审清单

- [x] 无 TBD / TODO 占位符
- [x] 内部一致：UI 描述与数据流匹配
- [x] 范围聚焦：仅涉及 ChatView 输入栏重构，不涉及其他模块
- [x] 无歧义：模式切换行为、植物关联策略均已明确
