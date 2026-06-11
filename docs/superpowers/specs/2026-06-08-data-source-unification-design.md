# PlantPulse 数据源统一方案

**日期**: 2026-06-08  
**状态**: P0–P2 已实施（2026-06-08）｜P3–P10 待实施  
**范围**: 后端服务层 + 前端数据消费层  
**接续指南（实施进度摘要）**: [data-unification-handoff.md](./2026-06-08-data-unification-handoff.md)  
**前置文档**: [JSON → SQLite 迁移](./2026-06-08-json-to-db-migration-design.md)

---

## 一、背景与目标

### 1.1 现状问题

项目处于 **SQLite 迁移中途**。核心实体（植物、养护记录、日历、相册）已入库，但：

- 同一概念有多个读取路径（`/api/memory` vs `/api/plants-library` vs 各服务直读 DB）
- 同一指标有多套算法（健康分 3 套、待浇水 4 套、日历展开 4 份拷贝）
- 部分字段「写了读不到」（`activePushes`、`indoorEnvironment`、`healthSnapshots`）
- 默认值与命名不统一（健康分 80 vs 100、camelCase vs snake_case）

导致用户在不同页面看到不同的健康分、待办数、浇水状态。

### 1.2 统一目标

| 原则 | 说明 |
|------|------|
| **单一事实来源（SSOT）** | 每种实体只有一个规范存储 + 一个规范读取服务 |
| **派生逻辑集中** | 健康分、待办状态、日历展开只在后端一处实现 |
| **API 语义清晰（展示层）** | 前端页面只消费聚合 API 的**派生结果**，不再本地重算健康分、待办数、日历展开等**展示指标** |
| **写入路径集中（执行层）** | 聊天、按钮、后处理等**写操作**统一走后端领域服务，能力不缩减，只收口入口 |
| **合理保留差异** | 实际记录 vs 计划日程、LTM vs 结构化数据——含义不同，但需标注清楚 |

### 1.3 写入路径 vs 展示路径（重要澄清）

本方案区分两条正交的数据流，**「前端不重算」仅约束展示路径，不限制聊天改后端**。

```
┌──────────────────────────────────────────────────────────────────┐
│  展示路径（Read）— 本方案要求前端「只读聚合、不重算」                  │
│                                                                  │
│  植物库 / 侧边栏 / 控制台 / 日历视图 / 天气影响条                    │
│       ↓ GET 聚合 API                                             │
│  MemoryFacade / DashboardFacade / CareTaskService（派生指标）     │
│       ↓                                                          │
│  SQLite 单一事实来源                                              │
└──────────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────────┐
│  写入路径（Write）— 本方案要求「收口到统一服务」，不禁用、不缩减       │
│                                                                  │
│  助手对话 / 植物库浇水按钮 / 智能预警确认 / 相册分析 / 病害诊断        │
│       ↓ POST chat / care-record / calendar / health / diagnose   │
│  chat_post_processor + intent_service（理解意图）                 │
│       ↓                                                          │
│  CareRecordService / calendar_event_service / PlantHealthService  │
│  CareTaskService（完成 occurrence）/ LTM / active_push_service    │
│       ↓                                                          │
│  SQLite 写入 → 触发缓存失效 → 展示路径自动读到最新状态               │
└──────────────────────────────────────────────────────────────────┘
```

#### 助手对话已具备的写入能力（现状）

| 用户说法（示例） | 后端动作 | 涉及模块 |
|-----------------|---------|---------|
| 「我给绿萝浇了水」 | `add_care_record` + 自动 `complete_occurrence` | `chat.py` L573-630 |
| 「帮我设个浇水提醒」 | `calendar_event_service.create_event` | `chat.py` L632-663 |
| 「推迟浇水 / 跳过这次」 | `execute_schedule_adjustment` / dismiss occurrence | `chat.py` L705+ |
| 「我住在杭州」 | LTM 用户档案更新 | `ltm_service` |
| 上传图片识别 / 病害咨询 | 诊断、养护方案、批量建日程 | `intent_service` + `diagnose` |

统一后这些能力**保留并增强**：写入改走 P1/P2/P3 的统一服务，各页面展示更快一致。

#### 当前缺口（与「前端不重算」无关，需单独增强）

| 缺口 | 现状 | 计划（见 P5.4） |
|------|------|----------------|
| 「5 分钟后提醒我给月季浇水」 | 提醒时间写死 `now + 1小时`，不解析相对时间 | 新增 `extract_reminder_schedule()` |
| 提醒仅匹配 LLM 回复关键词 | 用户消息里的「5 分钟」「明天早上」未参与解析 | 用户消息 + LLM 结构化输出双通道 |
| 短于 1 小时的提醒 | 只写日历 event，无即时推送 | 可选联动 `active_push_service` 或前端轮询 pending-tasks |

