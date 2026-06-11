"""
养护日历日程管理服务
功能：
1. 日程 CRUD（创建/查询/修改/删除）
2. 进程冲突检测
3. 养护计划 → 日历事件（单向创建）
4. 完整操作日志记录
5. 日历通知生成（不写入reminders，直接返回通知列表）

存储: SQLite (db_service)，不再使用 JSON 文件
"""

import os
import json
from calendar import monthrange
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from uuid import uuid4

from app_services.calendar_occurrence_service import CalendarOccurrenceService


class CalendarEventService:

    def __init__(self, base_dir: str = None, memory_service=None, db_service=None,
                 weather_care_impact_service=None):
        self.base_dir = base_dir or "data/memory"
        self.memory_service = memory_service
        self.db = db_service
        self.weather_impact = weather_care_impact_service
        # 通知去重：内存 Set，重启后清空（通知会重新检查）
        self._notified_keys: Dict[str, set] = {}
        # 迁移标记：避免重复迁移
        self._migrated_devices: set = set()

    def _json_events_path(self, device_id: str) -> str:
        return os.path.join(self.base_dir, device_id, "_calendar_events.json")

    def _load_events(self, device_id: str) -> List[Dict[str, Any]]:
        if self.db:
            events = self.db.get_calendar_events(device_id)
            # 一次性自动迁移：DB 为空但 JSON 文件有数据 → 导入
            if not events and device_id not in self._migrated_devices:
                self._migrated_devices.add(device_id)
                json_path = self._json_events_path(device_id)
                if os.path.exists(json_path):
                    try:
                        with open(json_path, "r", encoding="utf-8") as f:
                            json_events = json.load(f)
                        if json_events:
                            for evt in json_events:
                                self.db.save_calendar_event(device_id, evt)
                            print(f"[CalendarEvent] 已从 JSON 迁移 {len(json_events)} 条日程到 DB (device={device_id})")
                            return json_events
                    except Exception as e:
                        print(f"[CalendarEvent] JSON 迁移失败: {e}")
            return events
        return []

    def _save_events(self, device_id: str, events: List[Dict[str, Any]]):
        if self.db:
            self.db.replace_all_calendar_events(device_id, events)

    def _load_logs(self, device_id: str) -> List[Dict[str, Any]]:
        if self.db:
            return self.db.get_calendar_logs(device_id)
        return []

    def _write_operation_log(
        self, device_id: str, event_id: str, operation: str, detail: str
    ):
        if self.db:
            self.db.add_calendar_log(device_id, event_id, operation, detail)

    def _load_notified_keys(self, device_id: str) -> set:
        return self._notified_keys.get(device_id, set())

    def _save_notified_keys(self, device_id: str, keys: set):
        self._notified_keys[device_id] = keys

    def _invalidate_weather_cache(self, device_id: str):
        if self.weather_impact:
            try:
                self.weather_impact.invalidate_cache(device_id)
            except Exception as e:
                print(f"[CalendarEvent] 天气缓存失效失败 (非致命): {e}")

    # ==================== CRUD ====================

    @staticmethod
    def _parse_event_time(ts: str) -> Optional[datetime]:
        if not ts:
            return None
        normalized = ts.strip()
        if " " in normalized and "T" not in normalized:
            normalized = normalized.replace(" ", "T", 1)
        try:
            return datetime.fromisoformat(normalized)
        except ValueError:
            return None

    @staticmethod
    def _parse_range_end(end_date: str) -> Optional[datetime]:
        """解析查询区间结束日（兼容前端误传 6 月 31 日等非法日期）"""
        if not end_date:
            return None
        try:
            return datetime.fromisoformat(end_date + "T23:59:59")
        except ValueError:
            parts = end_date.split("-")
            if len(parts) != 3:
                return None
            try:
                year, month = int(parts[0]), int(parts[1])
                last_day = monthrange(year, month)[1]
                return datetime(year, month, last_day, 23, 59, 59)
            except (ValueError, TypeError):
                return None

    @staticmethod
    def _event_occurs_in_range(event: Dict[str, Any], start_date: Optional[str], end_date: Optional[str]) -> bool:
        """判断日程（含重复展开）在查询区间内是否有任意一次发生"""
        if not event.get("eventTime"):
            return not start_date and not end_date
        sd = datetime.fromisoformat(start_date) if start_date else datetime(1970, 1, 1)
        ed = CalendarEventService._parse_range_end(end_date) if end_date else datetime(2099, 12, 31, 23, 59, 59)
        return bool(CalendarOccurrenceService.expand_occurrences(event, sd, ed))

    async def get_events(
        self, device_id: str, plant_id: Optional[str] = None,
        action: Optional[str] = None, priority: Optional[str] = None,
        start_date: Optional[str] = None, end_date: Optional[str] = None,
        include_archived: bool = False,
    ) -> List[Dict[str, Any]]:
        events = self._load_events(device_id)
        result = []
        for e in events:
            if not include_archived and e.get("status", "active") == "archived":
                continue
            if plant_id and e.get("plantId") != plant_id:
                continue
            if action and e.get("action") != action:
                continue
            if priority and e.get("priority") != priority:
                continue
            if start_date or end_date:
                if not self._event_occurs_in_range(e, start_date, end_date):
                    continue
            result.append(e)
        return result

    async def get_event(self, device_id: str, event_id: str) -> Optional[Dict[str, Any]]:
        events = self._load_events(device_id)
        for e in events:
            if e["id"] == event_id:
                return e
        return None

    async def create_event(self, device_id: str, event_data: Dict[str, Any]) -> Dict[str, Any]:
        events = self._load_events(device_id)
        now = datetime.now().isoformat()

        event_id = f"calevt_{uuid4().hex[:12]}"
        title = str(event_data.get("title", ""))[:50]
        event_time = event_data.get("eventTime", now)
        repeat_type = event_data.get("repeatType", "none")
        repeat_interval = int(event_data.get("repeatInterval", 1))
        repeat_end_date = event_data.get("repeatEndDate")
        reminder_offsets = event_data.get("reminderOffsets", [])
        plant_id = event_data.get("plantId")
        plant_name = event_data.get("plantName")
        action = event_data.get("action")
        priority = event_data.get("priority", "medium")
        notes = event_data.get("notes")
        source_care_plan = event_data.get("sourceCarePlan")
        source_care_plan_id = None
        if source_care_plan:
            source_care_plan_id = f"careplan_{event_id}"

        event = {
            "id": event_id,
            "deviceId": device_id,
            "title": title,
            "eventTime": event_time,
            "repeatType": repeat_type,
            "repeatInterval": repeat_interval,
            "repeatEndDate": repeat_end_date,
            "reminderOffsets": reminder_offsets,
            "plantId": plant_id,
            "plantName": plant_name,
            "action": action,
            "priority": priority,
            "notes": notes,
            "sourceCarePlan": source_care_plan,
            "sourceCarePlanId": source_care_plan_id,
            "completedOccurrences": [],
            "createdAt": now,
            "updatedAt": now,
        }
        events.append(event)
        self._save_events(device_id, events)
        self._write_operation_log(device_id, event_id, "create", f"创建日程: {title}")
        self._invalidate_weather_cache(device_id)
        return event

    async def update_event(
        self, device_id: str, event_id: str, updates: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        events = self._load_events(device_id)
        event = None
        for e in events:
            if e["id"] == event_id:
                event = e
                break
        if not event:
            return None

        operation_note = updates.pop("operationNote", None)
        detail_parts = [f"修改日程: {event.get('title', '')}"]

        if "title" in updates and updates["title"] is not None:
            new_title = str(updates["title"])[:50]
            detail_parts.append(f"标题: {event['title']} → {new_title}")
            event["title"] = new_title
        if "eventTime" in updates and updates["eventTime"] is not None:
            detail_parts.append(f"时间: {event.get('eventTime','')[:16]} → {updates['eventTime'][:16]}")
            event["eventTime"] = updates["eventTime"]
        if "repeatType" in updates and updates["repeatType"] is not None:
            event["repeatType"] = updates["repeatType"]
            detail_parts.append(f"重复类型 → {updates['repeatType']}")
        if "repeatInterval" in updates and updates["repeatInterval"] is not None:
            event["repeatInterval"] = updates["repeatInterval"]
        if "repeatEndDate" in updates and updates["repeatEndDate"] is not None:
            event["repeatEndDate"] = updates["repeatEndDate"]
        if "reminderOffsets" in updates and updates["reminderOffsets"] is not None:
            event["reminderOffsets"] = updates["reminderOffsets"]
        if "priority" in updates and updates["priority"] is not None:
            event["priority"] = updates["priority"]
        if "notes" in updates and updates["notes"] is not None:
            event["notes"] = updates["notes"]

        if operation_note:
            detail_parts.append(f"备注: {operation_note}")

        event["updatedAt"] = datetime.now().isoformat()
        self._save_events(device_id, events)
        self._write_operation_log(
            device_id, event_id, "update", "; ".join(detail_parts)
        )
        self._invalidate_weather_cache(device_id)
        return event

    async def delete_event(self, device_id: str, event_id: str) -> bool:
        events = self._load_events(device_id)
        for e in events:
            if e["id"] == event_id:
                e["status"] = "archived"
                e["archivedAt"] = datetime.now().isoformat()
                e["updatedAt"] = datetime.now().isoformat()
                self._save_events(device_id, events)
                self._write_operation_log(
                    device_id, event_id, "archive", f"归档日程: {e.get('title', '')}"
                )
                self._invalidate_weather_cache(device_id)
                return True
        return False

    async def delete_event_series(self, device_id: str, event_id: str) -> int:
        events = self._load_events(device_id)
        target = None
        for e in events:
            if e["id"] == event_id:
                target = e
                break
        if not target:
            return 0
        src_id = target.get("sourceCarePlanId")
        if not src_id:
            await self.delete_event(device_id, event_id)
            return 1
        now_str = datetime.now().isoformat()
        count = 0
        for e in events:
            if e.get("sourceCarePlanId") == src_id and e.get("status", "active") != "archived":
                e["status"] = "archived"
                e["archivedAt"] = now_str
                e["updatedAt"] = now_str
                self._write_operation_log(
                    device_id, e["id"], "archive_series",
                    f"批量归档系列: {e.get('title', '')}"
                )
                count += 1
        if count > 0:
            self._save_events(device_id, events)
            self._invalidate_weather_cache(device_id)
        return count

    async def delete_events_by_plant(self, device_id: str, plant_id: str) -> int:
        """级联删除某植物的所有日历日程（硬删除），返回删除数量"""
        events = self._load_events(device_id)
        remaining = []
        deleted = 0
        for e in events:
            if e.get("plantId") == plant_id:
                self._write_operation_log(
                    device_id, e["id"], "delete",
                    f"植物 {plant_id} 被删除，级联删除日程: {e.get('title', '')}"
                )
                deleted += 1
            else:
                remaining.append(e)
        if deleted > 0:
            self._save_events(device_id, remaining)
            self._invalidate_weather_cache(device_id)
        return deleted

    async def complete_occurrence(self, device_id: str, event_id: str, occurrence_time: str) -> Optional[Dict[str, Any]]:
        events = self._load_events(device_id)
        for e in events:
            if e["id"] == event_id:
                completed = e.get("completedOccurrences", [])
                occ_key = occurrence_time[:16]
                if occ_key not in completed:
                    completed.append(occ_key)
                e["completedOccurrences"] = completed
                dismissed = e.get("dismissedOccurrences", [])
                if occ_key in dismissed:
                    e["dismissedOccurrences"] = [k for k in dismissed if k != occ_key]
                e["updatedAt"] = datetime.now().isoformat()
                self._save_events(device_id, events)
                self._write_operation_log(
                    device_id, event_id, "complete_occurrence",
                    f"完成单次日程: {e.get('title', '')} @ {occ_key}"
                )
                self._invalidate_weather_cache(device_id)
                return e
        return None

    async def auto_complete_due_occurrences(
        self, device_id: str, plant_id: str, action: str
    ) -> int:
        """记录养护操作后，自动完成该植物今日及逾期的对应日历任务"""
        now = datetime.now()
        today_end = now.replace(hour=23, minute=59, second=59)
        range_start = datetime(2000, 1, 1)
        events = await self.get_events(device_id, plant_id=plant_id, action=action)
        completed_count = 0

        for evt in events:
            if evt.get("status", "active") == "archived":
                continue
            for occ in CalendarOccurrenceService.expand_occurrences(evt, range_start, today_end):
                occ_key = CalendarOccurrenceService.occurrence_key(occ)
                completed_occs = set(evt.get("completedOccurrences") or [])
                dismissed_occs = set(evt.get("dismissedOccurrences") or [])
                if occ_key in completed_occs or occ_key in dismissed_occs:
                    continue
                if occ.date() <= now.date():
                    result = await self.complete_occurrence(device_id, evt["id"], occ_key)
                    if result:
                        completed_count += 1
        return completed_count

    async def dismiss_occurrence(self, device_id: str, event_id: str, occurrence_time: str) -> Optional[Dict[str, Any]]:
        """忽略单次提醒（不记为已完成）"""
        events = self._load_events(device_id)
        for e in events:
            if e["id"] == event_id:
                dismissed = e.get("dismissedOccurrences", [])
                occ_key = occurrence_time[:16]
                if occ_key not in dismissed:
                    dismissed.append(occ_key)
                e["dismissedOccurrences"] = dismissed
                e["updatedAt"] = datetime.now().isoformat()
                self._save_events(device_id, events)
                self._write_operation_log(
                    device_id, event_id, "dismiss_occurrence",
                    f"忽略单次提醒: {e.get('title', '')} @ {occ_key}"
                )
                self._invalidate_weather_cache(device_id)
                return e
        return None

    @staticmethod
    def _expand_event_occurrences(
        evt: Dict[str, Any], range_start: datetime, range_end: datetime
    ) -> List[datetime]:
        return CalendarOccurrenceService.expand_occurrences(evt, range_start, range_end)

    async def get_occurrences(
        self,
        device_id: str,
        range_start: datetime,
        range_end: datetime,
        *,
        plant_id: Optional[str] = None,
        action: Optional[str] = None,
        priority: Optional[str] = None,
        include_completed: bool = True,
        include_dismissed: bool = False,
    ) -> List[Dict[str, Any]]:
        """展开区间内所有日程发生次（P2 统一 API）"""
        events = await self.get_events(
            device_id, plant_id=plant_id, action=action, priority=priority,
        )
        return CalendarOccurrenceService.expand_all_events(
            events, range_start, range_end,
            exclude_completed=not include_completed,
            exclude_dismissed=not include_dismissed,
        )

    async def check_conflict(self, device_id: str, event_time_str: str,
                             exclude_event_id: Optional[str] = None,
                             repeat_type: str = "none") -> Dict[str, Any]:
        events = self._load_events(device_id)
        try:
            new_time = datetime.fromisoformat(event_time_str)
        except ValueError:
            return {"hasConflict": False, "conflictingEvents": [], "message": "时间格式无效"}

        conflicts = []
        new_end = new_time + timedelta(minutes=30)
        for e in events:
            if exclude_event_id and e["id"] == exclude_event_id:
                continue
            try:
                ev_time = datetime.fromisoformat(e["eventTime"])
            except ValueError:
                continue
            ev_end = ev_time + timedelta(minutes=30)
            if new_time < ev_end and new_end > ev_time:
                conflicts.append({
                    "id": e["id"],
                    "title": e.get("title", ""),
                    "eventTime": e["eventTime"],
                    "plantName": e.get("plantName", ""),
                })

        if conflicts:
            conflict_titles = ", ".join(c["title"] for c in conflicts[:3])
            message = f"与以下日程时间重叠: {conflict_titles}"
            return {"hasConflict": True, "conflictingEvents": conflicts, "message": message}
        return {"hasConflict": False, "conflictingEvents": [], "message": None}

    # ==================== 养护计划 → 日历事件 ====================

    async def create_events_from_care_plan(
        self, device_id: str, care_plan: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        events = self._load_events(device_id)
        plant_name = care_plan.get("plantName", "")
        source_care_plan_id = f"careplan_{plant_name}"

        now = datetime.now()
        created = []

        water_days = int(care_plan.get("waterEveryDays", 3))
        next_water_str = care_plan.get("nextWaterAt", "")
        if next_water_str:
            try:
                first_water = datetime.fromisoformat(next_water_str)
            except ValueError:
                first_water = now + timedelta(days=water_days)
        else:
            first_water = now + timedelta(days=water_days)
        water_end = now + timedelta(days=90)
        water_event = self._build_repeating_event(
            device_id=device_id, source_care_plan_id=source_care_plan_id,
            title=f"浇水 {plant_name}",
            start_time=first_water, end_date=water_end,
            repeat_type="daily", repeat_interval=water_days,
            plant_id=care_plan.get("plantId", ""),
            plant_name=plant_name, action="water",
            priority="high", care_plan=care_plan,
        )
        events.append(water_event)
        created.append(water_event)

        fertilize_days = int(care_plan.get("fertilizeEveryDays", 30))
        next_fertilize_str = care_plan.get("nextFertilizeAt", "")
        if next_fertilize_str:
            try:
                first_fertilize = datetime.fromisoformat(next_fertilize_str)
            except ValueError:
                first_fertilize = now + timedelta(days=fertilize_days)
        else:
            first_fertilize = now + timedelta(days=fertilize_days)
        fert_end = now + timedelta(days=180)
        fert_event = self._build_repeating_event(
            device_id=device_id, source_care_plan_id=source_care_plan_id,
            title=f"施肥 {plant_name}",
            start_time=first_fertilize, end_date=fert_end,
            repeat_type="daily", repeat_interval=fertilize_days,
            plant_id=care_plan.get("plantId", ""),
            plant_name=plant_name, action="fertilize",
            priority="medium", care_plan=care_plan,
        )
        events.append(fert_event)
        created.append(fert_event)

        self._save_events(device_id, events)
        for ev in created:
            self._write_operation_log(
                device_id, ev["id"], "create_from_plan",
                f"从养护计划创建: {ev['title']}"
            )
        self._invalidate_weather_cache(device_id)
        return created

    def _build_repeating_event(
        self, device_id: str, source_care_plan_id: str,
        title: str, start_time: datetime, end_date: datetime,
        repeat_type: str, repeat_interval: int,
        plant_id: str, plant_name: str, action: str,
        priority: str, care_plan: Dict[str, Any],
    ) -> Dict[str, Any]:
        now = datetime.now().isoformat()
        event_id = f"calevt_{uuid4().hex[:12]}"
        return {
            "id": event_id,
            "deviceId": device_id,
            "title": title[:50],
            "eventTime": start_time.strftime("%Y-%m-%dT%H:%M:%S"),
            "repeatType": repeat_type,
            "repeatInterval": repeat_interval,
            "repeatEndDate": end_date.strftime("%Y-%m-%d"),
            "reminderOffsets": ["1hour"],
            "plantId": plant_id,
            "plantName": plant_name,
            "action": action,
            "priority": priority,
            "notes": "",
            "sourceCarePlan": care_plan,
            "sourceCarePlanId": source_care_plan_id,
            "createdAt": now,
            "updatedAt": now,
        }

    # ==================== 日志查询 ====================

    async def get_operation_logs(
        self, device_id: str, event_id: Optional[str] = None, limit: int = 100
    ) -> List[Dict[str, Any]]:
        logs = self._load_logs(device_id)
        if event_id:
            logs = [l for l in logs if l.get("eventId") == event_id]
        logs.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return logs[:limit]

    # ==================== 日历通知 ====================

    async def get_pending_tasks(self, device_id: str) -> Dict[str, Any]:
        """从 calendar_events 展开获取今天需要做的养护任务（逾期 + 今天到期）"""
        if getattr(self, "care_task_service", None):
            return await self.care_task_service.get_due_today_tasks(device_id)

        now = datetime.now()
        today_end = now.replace(hour=23, minute=59, second=59)
        range_start = datetime(2000, 1, 1)

        overdue_tasks = []
        today_tasks = []
        action_map = {"water": "浇水", "fertilize": "施肥", "repot": "换盆"}

        occurrences = await self.get_occurrences(
            device_id, range_start, today_end,
            include_completed=False, include_dismissed=False,
        )
        for occ_task in occurrences:
            occ = CalendarOccurrenceService.parse_datetime(occ_task.get("scheduledAt", ""))
            if not occ:
                continue
            action = occ_task.get("action", "")
            plant_name = occ_task.get("plantName", "")
            task = {
                "id": occ_task.get("eventId", ""),
                "eventId": occ_task.get("eventId", ""),
                "plantId": occ_task.get("plantId", ""),
                "plantName": plant_name,
                "action": action,
                "message": f"{action_map.get(action, action)} {plant_name}",
                "scheduledAt": occ_task.get("scheduledAt", ""),
                "priority": occ_task.get("priority", "medium"),
            }
            if occ < now:
                task["overdueDays"] = (now.date() - occ.date()).days
                overdue_tasks.append(task)
            elif occ <= today_end:
                today_tasks.append(task)

        return {
            "overdue": overdue_tasks,
            "today": today_tasks,
            "pendingCount": len(overdue_tasks) + len(today_tasks),
        }

    async def get_completed_tasks(self, device_id: str) -> List[Dict[str, Any]]:
        events = self._load_events(device_id)
        action_map = {"water": "浇水", "fertilize": "施肥", "repot": "换盆"}
        completed = []
        for evt in events:
            completed_occs = evt.get("completedOccurrences", [])
            if not completed_occs:
                continue
            plant_name = evt.get("plantName", "")
            action = evt.get("action", "")
            evt_id = evt.get("id", "")
            for occ_key in completed_occs:
                completed.append({
                    "id": f"{evt_id}_{occ_key}",
                    "eventId": evt_id,
                    "plantId": evt.get("plantId", ""),
                    "plantName": plant_name,
                    "action": action,
                    "message": f"已完成{action_map.get(action, action)}：{plant_name}",
                    "scheduledAt": occ_key,
                    "status": "done",
                })
        completed.sort(key=lambda x: x.get("scheduledAt", ""), reverse=True)
        return completed

    async def check_calendar_notifications(self, device_id: str) -> List[Dict[str, Any]]:
        """检查日历事件的提醒时间，生成通知（持久化去重，支持重复日程各次 occurrence）"""

        now = datetime.now()
        window_start = now - timedelta(minutes=5)
        window_end = now + timedelta(minutes=1)
        occ_range_start = now - timedelta(days=1)
        occ_range_end = now + timedelta(days=2)
        events = self._load_events(device_id)
        persisted_keys = self._load_notified_keys(device_id)
        notified_keys = set(persisted_keys)

        offset_minutes = {"0min": 0, "5min": 5, "15min": 15, "30min": 30, "1hour": 60, "1day": 1440}
        new_notifications = []

        for event in events:
            if event.get("status", "active") == "archived":
                continue

            offsets = event.get("reminderOffsets", []) or ["0min"]
            completed_occs = set(event.get("completedOccurrences", []))
            dismissed_occs = set(event.get("dismissedOccurrences", []))

            for event_time in self._expand_event_occurrences(event, occ_range_start, occ_range_end):
                occ_key = event_time.isoformat()[:16]
                if occ_key in completed_occs or occ_key in dismissed_occs:
                    continue

                for offset_str in offsets:
                    offset_min = offset_minutes.get(offset_str, 0)
                    notify_time = event_time - timedelta(minutes=offset_min)

                    if offset_min == 0:
                        ontimed_window_start = now - timedelta(minutes=6)
                        if notify_time < ontimed_window_start or notify_time > window_end:
                            continue
                    else:
                        if notify_time < window_start or notify_time > window_end:
                            continue

                    notify_key = f"{event.get('id')}_{occ_key}_{offset_str}"
                    if notify_key in notified_keys:
                        continue

                    event_time_fmt = event_time.strftime("%m/%d %H:%M")
                    title = event.get("title", "日历日程")
                    action = event.get("action", "")
                    plant_name = event.get("plantName", "")
                    if action and plant_name:
                        action_labels = {"water": "浇水", "fertilize": "施肥", "repot": "换盆"}
                        action_label = action_labels.get(action, action)
                        msg_title = f"{action_label}{plant_name}"
                    else:
                        msg_title = title

                    message = f"📋 日程提醒：{msg_title}\n⏰ {event_time_fmt}"

                    new_notifications.append({
                        "id": f"notif_cal_{uuid4().hex[:8]}",
                        "eventId": event.get("id"),
                        "plantId": event.get("plantId"),
                        "plantName": plant_name,
                        "action": action or "calendar_reminder",
                        "message": message,
                        "notifyTime": notify_time.isoformat(),
                        "eventTime": event_time.isoformat(),
                        "priority": event.get("priority", "medium"),
                        "title": title,
                    })
                    notified_keys.add(notify_key)

        if new_notifications:
            self._save_notified_keys(device_id, notified_keys)

        return new_notifications
