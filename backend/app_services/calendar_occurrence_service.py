"""
日历重复日程展开 — P2 单一实现
所有 occurrence 展开逻辑集中于此模块。
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

from dateutil.relativedelta import relativedelta


class CalendarOccurrenceService:
    """重复日程展开服务（无状态）"""

    MAX_OCCURRENCES = 500

    @staticmethod
    def parse_datetime(ts: str) -> Optional[datetime]:
        if not ts:
            return None
        s = ts.strip().replace("Z", "").split("+")[0]
        if " " in s and "T" not in s:
            s = s.replace(" ", "T", 1)
        try:
            return datetime.fromisoformat(s)
        except ValueError:
            return None

    @staticmethod
    def parse_range_start(date_str: str) -> Optional[datetime]:
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str + "T00:00:00")
        except ValueError:
            return None

    @staticmethod
    def parse_range_end(date_str: str) -> Optional[datetime]:
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str + "T23:59:59")
        except ValueError:
            parts = date_str.split("-")
            if len(parts) == 3:
                from calendar import monthrange
                y, m = int(parts[0]), int(parts[1])
                last = monthrange(y, m)[1]
                return datetime(y, m, last, 23, 59, 59)
        return None

    @staticmethod
    def occurrence_key(dt: datetime) -> str:
        return dt.isoformat()[:16]

    @staticmethod
    def _parse_repeat_end(repeat_end_date_str: Optional[str]) -> Optional[datetime]:
        if not repeat_end_date_str:
            return None
        if "T" in repeat_end_date_str:
            return CalendarOccurrenceService.parse_datetime(repeat_end_date_str)
        try:
            return datetime.fromisoformat(repeat_end_date_str + "T23:59:59")
        except ValueError:
            return None

    @classmethod
    def _advance(cls, current: datetime, repeat_type: str, repeat_interval: int) -> datetime:
        interval = max(1, int(repeat_interval or 1))
        if repeat_type == "daily":
            return current + timedelta(days=interval)
        if repeat_type == "weekly":
            return current + timedelta(weeks=interval)
        if repeat_type == "monthly":
            return current + relativedelta(months=interval)
        if repeat_type == "yearly":
            return current + relativedelta(years=interval)
        return current + timedelta(days=interval)

    @classmethod
    def expand_occurrences(
        cls,
        event: Dict[str, Any],
        range_start: datetime,
        range_end: datetime,
    ) -> List[datetime]:
        """展开单条日程在区间内的所有发生时刻"""
        evt_time = cls.parse_datetime(event.get("eventTime", ""))
        if not evt_time:
            return []

        repeat_type = event.get("repeatType") or "none"
        repeat_interval = event.get("repeatInterval", 1)
        repeat_end = cls._parse_repeat_end(event.get("repeatEndDate"))
        effective_end = min(repeat_end, range_end) if repeat_end else range_end

        if not repeat_type or repeat_type == "none":
            if range_start <= evt_time <= range_end:
                return [evt_time]
            return []

        result: List[datetime] = []
        current = evt_time
        steps = 0

        while current < range_start and current <= effective_end:
            nxt = cls._advance(current, repeat_type, repeat_interval)
            if nxt <= current:
                break
            current = nxt
            steps += 1
            if steps > cls.MAX_OCCURRENCES:
                return result

        steps = 0
        while current <= effective_end:
            if current >= range_start:
                result.append(current)
            nxt = cls._advance(current, repeat_type, repeat_interval)
            if nxt <= current:
                break
            current = nxt
            steps += 1
            if steps > cls.MAX_OCCURRENCES:
                break
        return result

    @classmethod
    def expand_event_to_tasks(
        cls,
        event: Dict[str, Any],
        range_start: datetime,
        range_end: datetime,
        *,
        exclude_completed: bool = True,
        exclude_dismissed: bool = True,
    ) -> List[Dict[str, Any]]:
        if event.get("status", "active") == "archived":
            return []

        completed_occs = set(event.get("completedOccurrences") or [])
        dismissed_occs = set(event.get("dismissedOccurrences") or [])
        tasks: List[Dict[str, Any]] = []

        for occ in cls.expand_occurrences(event, range_start, range_end):
            key = cls.occurrence_key(occ)
            if key in completed_occs:
                status = "completed"
            elif key in dismissed_occs:
                status = "dismissed"
            else:
                status = "pending"

            if exclude_completed and status == "completed":
                continue
            if exclude_dismissed and status == "dismissed":
                continue

            tasks.append({
                "eventId": event.get("id", ""),
                "plantId": event.get("plantId", ""),
                "plantName": event.get("plantName", ""),
                "action": event.get("action", ""),
                "title": event.get("title", ""),
                "scheduledAt": occ.isoformat(),
                "occurrenceKey": key,
                "priority": event.get("priority", "medium"),
                "status": status,
                "repeatType": event.get("repeatType", "none"),
                "repeatInterval": event.get("repeatInterval", 1),
                "repeatEndDate": event.get("repeatEndDate"),
                "notes": event.get("notes", ""),
                "durationMin": event.get("durationMin", 30),
                "reminderOffsets": event.get("reminderOffsets", []),
            })
        return tasks

    @classmethod
    def expand_all_events(
        cls,
        events: List[Dict[str, Any]],
        range_start: datetime,
        range_end: datetime,
        *,
        exclude_completed: bool = True,
        exclude_dismissed: bool = True,
    ) -> List[Dict[str, Any]]:
        all_tasks: List[Dict[str, Any]] = []
        for event in events:
            all_tasks.extend(
                cls.expand_event_to_tasks(
                    event, range_start, range_end,
                    exclude_completed=exclude_completed,
                    exclude_dismissed=exclude_dismissed,
                )
            )
        all_tasks.sort(key=lambda t: t.get("scheduledAt", ""))
        return all_tasks