### 1.4 不在本次统一范围

| 项 | 原因 |
|----|------|
| LTM 文件记忆（MEMORY.md、daily/） | 非结构化长期记忆，与 SQLite 职责不同 |
| 天气影响 `weather_impact_cache.json` | 缓存层，保留；但需规范失效策略 |
| 病害诊断一次性结果 | 会话级分析，可引用 SSOT 但不强制合并存储 |
| 月视图「实际记录点」vs「计划日程点」 | 业务含义本就不同，统一的是**计算规则**，不是合并成一种点 |

---

## 二、目标架构（统一后）

```
┌─────────────────────────────────────────────────────────────┐
│  前端展示层（只读聚合 API，不重算派生指标）                      │
│  plantStore / useDashboard / useCalendar / usePlantLibrary   │
└──────────────────────────┬──────────────────────────────────┘
                           │ GET
┌──────────────────────────▼──────────────────────────────────┐
│  前端交互写入（用户操作 → POST，不在本地改业务状态）              │
│  ChatView 发消息 / 植物库浇水按钮 / 日历 CRUD / 相册上传        │
└──────────────────────────┬──────────────────────────────────┘
                           │ POST
┌──────────────────────────▼──────────────────────────────────┐
│                    聚合 API 层（薄路由）                       │
│  GET  /api/memory、/api/dashboard、/api/plants-library、...   │
│  POST /api/chat、/api/memory/.../care-record、/api/calendar   │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│  意图与后处理（写入路径入口）                                  │
│  intent_service + chat_post_processor + ReminderScheduleParser │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                    领域服务层（读写逻辑唯一实现）                 │
│  PlantHealthService      有效健康分 + 状态 + 快照               │
│  CareTaskService         待办展开 + 浇水抵扣 + 完成 occurrence   │
│  CalendarOccurrenceService  重复日程展开（唯一）               │
│  CareRecordService       养护记录读写 + lastWatered 派生       │
│  AlertPolicyService      智能预警 + 主动推送 统一阈值           │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│                    SQLite（db_service）                        │
│  plants (+ health_status 列)                                  │
│  care_records                                                 │
│  calendar_events                                              │
│  album_entries                                                │
│  health_snapshots（新表）                                      │
│  device_preferences（扩展 JSON：activePushes, indoorEnv）      │
│  reminders（废弃或接入 Calendar）                               │
└─────────────────────────────────────────────────────────────┘
```

---

## 三、统一顺序总览

> **排序依据**：先地基（存储能读写）→ 再派生服务（被多处依赖）→ 再聚合 API → 最后前端收口与清理。  
> 后阶段依赖前阶段，不建议跳步。

| 阶段 | 名称 | 依赖 | 预估工作量 |
|------|------|------|-----------|
| **P0** | 存储层补全 | 无 | 中 |
| **P1** | 养护记录单一读写 | P0 | 小 |
| **P2** | 日历展开单一实现 | P0 | 中 |
| **P3** | 待办/浇水状态统一 | P1 + P2 | 中 |
| **P4** | 健康分统一 | P0 | 中 |
| **P5** | 告警推送 + **聊天写入收口** | P1 + P2 + P3 | 中 |
| **P6** | Memory 聚合边界修复 | P0 + P4 + P5 | 中 |
| **P7** | 聚合 API 与前端收口 | P3 + P4 + P6 | 中 |
| **P8** | 日历/报告语义澄清 | P2 + P3 | 小 |
| **P9** | 缓存失效与默认值规范 | P4 + P3 | 小 |
| **P10** | 技术债清理 | 全部 | 小 |

---

## 四、分阶段详细方案

---

### P0：存储层补全（地基，最先做）

**目的**：消除「写了读不到」和 schema 缺口，后续所有统一都建立在可靠存储上。

#### P0.1 `plants` 表补列

当前 `plants` 仅有 `health_score`，缺少 `health_status`、`health_issues`、`health_suggestions`（相册表有，主表无）。

```sql
ALTER TABLE plants ADD COLUMN health_status TEXT DEFAULT 'healthy';
ALTER TABLE plants ADD COLUMN health_issues TEXT DEFAULT '[]';
ALTER TABLE plants ADD COLUMN health_suggestions TEXT DEFAULT '[]';
ALTER TABLE plants ADD COLUMN health_updated_at TEXT;
```

- `sync_plant_health_score()` 同时写 `health_score` + `health_status` + `health_updated_at`
- `get_plants()` / `_normalize_plant()` 不再 setdefault 100，统一默认 **80**（与 DB DEFAULT 一致）

#### P0.2 新增 `health_snapshots` 表

替代 memory 幽灵字段 `healthSnapshots`：

