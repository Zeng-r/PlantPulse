# 病情诊断 (Plant Diagnosis) — 设计文档

> 日期: 2026-06-06 | 状态: 已确认

## 概述

完善 PlantPulse 的病情询问功能，支持拍照+文字双模态诊断，结构化输出（病因/严重度/方案），诊断结果自动归档到植物健康档案。

## 核心流程

```
触发（聊天 / 植物详情按钮）
  → 确定目标植物（5级策略）
  → AI 诊断（VL视觉 + LLM文字）
  → 前端卡片展示 + 写入 healthSnapshots
  → 严重时自动创建养护提醒
```

## 植物归属策略

| 优先级 | 策略 | 场景 |
|--------|------|------|
| 1 | 植物详情按钮传入 plantId | 从详情页发起 |
| 2 | 文字提到植物名 → 匹配植物库 | 聊天中说"绿萝叶子黄了" |
| 3 | 照片 → PlantNet 识别 → 匹配同名植物 | 拍病叶照无文字 |
| 4 | 用户仅有一株植物 → 默认 | 单植物用户 |
| 5 | 全部失败 → 前端弹选择器 | 多植物且无法匹配 |

## API 设计

### POST /api/diagnose/{device_id}

```
Body: { image?: "base64", symptoms: "叶子发黄", plantId?: "plant_xxx" }
Response: {
  plant: { id, name },
  diagnosis: { severity, causes[], solutions[], prevention },
  snapshot: { id, healthScore, healthStatus, ... },
  needConfirm: bool
}
```

## 后端变更

| 文件 | 动作 |
|------|------|
| `routers/diagnose.py` | 新建 — 诊断端点 |
| `app_services/llm_service.py` | 增强 diagnose_symptom 支持 VL |
| `app_services/memory_service.py` | 新增 match_plant_by_name |
| `models/schemas.py` | 新增 DiagnoseRequest/Response |
| `main.py` | 注册 diagnose router |

## 前端变更

| 文件 | 动作 |
|------|------|
| `components/DiagnosisCard.vue` | 新建 — 诊断结果卡片 |
| `views/ChatView.vue` | 修改 — 渲染诊断卡片 + 植物选择器 |
| `components/PlantDetail.vue` | 修改 — 新增「🩺 诊断」按钮 |

## 与现有功能联通

- PlantNet: 照片识别植物品种辅助匹配
- healthSnapshots: 诊断结果存入
- 智能相册: 诊断照片可选存入 albumEntry
- 养护提醒: severe/urgent 自动生成提醒
