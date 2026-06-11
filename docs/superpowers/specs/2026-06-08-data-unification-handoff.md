# PlantPulse 数据源统一 — 实施进度与接续指南

**日期**: 2026-06-08  
**用途**: 本对话数据整合工作的**单一接续文档**（可在新对话中直接 `@` 引用）  
**完整方案**: [2026-06-08-data-source-unification-design.md](./2026-06-08-data-source-unification-design.md)  
**前置迁移**: [2026-06-08-json-to-db-migration-design.md](./2026-06-08-json-to-db-migration-design.md)

---

## 一、这件事在解决什么

PlantPulse 处于 SQLite 迁移中途，同一概念有多条读写路径、多套派生算法，导致：

- 侧边栏 / 植物库 / 控制台 / 日历看到的**待办数、浇水状态、健康分**不一致
- 部分字段写了读不到（`activePushes`、`healthSnapshots` 等）
- 日历重复展开在 **4 处各写一份**，月重复步进还不一致（30 天 vs `relativedelta`）

**统一目标（两句话）**：

1. **展示路径**：前端只读聚合 API 的派生结果，不再本地重算健康分、待办、日历展开  
2. **写入路径**：聊天、按钮、后处理等写操作收口到领域服务，能力不缩减

---

## 二、产品决策（已确认，勿擅自改）

| 决策 | 内容 |
|------|------|
| 默认健康分 | **80**（非 100） |
| 月重复步进 | **`relativedelta(months=interval)`**（非固定 30 天） |
| `reminders` 表 | 废弃方向，统一用 `calendar_events` + 待办服务 |
| 控制台「本周预期」 | 展示未来 7 天计划（可与侧边栏「仅逾期+今日」窗口不同） |
| 植物库「待浇水」 | 仅统计**已到期**（`occ.date() <= today`）且未浇 |
| LTM / 天气缓存 JSON | 不在本次统一范围 |

---

## 三、阶段进度总览

| 阶段 | 名称 | 状态 | 说明 |
|------|------|------|------|
| **P0** | 存储层补全 | ✅ 已完成 | schema、health_snapshots、preferences、默认分 80 |
| **P1** | 养护记录单一读写 | ✅ 已完成 | `CareRecordService` 唯一写入 |
| **P2** | 日历展开单一实现 | ✅ 已完成 | `CalendarOccurrenceService` + occurrences API |
| **P3** | 待办/浇水状态统一 | ⏳ 下一步 | 新建 `CareTaskService` |
| **P4** | 健康分统一 | 待做 | `PlantHealthService` |
| **P5** | 告警 + 聊天写入收口 | 待做 | 含相对时间提醒 P5.4 |
| **P6–P10** | 聚合 API、前端收口、清理 | 待做 | 见完整方案 |

**关键路径**: `P0 → P2 → P3 → P6 → P7`

---

## 四、已完成工作明细

### P0：存储层补全

- `plants` 补 `health_status`、`health_issues`、`health_suggestions`、`health_updated_at`
- 新表 `health_snapshots`；`device_preferences` 持久化 `activePushes`、`indoorEnvironment`
- `get_memory()` 返回上述字段 + `healthSnapshots`
- `health_check_service` 写快照；健康异常提醒改 `calendar_event_service.create_event`
- 养护记录去掉 SQLite 双写
- **测试**: `backend/test_p0_migration.py`

**关键文件**: `db_service.py`、`memory_service.py`、`health_check_service.py`、`active_push_service.py`、`environment_adjustment_service.py`

### P1：养护记录单一读写

- 新建 `backend/app_services/care_record_service.py`（唯一写入 + 日历完成钩子 + 天气缓存失效）
- `memory_service.add_care_record` 委托该服务
- `monthly_storage_service` 改为只读统计
- `dashboard.py`、`weather_care_impact_service` 改读 `care_record_service`
- 前端 `ChatView.vue` 删除 `care_records` snake_case 兜底
- **测试**: `backend/test_p1_care_records.py`

### P2：日历展开单一实现

- 新建 `backend/app_services/calendar_occurrence_service.py`（唯一展开，月/年用 `relativedelta`）
- `calendar_event_service`：`get_occurrences`、`get_pending_tasks`、`auto_complete_due_occurrences`、`_event_occurs_in_range` 均改调该服务
- **新 API**: `GET /api/calendar/{device_id}/occurrences?from=YYYY-MM-DD&to=YYYY-MM-DD`
- 删除重复展开：`dashboard.py`（2 处）、`chat.py`（改调 `auto_complete_due_occurrences`）
- 前端 `useCalendar.js` 删除 `expandRecurringEvents`，月/周/日视图调 occurrences API
- **测试**: `backend/test_p2_occurrences.py`