| 列 | 类型 | 说明 |
|----|------|------|
| id | TEXT PK | |
| device_id | TEXT | |
| plant_id | TEXT | |
| health_score | INTEGER | |
| health_status | TEXT | |
| source | TEXT | `album` / `health_check` / `diagnosis` |
| issues | TEXT JSON | |
| suggestions | TEXT JSON | |
| created_at | TEXT | |

写入方：`health_check_service`、`album` 分析、`diagnose`（可选）

#### P0.3 `device_preferences` 扩展

将幽灵字段迁入 preferences JSON 或独立列：

```json
{
  "preferences": { ... },
  "currentSessionId": "...",
  "activePushes": [ { "type", "message", "timestamp", "read" } ],
  "indoorEnvironment": { "temperature", "humidity", "lightLevel", ... }
}
```

- 改造 `memory_service.update_memory()`：SQLite 模式下持久化 `activePushes`、`indoorEnvironment`
- 改造 `get_memory()` / `_get_memory_unlocked()`：组装并返回上述字段
- `active_push_service`、`environment_adjustment_service` 改为显式调 `db.update_preferences()`

#### P0.4 完成 calendar / monthly_storage 纯 DB 化

按 [JSON → SQLite 迁移设计](./2026-06-08-json-to-db-migration-design.md) 收尾：

- `calendar_event_service` 全部走 `db_service`（确认无 JSON 旁路）
- `monthly_storage_service` 读写统一到 `care_records`，删除双写

#### P0.5 `reminders` 表决策

**推荐**：废弃独立 `reminders` 表，统一用 `calendar_events` + `CareTaskService`。  
健康检测「创建提醒」改为 `calendar_event_service.create_event()`。

**验收标准**：
- [x] 重启后端后 `activePushes`、`indoorEnvironment` 仍可读取
- [x] `/api/health/.../history` 能返回 `health_snapshots` 数据
- [x] 植物主表有 `health_status`，侧边栏徽章可显示
- [x] 全项目默认健康分统一为 80

---

### P1：养护记录单一读写

**目的**：`lastWatered`、本月养护次数、浇水抵扣等全部基于同一套 care_records 查询。

#### P1.1 新建 `CareRecordService`（或扩展现有 db 方法）

集中提供：

```python
get_care_records(device_id, *, plant_id=None, action=None, since=None, until=None)
get_last_action(device_id, plant_id, action) -> Optional[datetime]
add_care_record(device_id, record)  # 唯一写入入口
```

#### P1.2 废除旁路写入

统一写入路径为：

- `POST /api/memory/{id}/care-record`
- 智能预警 resolve
- 植物库浇水按钮
- 聊天后处理管线
- 病害诊断 `add_care_record`

全部经 `CareRecordService.add_care_record()`，内部：
1. 写 SQLite
2. 触发后续钩子（P3：自动完成日历 occurrence；P9：失效天气缓存）

#### P1.3 字段命名规范

- API 对外：**camelCase**（`plantId`、`careRecords`、`lastWatered`）
- DB 内部：snake_case，仅在 `db_service` 边界转换
- 删除前端 `care_records` snake_case 兜底（`ChatView.vue`）

**验收标准**：
- [x] 任意模块调用 `get_last_action(plant, "water")` 结果一致
- [x] 无 `monthly_storage` 独立写入（仅 `add_care_record_legacy` 兼容 JSON 路径）

---

### P2：日历展开单一实现

**目的**：消除 4 份重复的 `expandRecurringEvents` 逻辑，避免月重复步进差异。

#### P2.1 新建 `CalendarOccurrenceService`

从 `calendar_event_service` 抽离，作为**唯一**展开实现：

```python
expand_occurrences(
    event: dict,
    range_start: datetime,
    range_end: datetime,
) -> List[datetime]

expand_all_events(
    device_id: str,
    range_start: datetime,
    range_end: datetime,
    *,
    exclude_completed: bool = True,
    exclude_dismissed: bool = True,
) -> List[OccurrenceTask]
```

**OccurrenceTask** 结构（统一输出）：

```python
{
  "eventId": str,
  "plantId": str,
  "plantName": str,
  "action": str,          # water | fertilize | repot | ...
  "scheduledAt": str,     # ISO
  "occurrenceKey": str,   # isoformat[:16]，用于 completedOccurrences 匹配
  "priority": str,
  "status": str,          # pending | completed | dismissed | watered_via_record
}
```

重复规则：
- `daily/weekly/monthly/yearly` 步进统一在后端
- `monthly` 使用 `dateutil.relativedelta` 或固定 30 天——**选定一种并文档化**（推荐 `relativedelta(months=interval)`）

#### P2.2 删除重复实现

