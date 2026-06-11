# 智能相册 (Smart Album) — 设计文档

> 日期: 2026-06-06 | 状态: 已确认

## 概述

为 PlantPulse 添加智能相册功能，替代现有分散的照片管理和生长记录系统。核心能力：AI 健康检测自动分析、时间线成长追踪、照片对比、养护事件自动分类。

---

## 数据模型

### 新增: `albumEntries[]` (挂载在 plant 对象下)

```json
{
  "id": "alb_xxx",
  "photo": "base64...",
  "timestamp": "2026-06-06T10:00:00",

  "healthScore": 92,
  "healthStatus": "healthy",
  "healthIssues": ["叶片轻微发黄"],
  "healthSuggestions": ["减少浇水频率"],

  "heightCm": 32.5,
  "leafCount": 8,

  "autoTags": ["浇水后"],

  "notes": ""
}
```

### 迁移策略

| 旧字段 | 处理方式 |
|--------|----------|
| `images[]` | 转为基本 albumEntry（photo + timestamp，无健康/生长数据） |
| `growthRecords[]` | 合并到 albumEntry，保留 heightCm/leafCount/notes/photo |
| `healthSnapshots` | 保留不动（聊天页健康检测继续用）；albumEntry.healthScore 同步写入 |
| `image` | 保留，取最新 albumEntry 的 photo |
| `images` + `growthRecords` | 迁移后删除 |

迁移函数在 `memory_service.py` 中实现，首次读取 plant 时自动执行。

---

## API 设计

### 新增端点 (router: `album.py`)

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/album/{device_id}/{plant_id}/upload` | 上传照片，自动触发 AI 健康检测 |
| GET | `/api/album/{device_id}/{plant_id}/entries` | 获取相册条目列表 (?tag=&sort=) |
| POST | `/api/album/{device_id}/{plant_id}/compare` | 对比两张照片 |
| PUT | `/api/album/{device_id}/{plant_id}/entries/{entry_id}` | 更新生长数据/备注 |
| DELETE | `/api/album/{device_id}/{plant_id}/entries/{entry_id}` | 删除条目 |

### 上传端点详细行为

1. 接收 image + 可选 heightCm/leafCount/notes
2. 创建 albumEntry（health 字段暂时为空）
3. 调用 `HealthCheckService.analyze_health()` 获取健康评分
4. 回填 healthScore/healthStatus/healthIssues/healthSuggestions
5. 根据 24h 内养护记录自动打标签（浇水后/施肥后）
6. 返回完整的 albumEntry

### 对比端点详细行为

1. 取两条 entry，计算数值 Diff（healthDelta, heightDelta）
2. 如参数 `?useAI=true`，额外调用 LLM 生成文字分析
3. 返回 { entry1, entry2, diff }

### 复用现有端点

- `GET/POST /health/{device_id}/{plant_id}/check` — 不变，聊天页继续用
- `GET /health/{device_id}/{plant_id}/history|trend` — 不变

---

## 前端设计

### 文件变更

| 文件 | 动作 | 说明 |
|------|------|------|
| `src/components/SmartAlbum.vue` | **新建** | 智能相册主组件 |
| `src/components/PhotoCompare.vue` | **新建** | 照片对比弹窗 |
| `src/composables/useAlbum.js` | **新建** | 相册逻辑 (upload/delete/update/compare) |
| `src/components/PlantDetail.vue` | **修改** | 合并 Tab 2+3，引入 SmartAlbum |
| `src/views/PlantLibraryView.vue` | **小改** | 健康评分读取来源切换 |

### 组件树

```
PlantDetail.vue (弹窗)
├── Tab 1: 基本信息 (不变)
└── Tab 2: 📸 智能相册 → SmartAlbum.vue
    ├── 操作栏: 上传按钮 + 视图切换(时间线/网格/对比) + 标签筛选
    ├── 时间线视图: 条目卡片列表
    ├── 网格视图: 缩略图网格
    └── PhotoCompare.vue: 左右双栏对比 + 差异面板
```

### SmartAlbum.vue 视图状态

- **时间线**: 默认视图，按时间倒序排列条目卡片
- **网格**: 照片缩略图网格，hover 显示健康徽标
- **对比**: 勾选 2 张后点击对比按钮，打开 PhotoCompare

### useAlbum composable

```javascript
useAlbum(deviceId, plantId)
  → entries[], loading, viewMode, filterTag
  → uploadPhoto(image, opts)
  → deleteEntry(entryId)
  → updateEntry(entryId, data)
  → compareEntries(id1, id2)
  → refreshEntries()
```

---

## 整合点

### 与现有功能的联动

| 现有功能 | 联动方式 |
|---------|---------|
| 聊天图片识别 | 识别后写入 albumEntry + 触发健康检测 |
| 养护记录 | 浇水/施肥/换盆后自动给24h内最新 entry 打标签 |
| 日历任务完成 | 可选「拍照记录」→ 打开相册上传 |
| 植物库卡片 | 健康评分 + 最新缩略图从 albumEntries 读取 |

### 不修改的部分

- `chat.py` — 图片识别逻辑不变
- `health_check_service.py` — 只新增调用入口，内部不变
- 天气/日历/控制台模块

---

## 实施顺序

1. **后端**: `memory_service.py` 新增 album CRUD + 数据迁移函数
2. **后端**: 新建 `routers/album.py`，5 个端点
3. **后端**: `service_container.py` 注册 album 相关实例（如需要）
4. **前端**: `useAlbum.js` composable
5. **前端**: `SmartAlbum.vue` + `PhotoCompare.vue`
6. **前端**: 重构 `PlantDetail.vue`（合并 Tab，引入 SmartAlbum）
7. **测试**: 上传 → AI 分析 → 时间线展示 → 对比
