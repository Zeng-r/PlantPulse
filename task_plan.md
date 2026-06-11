# Task Plan: JSON → SQLite 存储迁移

## Goal
将 calendar_event_service、monthly_storage_service 的 JSON 文件读写替换为 SQLite DB 调用，统一存储层。

## Design Spec
`docs/superpowers/specs/2026-06-08-json-to-db-migration-design.md`

## Phases

### Phase 1: calendar_event_service 改造
- [ ] 注入 db_service
- [ ] 替换 _load_events / _save_events → db.get/save_calendar_event
- [ ] 替换 _load_logs / _save_logs → db.get/add_calendar_log
- [ ] 替换 _write_operation_log → db.add_calendar_log
- [ ] 移除 _notification_state JSON（改用内存 Set）
- [ ] 重写所有公共方法中的 JSON 操作
- **Status:** pending

### Phase 2: monthly_storage_service 改造
- [ ] 注入 db_service
- [ ] 替换 _load_month_file / _save_month_file → db care_records 操作
- [ ] 重写所有公共方法
- **Status:** pending

### Phase 3: memory_service 调整
- [ ] delete_plant 中移除 calendar_event_service.delete_events_by_plant（JSON 路径）
- [ ] 保留 db.delete_calendar_events_by_plant（DB 路径）
- **Status:** pending

### Phase 4: service_container 注入
- [ ] calendar_event_service 构造传入 db_service
- [ ] monthly_storage_service 构造传入 db_service
- **Status:** pending

### Phase 5: 验证
- [ ] 语法编译检查
- [ ] 导入检查
- **Status:** pending

## Key Decisions
| Decision | Rationale |
|----------|-----------|
| 不改公共 API | 最小改动，调用方无感知 |
| 旧 JSON 文件保留 | 用户确认不迁移历史数据 |
| weather_impact_cache 保留 JSON | 缓存性质，无需迁移 |
