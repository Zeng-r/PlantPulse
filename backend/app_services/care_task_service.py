"""
待办 / 浇水状态统一 — P3 单一派生实现
在 CalendarOccurrenceService 展开结果上叠加浇水抵扣与时间窗口策略。
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

from app_services.plant_utils import is_watered_on_or_after, parse_datetime


class CareTaskPolicy:
    """全站统一的待办策略配置"""
    WATER_DEDUCT_VIA_RECORD: bool = True
    PENDING_WINDOW: str = "due_today"       # 侧边栏：逾期 + 今日
    UPCOMING_WINDOW: str = "next_7_days"    # 控制台本周预期
    LIBRARY_NEEDS_WATER: str = "due_only"   # 植物库：仅已到期


_ACTION_LABELS = {"water": "浇水", "fertilize": "施肥", "repot": "换盆", "prune": "修剪"}


class CareTaskService:
    def __init__(self, calendar_event_service=None, care_record_service=None):
        self.calendar = calendar_event_service
        self.care_records = care_record_service

    @staticmethod
    def is_watered_on_or_after(last_watered: str, due_date) -> bool:
        """养护记录中的浇水时间是否已覆盖该到期日"""
        return is_watered_on_or_after(last_watered, due_date)

    def _get_last_watered_map(self, device_id: str) -> Dict[str, str]:
        if not self.care_records:
            return {}
        return self.care_records.get_last_actions_by_plant(device_id, "water")

    def _apply_water_deduction(
        self,
        tasks: List[Dict[str, Any]],
        last_watered_map: Dict[str, str],
    ) -> List[Dict[str, Any]]:
        if not CareTaskPolicy.WATER_DEDUCT_VIA_RECORD:
            return tasks
        result: List[Dict[str, Any]] = []
        for task in tasks:
            if task.get("action") != "water":
                result.append(task)
                continue
            pid = task.get("plantId", "")
            occ = parse_datetime(task.get("scheduledAt", ""))
            if not occ:
                result.append(task)
                continue
            last = last_watered_map.get(pid)
            if last and self.is_watered_on_or_after(last, occ.date()):
                continue
            result.append(task)
        return result

    async def resolve_tasks(
        self,
        device_id: str,
        range_start: datetime,
        range_end: datetime,
        *,
        apply_water_deduction: bool = True,
        plant_id: Optional[str] = None,
        action: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """展开日历 occurrence 并可选应用浇水抵扣"""
        if not self.calendar:
            return []
        raw = await self.calendar.get_occurrences(
            device_id, range_start, range_end,
            plant_id=plant_id, action=action,
            include_completed=False, include_dismissed=False,
        )
        if apply_water_deduction:
            last_map = self._get_last_watered_map(device_id)
            raw = self._apply_water_deduction(raw, last_map)
        return raw

    @staticmethod
    def _format_task(occ_task: Dict[str, Any], *, overdue_days: Optional[int] = None) -> Dict[str, Any]:
        action = occ_task.get("action", "")
        plant_name = occ_task.get("plantName", "")
        event_id = occ_task.get("eventId", "")
        task = {
            "id": event_id,
            "eventId": event_id,
            "plantId": occ_task.get("plantId", ""),
            "plantName": plant_name,
            "action": action,
            "message": f"{_ACTION_LABELS.get(action, action)} {plant_name}",
            "scheduledAt": occ_task.get("scheduledAt", ""),
            "priority": occ_task.get("priority", "medium"),
            "occurrenceKey": occ_task.get("occurrenceKey", ""),
        }
        if overdue_days is not None:
            task["overdueDays"] = overdue_days
        return task

    async def get_due_today_tasks(self, device_id: str) -> Dict[str, Any]:
        """侧边栏 / 聊天：逾期 + 今日到期（含浇水抵扣）"""
        now = datetime.now()
        today_end = now.replace(hour=23, minute=59, second=59)
        range_start = datetime(2000, 1, 1)

        occurrences = await self.resolve_tasks(
            device_id, range_start, today_end, apply_water_deduction=True,
        )
        overdue_tasks: List[Dict[str, Any]] = []
        today_tasks: List[Dict[str, Any]] = []

        for occ_task in occurrences:
            occ = parse_datetime(occ_task.get("scheduledAt", ""))
            if not occ:
                continue
            if occ < now:
                overdue_tasks.append(
                    self._format_task(occ_task, overdue_days=(now.date() - occ.date()).days)
                )
            elif occ <= today_end:
                today_tasks.append(self._format_task(occ_task))

        return {
            "overdue": overdue_tasks,
            "today": today_tasks,
            "pendingCount": len(overdue_tasks) + len(today_tasks),
        }

    async def get_dashboard_tasks(self, device_id: str) -> Dict[str, Any]:
        """控制台：逾期 + 未来 7 天计划（含浇水抵扣）"""
        now = datetime.now()
        week_end = now + timedelta(days=7)
        range_start = datetime(2000, 1, 1)

        occurrences = await self.resolve_tasks(
            device_id, range_start, week_end, apply_water_deduction=True,
        )
        overdue_tasks: List[Dict[str, Any]] = []
        upcoming_tasks: List[Dict[str, Any]] = []

        for occ_task in occurrences:
            occ = parse_datetime(occ_task.get("scheduledAt", ""))
            if not occ:
                continue
            if now <= occ < week_end:
                task = self._format_task(occ_task)
                task["daysLeft"] = (occ.date() - now.date()).days
                task["_source"] = "calendar"
                upcoming_tasks.append(task)
            elif occ < now:
                task = self._format_task(
                    occ_task, overdue_days=(now.date() - occ.date()).days
                )
                task["_source"] = "calendar"
                overdue_tasks.append(task)

        return {"overdue": overdue_tasks, "upcoming": upcoming_tasks}

    async def get_plant_due_tasks(
        self, device_id: str, plant_id: str
    ) -> List[Dict[str, Any]]:
        """植物库：仅已到期且未完成的待办（含浇水抵扣）"""
        now = datetime.now()
        today_end = now.replace(hour=23, minute=59, second=59)
        range_start = datetime(2000, 1, 1)

        occurrences = await self.resolve_tasks(
            device_id, range_start, today_end,
            apply_water_deduction=True, plant_id=plant_id,
        )
        due: List[Dict[str, Any]] = []
        for occ_task in occurrences:
            occ = parse_datetime(occ_task.get("scheduledAt", ""))
            if not occ or occ.date() > now.date():
                continue
            due.append({**occ_task, "_occ": occ})
        return due

    async def get_plant_task_status(
        self, device_id: str, plant_id: str
    ) -> Dict[str, Any]:
        """单株植物的待办摘要（植物库用）"""
        due_tasks = await self.get_plant_due_tasks(device_id, plant_id)
        last_watered = None
        if self.care_records:
            last_watered = self.care_records.get_last_action(device_id, plant_id, "water")
        needs_water = any(t.get("action") == "water" for t in due_tasks)
        return {
            "pendingTaskCount": len(due_tasks),
            "needsWater": needs_water,
            "lastWatered": last_watered,
            "dueTasks": due_tasks,
        }

    async def get_pending_reminders(self, device_id: str) -> List[Dict[str, Any]]:
        """聊天响应：合并逾期 + 今日待办"""
        tasks = await self.get_due_today_tasks(device_id)
        return tasks.get("overdue", []) + tasks.get("today", [])