| 删除/改为调用 | 文件 |
|--------------|------|
| 内联展开循环 | `dashboard.py` L84-98 |
| 内联展开循环 | `dashboard.py` plants-library 段 |
| `get_pending_tasks` 内联展开 | `calendar_event_service.py` L600-614 |
| 前端 `expandRecurringEvents` | `useCalendar.js` — 改为消费后端已展开数据 |

#### P2.3 新增 API（可选）

```
GET /api/calendar/{device_id}/occurrences?from=...&to=...
```

月/周/日视图、控制台、侧边栏全部调此接口或经 Facade 间接调用。

**验收标准**：
- [x] 同一设备、同一日期范围，dashboard / pending-tasks / 日历 API 展开条数一致（未抵扣前）
- [x] 前端无重复展开算法

---

### P3：待办 / 浇水状态统一

**目的**：侧边栏、控制台、植物库、天气影响、聊天上下文里的「待浇水」含义一致。

#### P3.1 新建 `CareTaskService`

在 P2 展开结果之上，叠加业务规则：

```python
class CareTaskPolicy:
    """全站统一的待办策略配置"""
    WATER_DEDUCT_VIA_RECORD: bool = True      # 浇水记录抵扣到期任务
    PENDING_WINDOW: str = "due_today"         # 侧边栏：仅逾期+今日
    UPCOMING_WINDOW: str = "next_7_days"      # 控制台本周预期
    LIBRARY_NEEDS_WATER: str = "due_only"     # 植物库：仅已到期

resolve_tasks(
    device_id: str,
    range_start: datetime,
    range_end: datetime,
    *,
    apply_water_deduction: bool = True,
) -> List[OccurrenceTask]
```

**统一规则（推荐默认值）**：

| 场景 | 时间窗口 | 浇水抵扣 | 说明 |
|------|---------|---------|------|
| 侧边栏待办 | 逾期 + 今日 23:59 | ✅ | 与植物库「待浇水」对齐 |
| 植物库 `needsWater` | `occ.date() <= today` | ✅ | 已到期且未浇 |
| 植物库 `pendingTaskCount` | 同上，含施肥/换盆 | ✅ | 不特指浇水 |
| 控制台 `upcomingTasks` | `now <= occ < now+7d` | ✅ | 未来 7 天计划 |
| 控制台 `overdueTasks` | `occ < now` | ✅ | 逾期未完成 |
| 天气影响待办摘要 | 同侧边栏 | ✅ | 调 `CareTaskService` |

**`lastWatered` 派生**（单一实现）：

```python
CareRecordService.get_last_action(device_id, plant_id, "water")
```

植物库、天气影响、控制台不再各自扫描 `careRecords`。

#### P3.2 改造消费方

| 模块 | 改造 |
|------|------|
| `get_pending_tasks` | 调 `CareTaskService.resolve_tasks(PENDING_WINDOW)` |
| `get_dashboard` | 调 `CareTaskService` 分别取 overdue + upcoming |
| `get_plants_library` | 调 `CareTaskService` + `CareRecordService.get_last_action` |
| `weather_care_impact_service` | 待办摘要改调 `CareTaskService` |
| `chat.py` 今日任务上下文 | 改调 `CareTaskService` |
| 浇水按钮 `POST care-record` 后 | 调 `auto_complete_due_occurrences`（已有，保留为 P3 钩子） |

#### P3.3 状态标签语义（前端）

| 标签 | 条件 | 展示位置 |
|------|------|---------|
| 待浇水 | `needsWater === true` | 植物库卡片 |
| 待办 | `pendingTaskCount > 0 && !needsWater` | 植物库卡片 |
| 健康预警 | `healthScore < 60` 或 `healthStatus !== healthy` | 植物库卡片 |

**验收标准**：
- [ ] 今天浇过水 → 侧边栏、植物库、控制台不再显示该浇水待办
- [ ] 三处待办计数在相同策略下一致（允许控制台多显示「未来未到期」条目）

---

### P4：健康分统一

**目的**：全站展示同一套健康分与状态，消除 AI 分 / 主表分 / 养护频率分 混用。

#### P4.1 规范「有效健康分」为唯一展示分

已有 `get_plant_effective_health()` 升格为 `PlantHealthService`：

```python
get_effective_health(device_id, plant_id) -> {
  healthScore: int,        # 0-100
  healthStatus: str,       # healthy | warning | critical
  healthSource: str,       # album | plant | default
  analyzedAt: str | null,
  issues: list,
  suggestions: list,
}
```

**优先级**（保持不变）：
1. 相册最新有 `healthScore` 的条目
2. `plants.health_score` + `plants.health_status`（由 sync 回写）
3. 默认 80 / healthy

#### P4.2 写入时同步链路

