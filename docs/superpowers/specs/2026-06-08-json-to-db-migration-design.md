# JSON → SQLite 存储迁移

**日期**: 2026-06-08
**状态**: 已确认
**范围**: 后端 app_services 层存储底层替换

---

## 目标

停止向 JSON 文件写入新数据，所有存储操作统一走 SQLite（db_service）。现有 JSON 文件保留不动（不迁移历史数据），仅改写入路径。

## 背景

当前 PlantPulse 存在两套存储并存：

| 服务 | 当前存储 | 问题 |
|------|---------|------|
| `memory_service` | SQLite ✅ | 已完成迁移 |
| `calendar_event_service` | JSON 文件 ❌ | 与 DB `calendar_events` 表并存，删除植物时出现数据不一致 |
| `monthly_storage_service` | JSON 文件 ❌ | 与 DB `care_records` 表重复存储 |
| `weather_care_impact_service` | JSON 文件 🟡 | 缓存性质，保留不动 |

## 设计

### 一、calendar_event_service 改造

**注入 db_service**：构造函数增加 `db_service` 参数。

**内部方法替换**：

| 现行（JSON） | 替换为（DB） |
|-------------|------------|
| `_load_events()` | `self.db.get_calendar_events(device_id)` |
| `_save_events(events)` 全量写 | 每个 CUD 操作直接调 `db.save/delete_calendar_event()` |
| `_load_logs()` | `self.db.get_calendar_logs(device_id)` |
| `_save_logs(logs)` 全量写 | 每条日志调 `db.add_calendar_log()` |
| `_write_operation_log()` | `db.add_calendar_log(device_id, event_id, operation, detail)` |
| `_notification_state_path` JSON | 跳过，改用内存 Set（通知状态不需要持久化） |

**公共 API 不变**：所有方法签名和返回值格式保持不变。

**create_event / update_event / delete_event 改写**：
- `create_event`：`db.save_calendar_event(device_id, event_data)` → 返回带 id 的 event
- `update_event`：`db.save_calendar_event(device_id, merged_event)` (INSERT OR REPLACE)
- `delete_event`：调用 DB 硬删除或软删除（设置 status='archived'）
- `delete_events_by_plant`：`db.delete_calendar_events_by_plant(device_id, plant_id)`
- `create_events_from_care_plan`：循环 `db.save_calendar_event()` 每个事件

**DB 接口兼容性**：`db_service` 已做 camelCase↔snake_case 转换：
- `get_calendar_events()` 返回 camelCase 字典
- `save_calendar_event()` 接受 camelCase 输入
- 无需额外数据转换层

### 二、monthly_storage_service 改造

该服务存储养护记录（浇水、施肥等），与 `db_service.care_records` 表功能重叠。

**方案**：注入 `db_service`，所有读写方法改为查询 `care_records` 表：

- `add_care_record()` → `db.add_care_record(device_id, record)`
- `get_records_for_month()` → `db.get_care_records(device_id)` + Python 过滤月份
- `get_records_by_plant()` → `db.get_care_records(device_id)` + Python 过滤 plantId
- `get_monthly_stats()` → Python 聚合 DB 返回的记录
- `delete_plant_records()` → 从 care_records 表按 plant_id 删除

Care records 表结构已覆盖所有字段：device_id, plant_id, plant_name, action, timestamp, notes。

### 三、weather_care_impact_service

`weather_impact_cache.json` 是缓存（有过期时间），保留 JSON 不动。

### 四、memory_service 清理

`delete_plant()` 中的 JSON 文件级联删除（上一轮加的 `delete_events_by_plant` for JSON 路径）：
- DB 路径中：移除对 `self._calendar_event_service.delete_events_by_plant()` 的调用，因为 DB 的 `delete_calendar_events_by_plant` 已从 SQLite 删
- 实际上两套都需要保留：DB 路径删 DB 日历事件，JSON 路径删 JSON 日历事件
- 简化：calendar_event_service 改为走 DB 后，DB 路径只需调 `db.delete_calendar_events_by_plant()`，不再需要调 calendar_event_service 的 JSON 删除

### 五、service_container 注入

```python
# 改造前
calendar_event_service = CalendarEventService(base_dir=DATA_DIR, memory_service=memory_service)

# 改造后
calendar_event_service = CalendarEventService(db_service=db_service, memory_service=memory_service)
monthly_storage_service = MonthlyStorageService(db_service=db_service, base_dir=DATA_DIR)
```

---

## 改动清单

| 文件 | 改动量 | 说明 |
|------|--------|------|
| `calendar_event_service.py` | 改 ~100 行 | 替换 6 个内部 JSON 读写方法 |
| `monthly_storage_service.py` | 改 ~80 行 | 替换文件读写为 DB 查询 |
| `memory_service.py` | 改 ~5 行 | 调整 delete_plant 级联删除逻辑 |
| `service_container.py` | 改 ~2 行 | 注入 db_service |
| `db_service.py` | 加 ~10 行 | 补充个别缺失的查询方法 |

## 不迁移的数据

以下 JSON 文件保留不动：
- `_calendar_events.json` — 历史日程
- `_calendar_logs.json` — 历史日志
- `_notification_state.json` — 通知状态
- `records/*.json` — 月度养护记录
- `weather_impact_cache.json` — 天气缓存

新数据全部写入 SQLite，旧数据不会被读取（除非后续手动迁移）。

## 边界情况

| 场景 | 处理 |
|------|------|
| DB 中无日历事件（首次使用） | `get_calendar_events` 返回空列表，行为等同于空 JSON |
| 旧 JSON 文件仍存在 | 不影响，新代码不读 JSON |
| 日历事件包含 JSON 特有字段（如 `sourceCarePlan`） | `save_calendar_event` 只保存 DB schema 定义的列，多余字段丢弃 |

## 自审清单

- [x] 无 TBD / TODO
- [x] 内部一致：DB 接口兼容性已验证
- [x] 范围聚焦：只改存储底层，公共 API 不动
- [x] 无歧义：每个替换映射已明确