**关键文件**: `calendar_occurrence_service.py`、`calendar_event_service.py`、`routers/calendar_events.py`、`routers/dashboard.py`、`routers/chat.py`、`frontend/src/composables/useCalendar.js`

### 本对话顺带修复（非独立阶段）

| 问题 | 原因 | 修复 |
|------|------|------|
| 日历「加载事件失败」 | 前端 `endDate` 写死 `-31`，6 月非法 | `useCalendar.js` 用 `lastDayOfMonth()`；后端 `_parse_range_end` 容错 |
| 过去日程不变灰 | 仅 `_completed` 才变淡 | `useCalendar.js` 加 `_isPast`；`CareCalendar.vue` 加 `.event-past` |
| 本周预期「6/9 显示今天」 | `daysLeft` 用 `(occ-now).days`（<24h 算 0） | 改为 `(occ.date()-now.date()).days`（`dashboard.py` + `calendar_event_service`） |

---

## 五、下一步：P3 待办/浇水状态统一

**目标**: 侧边栏、控制台、植物库、天气影响、聊天上下文里的「待浇水」含义一致。

**要做的事**（详见完整方案 §P3）：

1. 新建 `CareTaskService`，在 P2 展开结果上叠加：
   - 浇水记录抵扣（`lastWatered >= occ.date()` 则隐藏浇水待办）
   - 统一时间窗口策略（侧边栏 `due_today`、控制台 `next_7_days`、植物库 `due_only`）
2. 改造消费方：`get_pending_tasks`、`get_dashboard`、`get_plants_library`、`weather_care_impact_service`、`chat.py` 今日任务上下文
3. **验收**:
   - 今天浇过水 → 侧边栏、植物库、控制台不再显示该浇水待办
   - 三处待办计数在相同策略下一致

**P3 之后**: P4 健康分 → P6 Memory 聚合 → P7 前端收口

---

## 六、验证方式

```bash
# 后端（在 backend 目录）
python test_p0_migration.py
python test_p1_care_records.py
python test_p2_occurrences.py

# 改后端后需重启
python main.py   # http://localhost:8000

# 前端
cd frontend && npm run dev   # http://localhost:5173
```

**手动抽查**:

- 控制台「本周预期」：`daysLeft` 按日历日，6/9 任务在 6/8 应显示「1天后」
- 日历月/周/日：重复日程与后端 occurrences 一致
- 聊天「我给 XX 浇了水」→ 养护记录写入 + 自动完成对应日历 occurrence

---

## 七、注意事项

1. **`service_container` 导入会初始化 LLM**：无 `DASHSCOPE_API_KEY` 时 `python -c "from app_services.service_container import ..."` 可能失败；冒烟测试可直引 `db_service` + 各 Service 构造，见 `test_p*.py`
2. **改后端必须重启** `python main.py`
3. **前端无 vue-router**：状态靠 composables + `App.vue` tab 切换
4. **数据文件**: 主库 `backend/data/plantpulse.db`；设备记忆仍在 `backend/data/memory/`

---

## 八、新对话 vs 继续本对话

| 方式 | 建议 |
|------|------|
| **继续本对话** | 适合紧接着做 P3、追问刚修过的 bug、小步迭代 |
| **开新对话** | 上下文已很长时更合适；把本文档 + 完整方案 `@` 给新助手即可 |

**开新对话时建议粘贴**：

```
继续 PlantPulse 数据源统一，P0–P2 已完成。
请读：docs/superpowers/specs/2026-06-08-data-unification-handoff.md
完整方案：docs/superpowers/specs/2026-06-08-data-source-unification-design.md
下一步做 P3：CareTaskService 待办/浇水状态统一。
```

本对话历史较长，**若感觉回复变慢或容易丢上下文，开新对话 + 引用 handoff 文档更稳**；若马上要继续 P3，**本对话也可以直接继续**。

---

## 九、相关文件索引

| 类型 | 路径 |
|------|------|
| 完整设计 | `docs/superpowers/specs/2026-06-08-data-source-unification-design.md` |
| 本接续文档 | `docs/superpowers/specs/2026-06-08-data-unification-handoff.md` |
| 日历展开 | `backend/app_services/calendar_occurrence_service.py` |
| 养护记录 | `backend/app_services/care_record_service.py` |
| 存储层 | `backend/app_services/db_service.py`、`memory_service.py` |
| 控制台聚合 | `backend/routers/dashboard.py` |
| 日历前端 | `frontend/src/composables/useCalendar.js` |
| 冒烟测试 | `backend/test_p0_migration.py`、`test_p1_care_records.py`、`test_p2_occurrences.py` |