```
相册 AI 分析 ──→ album_entries
              ──→ sync_plant_health_score() ──→ plants 主表
              ──→ insert health_snapshots
              ──→ invalidate weather cache

健康检测 POST ──→ 同上（source=health_check）

病害诊断 ──→ 可选写 snapshot，不强制覆盖相册分（诊断是临时会话结论）
```

#### P4.3 周报/月报分数改名

`care_calendar_service._compute_plant_health_score` 输出改名：

```json
{
  "careComplianceScores": {
    "绿萝": { "score": 75, "water_frequency": "良好", "balance": "均衡" }
  }
}
```

保留原算法（反映养护习惯），但与 AI 健康分彻底脱钩。前端月报/周报 UI 改标签为「养护习惯分」。

#### P4.4 修复 `health_check_service`

- 删除对不存在的 `add_reminder` 的调用
- 改为 `calendar_event_service.create_event()` 或 `CareTaskService` 接口
- 历史查询改读 `health_snapshots` 表

#### P4.5 消费方改造

| 模块 | 改造 |
|------|------|
| `get_memory()` 中 plants | 每株植物附加 `effectiveHealth`（或就地覆盖 `healthScore`/`healthStatus`） |
| `get_plants_library` | 已用 effective health，改为调 `PlantHealthService` |
| `PlantSidebar.vue` | 读 memory 中增强后的 health 字段 |
| `weather_care_impact_service` | 已用 effective health，统一到 Service |
| `SmartAlbum.vue` | 单条仍显示条目自身分；植物卡片走 effective |

**验收标准**：
- [ ] 相册分析后，侧边栏 / 植物库 / 天气影响三处健康分一致
- [ ] 周报不再出现与 UI 健康分同名但含义不同的字段

---

### P5：告警与推送策略统一

**目的**：智能预警、主动推送、待浇水判断使用一致阈值，避免 12h / 24h / 168h 各说各话。

#### P5.1 新建 `AlertPolicyService`

集中配置：

```python
ALERT_POLICY = {
  "water_double_interval_hours": 12,    # 浇水过频
  "water_overdue_hours": 168,           # 7 天未浇（与日历待办互补）
  "water_critical_overdue_hours": 336,  # 14 天严重
  "fertilize_double_interval_days": 7,
  "fertilize_overdue_days": 90,
  "push_no_care_hours": 24,             # 主动推送：24h 无养护
  "push_rapid_water_count": 3,          # 6h 内浇 3 次
  "push_rapid_water_window_hours": 6,
}
```

#### P5.2 职责划分

| 机制 | 检测位置 | 数据来源 | 说明 |
|------|---------|---------|------|
| **日历待办** | 后端 `CareTaskService` | 日历 + care_records | 「今天该浇了」 |
| **智能预警** | 后端 `AlertPolicyService` | care_records 历史 | 「浇太勤 / 太久没浇」 |
| **主动推送** | 后端定时任务 | care_records + 日历 | 推送文案，阈值来自 Policy |

**关键决策**：智能预警从前端 `useSmartAlert.js` **迁到后端** `GET /api/alerts/{device_id}`，前端只展示。  
理由：规则与数据同源，避免前端拿旧 memory 做判断。

#### P5.3 与 P3 的协作

- 「7 天未浇」告警 vs 日历「待浇水」：  
  - 日历待办 = 用户设定的计划到期  
  - 168h 告警 = 历史记录兜底（无日历也告警）  
  - 两者可并存，但 UI 需区分文案（「今日待浇」vs「已 N 天未浇」）

**验收标准**：
- [ ] 阈值只在一处配置
- [ ] 前端 `useSmartAlert` 不再本地扫描 careRecords

#### P5.4 聊天写入路径收口（含相对时间提醒）

**目的**：明确助手对话属于**写入路径**，统一走领域服务；补齐「N 分钟后 / 明天 / 每周一」等提醒时间解析。

**原则**：聊天能力**不缩减**——用户说浇水、施肥、建提醒、改日程，仍由后端执行；变化的是调用链更规范，写入后各展示页面自动一致。

##### 现状问题

`chat.py` 创建提醒时写死 1 小时后，未读用户消息中的相对时间：

```python
# backend/routers/chat.py（现状）
"eventTime": (datetime.now() + timedelta(hours=1)).isoformat()
```

`chat_post_processor.extract_reminder_details()` 仅匹配 LLM 回复里的「浇水提醒」等关键词，不解析「5 分钟」「明天早上」。

##### 改造方案

**1. 新增 `ReminderScheduleParser`**（可放在 `chat_post_processor.py` 或独立模块）

从**用户消息**优先、**LLM 结构化字段**兜底，解析：

| 用户表达 | 解析结果 |
|---------|---------|
| 「5 分钟后」 | `now + 5min` |
| 「半小时后」 | `now + 30min` |
| 「明天早上 8 点」 | 次日 08:00 |
| 「每周一浇水」 | `repeatType: weekly`, `eventTime: 下周一` |
| 无时间词 | 保持现有默认策略（可配置为 1h 或「下次到期日」） |

推荐让 LLM 在提醒意图下额外输出 JSON（Layer 3 意图或 function call）：

```json
{
  "reminders": [
    {
      "plantName": "月季",
      "action": "water",
      "scheduledAt": "2026-06-08T10:05:00",
      "repeatType": "none"
    }
  ]
}
```

解析器：用户消息正则/关键词 → LLM JSON → 合并取更精确的时间。

**2. 写入统一走领域服务**

| 聊天动作 | 统一入口（替代 chat.py 内联逻辑） |
|---------|----------------------------------|
| 记录浇水/施肥 | `CareRecordService.add_care_record()` |
| 完成今日待办 | `CareTaskService.complete_matching_occurrences()` |
| 创建/推迟提醒 | `calendar_event_service.create_event()` / `update_event()` |
| 日程调整确认 | `weather_care_impact_service.execute_schedule_adjustment()` |

**3. 短周期提醒（< 1 小时）的推送策略**

| 方案 | 说明 | 推荐 |
|------|------|------|
| A. 仅写日历 event | 到点后在侧边栏 pending-tasks 出现 | 实现最简单 |
| B. 日历 + active_push | 同时写入 `activePushes`，助手会话内可见 | **推荐**（P0.3 持久化后可用） |
| C. 真·系统通知 | 需 Web Push / 本地通知权限 | 远期 |

P5 阶段实现 **A + B**：`scheduledAt - now < 1h` 时额外写一条 `active_push`，消息如「5 分钟后记得给月季浇水」。

**4. `chat.py` 后处理顺序（保持不变，只换调用方）**

```
1. 提取养护操作 → CareRecordService → CareTaskService 完成 occurrence
2. 解析提醒（含时间）→ create_event（+ 可选 active_push）
3. 日程调整意图 → execute_schedule_adjustment / dismiss
4. LTM / 偏好 / 环境（不变）
```

##### 验收标准

- [ ] 「我给绿萝浇了水」→ care_records 有记录，今日浇水待办消失（与植物库一致）
- [ ] 「5 分钟后提醒我给月季浇水」→ 日历 event 的 `eventTime` ≈ now+5min（误差 < 1min）
- [ ] 「明天早上 8 点提醒施肥」→ eventTime 为次日 08:00
- [ ] 短周期提醒在助手会话或 activePushes 中可见（若采用方案 B）
- [ ] chat.py 不再内联 `_is_watered_on_or_after` 等逻辑，改调 CareTaskService

---

### P6：Memory 聚合边界修复

**目的**：`/api/memory` 成为可靠的设备快照入口，消除「半聚合」状态。

#### P6.1 增强 `get_memory()` 返回结构

```json
{
  "schemaVersion": 3,
  "plants": [
    {
      "id": "...",
      "name": "...",
      "healthScore": 65,
      "healthStatus": "warning",
      "healthSource": "album",
      "lastWatered": "2026-06-08T10:00:00",
      "needsWater": false,
      "pendingTaskCount": 1
    }
  ],
  "careRecords": [...],
  "activePushes": [...],
  "indoorEnvironment": {...},
  "preferences": {...},
  "sessions": [...]
}
```

派生字段在 `MemoryFacade` 组装：
- `healthScore/Status` ← `PlantHealthService`
- `lastWatered/needsWater/pendingTaskCount` ← `CareTaskService` + `CareRecordService`

#### P6.2 修复 `update_memory()`

SQLite 模式下按字段分流：
- `plants` → `db.add_plant` / `update_plant`
- `preferences` + `currentSessionId` + `activePushes` + `indoorEnvironment` → `db.update_preferences`
- 拒绝静默丢弃未知顶层字段（开发环境打 warning）

#### P6.3 schemaVersion 升级

`schemaVersion: 2 → 3`，变更说明写入 API 文档。前端逐步适配。

**验收标准**：
- [ ] 侧边栏只调 `/api/memory` 即可获得与植物库一致的核心指标
- [ ] `update_memory` 不再丢 activePushes

---

### P7：聚合 API 与前端收口

**目的**：减少前端数据源分裂，降低重复请求。

#### P7.1 API 策略（二选一，推荐 A）

**方案 A（推荐）：增强 memory，plants-library 变别名**

- `GET /api/memory/{id}` — 全量设备快照（聊天、侧边栏）
- `GET /api/plants-library/{id}` — 保留，内部调同一 Facade，附加排序/筛选/分页
- `GET /api/dashboard/{id}` — 控制台专用聚合（天气、LTM、streak 等）

**方案 B：拆分 REST 资源**

- `/api/plants/{id}` — 植物列表 + 派生字段
- `/api/care-tasks/{id}` — 待办
- memory 只保留 sessions/messages/preferences

推荐 A，改动量小，符合现有前端结构。

#### P7.2 前端改造清单

| 文件 | 改造 |
|------|------|
| `stores/plants.js` | 使用 memory 中增强 plants，删除本地假设 |
| `composables/usePlantLibrary.js` | 继续调 plants-library（后端已统一逻辑） |
| `composables/useDashboard.js` | 删除本地 `streakDays`、本月次数重算，直接用 API |
| `composables/useCalendar.js` | 删除 `expandRecurringEvents`，调 occurrences API |
| `composables/useSmartAlert.js` | 改为 `GET /api/alerts/{id}` |
| `composables/useWeather.js` | 删除，统一用 `stores/weather.js` |
| `PlantSidebar.vue` | 读增强 health + 统一 pending-tasks |
| `ChatView.vue` | 删除 `care_records` 兜底 |

#### P7.3 植物分类 `_guess_category`

保留后端一份（`dashboard.py` 或抽到 `plant_utils.py`），前端删除 `useDashboard.guessCategory`，由 API 返回 `category`。

**验收标准**：
- [ ] 前端无核心业务派生算法（展开、健康分、lastWatered、streak）
- [ ] 植物库与侧边栏不再因不同 API 产生数据差

---

### P8：日历 / 报告语义澄清

**目的**：用户看到的「数字」含义清晰，不要求合并不同业务概念。

#### P8.1 月视图数据分层标注

`/api/enhanced/calendar` 响应改名：

```json
{
  "days": {
    "2026-06-08": {
      "actualCare": [ ... ],      // 原 care records，实际做过
      "scheduledCare": [ ... ],   // 原 reminders，改调 P2 展开
      "careCount": 2,
      "scheduledCount": 1
    }
  }
}
```

`generate_monthly_calendar` 注入 `CareTaskService` 展开结果，删除 `reminders=[]` 硬编码。

#### P8.2 控制台「本月养护次数」

明确统计 **actualCare**（care_records），与「本周预期 N 条」= **scheduledCare** 区分。  
Dashboard UI 文案：
- 「本月已养护 X 次」
- 「本周计划 Y 项」

#### P8.3 月视图格子展示

- 实心点 = 实际记录
- 空心点 = 计划日程
- 图例说明写入 UI

**验收标准**：
- [ ] 月历格内可同时显示实际 + 计划，含义有图例
- [ ] 控制台数字与月历可对上号

---

### P9：缓存失效与默认值规范

#### P9.1 天气影响缓存失效触发点

| 事件 | 是否失效 `weather_impact_cache` |
|------|-------------------------------|
| 相册 AI 分析 | ✅（已有） |
| 新增 care_record | ✅ 新增 |
| 日历 event 变更 | ✅ 新增 |
| 植物 health 更新 | ✅ 新增 |
| 仅天气变化 | 按 TTL 自然过期 |

实现：`WeatherCareImpactService.invalidate_cache(device_id)` 在上述钩子中调用。

#### P9.2 默认值规范（全站）

| 字段 | 默认值 |
|------|--------|
| `healthScore` | 80 |
| `healthStatus` | `healthy` |
| `waterEveryDays` | 7 |
| `fertilizeEveryDays` | 30 |
| 陪伴天数 | `max(1, days since addedAt)` |

删除 `_normalize_plant` 中 `setdefault("healthScore", 100)`。

**验收标准**：
- [ ] 浇水后 30 分钟内天气影响反映最新 `lastWatered`
- [ ] 新项目植物默认 80 分，非 100

---

### P10：技术债清理

#### P10.1 删除遗留路径

- `memory_service._get_memory_json()` — 确认无环境使用后删除或仅测试保留
- `memories.json` 写入路径
- SQLite `reminders` 表（若 P0.5 决定废弃）
- 前端 `useWeather.js`

#### P10.2 统一工具函数

抽到 `backend/app_services/plant_utils.py`：
- `_parse_dt` / `_is_watered_on_or_after`（目前在 dashboard 重复）
- `_guess_category`
- `_calc_companion_days`

#### P10.3 文档与测试

- 更新 `CLAUDE.md` 存储架构说明
- 为核心服务补充单元测试：
  - `CalendarOccurrenceService.expand_occurrences`
  - `CareTaskService.resolve_tasks`（浇水抵扣）
  - `PlantHealthService.get_effective_health`

---

## 五、实施依赖关系图

```mermaid
flowchart TD
    P0[P0 存储层补全]
    P1[P1 养护记录单一读写]
    P2[P2 日历展开单一实现]
    P3[P3 待办/浇水状态统一]
    P4[P4 健康分统一]
    P5[P5 告警推送策略统一]
    P6[P6 Memory 聚合修复]
    P7[P7 前端收口]
    P8[P8 日历报告语义]
    P9[P9 缓存与默认值]
    P10[P10 技术债清理]

    P0 --> P1
    P0 --> P2
    P0 --> P4
    P1 --> P3
    P2 --> P3
    P2 --> P5
    P3 --> P5
    P4 --> P6
    P5 --> P6
    P3 --> P7
    P4 --> P7
    P6 --> P7
    P2 --> P8
    P3 --> P8
    P3 --> P9
    P4 --> P9
    P7 --> P10
    P8 --> P10
    P9 --> P10
```

**可并行**：
- P1 与 P2 可并行（都依赖 P0）
- P4 与 P1/P2 可并行（都依赖 P0）
- P8 与 P7 可并行（依赖 P2/P3）

**关键路径**：`P0 → P2 → P3 → P6 → P7`

---

## 六、风险与回滚

| 风险 | 缓解 |
|------|------|
| 增强 memory 后响应变大 | plants 派生字段按需：全量 memory vs `?fields=plants,sessions` |
| 前端改 API 期间新旧并存 | 每阶段保持旧 API 行为兼容一个版本，标记 deprecated |
| 浇水抵扣规则变更导致待办数骤降 | 变更前打日志对比旧新结果一周；提供 `?strict=false` 调试开关 |
| DB migration 失败 | ALTER TABLE 前备份 `plantpulse.db`；迁移脚本可逆 |
| 月视图性能（后端展开） | occurrences API 加缓存或按月批量查询 |

回滚策略：每阶段独立 PR，可单独 revert；P0 migration 保留 down 脚本。

---

## 七、验收总清单（全部完成后）

- [ ] 同一植物在侧边栏、植物库、天气影响、控制台的健康分一致
- [ ] 今天浇过水后，侧边栏/植物库/控制台不再显示该浇水待办
- [ ] 控制台「本周计划」与日历 occurrences 可对账
- [ ] 月视图区分「实际养护」与「计划日程」，有图例
- [ ] 周报「养护习惯分」与 UI「健康分」名称不混淆
- [ ] 重启后主动推送、室内环境、健康快照仍在
- [ ] 智能预警阈值只在一处配置，前后端一致
- [ ] 前端无重复日历展开、无本地健康分/lastWatered 重算
- [ ] 浇水/施肥后天气影响缓存及时更新
- [ ] 助手说「我给 XX 浇水」后，各页面待办/lastWatered 一致更新
- [ ] 助手说「N 分钟后提醒」时，日程时间解析正确（非写死 1 小时）

---

## 八、建议 PR 拆分（便于审查）

| PR | 阶段 | 说明 |
|----|------|------|
| PR-1 | P0 | DB schema + preferences 持久化 + health_snapshots |
| PR-2 | P0.4 + P1 | calendar/monthly 纯 DB + CareRecordService |
| PR-3 | P2 | CalendarOccurrenceService + occurrences API |
| PR-4 | P3 | CareTaskService + 改造 pending/dashboard/library |
| PR-5 | P4 | PlantHealthService + 报告字段改名 |
| PR-6 | P5 + P6 | AlertPolicy + 聊天写入收口（ReminderScheduleParser）+ MemoryFacade schema v3 |
| PR-7 | P7 | 前端收口 |
| PR-8 | P8 + P9 + P10 | 语义澄清 + 缓存 + 清理 |

---

## 九、待你确认的产品决策

实施前需拍板：

1. **月重复步进**：固定 30 天 vs `relativedelta(months=1)`？（推荐后者）
2. **plants-library 是否合并进 memory**？（推荐保留别名，内部分流同一 Facade）
3. **病害诊断是否写入 health_snapshots 并覆盖展示分**？（推荐仅写快照，不覆盖相册 effective）
4. **168h 未浇告警与日历待办并存时 UI 如何展示**？（推荐两条不同文案，不合并）
5. **schemaVersion 3 是否就地覆盖 healthScore 还是新增 effectiveHealth 字段**？（推荐就地覆盖，减少前端改动）
6. **短周期提醒（< 1h）推送方式**？（推荐 P5.4 方案 B：日历 event + active_push，不做系统级 Push）
7. **相对时间解析优先级**：用户消息正则 vs LLM 结构化 JSON？（推荐双通道合并，LLM 兜底复杂表达如「下周一下午」）

---

**下一步**：你确认方案与第九节决策后，按 P0 → P10 顺序逐 PR 实施。本阶段不改动代码。
