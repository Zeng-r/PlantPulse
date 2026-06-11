"""
养护记录服务 — P1 单一读写入口
所有 care_records 的查询与写入经此服务，避免多路径不一致。
"""
from datetime import datetime
from typing import Dict, Any, List, Optional

from app_services.plant_utils import parse_datetime

_CALENDAR_COMPLETE_ACTIONS = frozenset({"water", "fertilize", "repot", "prune"})


class CareRecordService:
    def __init__(
        self,
        db_service=None,
        calendar_event_service=None,
        weather_care_impact_service=None,
    ):
        self.db = db_service
        self.calendar = calendar_event_service
        self.weather_impact = weather_care_impact_service

    @staticmethod
    def _parse_ts(ts: str) -> Optional[datetime]:
        return parse_datetime(ts)

    def get_care_records(
        self,
        device_id: str,
        *,
        plant_id: Optional[str] = None,
        action: Optional[str] = None,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        if not self.db:
            return []
        records = self.db.get_care_records(device_id)
        result = []
        for r in records:
            if plant_id and r.get("plantId") != plant_id:
                continue
            if action and r.get("action") != action:
                continue
            ts = self._parse_ts(r.get("timestamp", ""))
            if since and ts and ts < since:
                continue
            if until and ts and ts > until:
                continue
            result.append(r)
        if limit is not None:
            return result[:limit]
        return result

    def get_last_action(self, device_id: str, plant_id: str, action: str) -> Optional[str]:
        """返回该植物某动作最近一次养护的 ISO 时间戳"""
        records = self.get_care_records(device_id, plant_id=plant_id, action=action, limit=1)
        if not records:
            return None
        return records[0].get("timestamp")

    def get_last_actions_by_plant(self, device_id: str, action: str) -> Dict[str, str]:
        """返回每株植物该动作的最近时间 {plantId: timestamp}"""
        if not self.db:
            return {}
        result: Dict[str, str] = {}
        for r in self.db.get_care_records(device_id):
            if r.get("action") != action:
                continue
            pid = r.get("plantId", "")
            ts = r.get("timestamp", "")
            if pid and ts and (pid not in result or ts > result[pid]):
                result[pid] = ts
        return result

    async def add_care_record(
        self,
        device_id: str,
        record: Dict[str, Any],
        *,
        run_hooks: bool = True,
    ) -> Dict[str, Any]:
        """
        唯一写入入口。
        返回 {"record": {...}, "completedTasks": int}
        """
        if not self.db:
            return {"record": record, "completedTasks": 0}

        plant_id = record.get("plantId", "")
        action = record.get("action", "")
        if not record.get("timestamp"):
            record["timestamp"] = datetime.now().isoformat()

        self.db.ensure_device(device_id)
        saved = self.db.add_care_record(device_id, record)
        completed = 0

        if run_hooks:
            if action in _CALENDAR_COMPLETE_ACTIONS and self.calendar and plant_id:
                try:
                    completed = await self.calendar.auto_complete_due_occurrences(
                        device_id, plant_id, action
                    )
                except Exception as e:
                    print(f"[CareRecord] 自动完成日历任务失败 (非致命): {e}")

            if self.weather_impact:
                try:
                    self.weather_impact.invalidate_cache(device_id)
                except Exception as e:
                    print(f"[CareRecord] 天气缓存失效失败 (非致命): {e}")

        return {"record": saved, "completedTasks": completed}

    async def add_simple(
        self,
        device_id: str,
        plant_id: str,
        action: str,
        notes: Optional[str] = None,
        plant_name: Optional[str] = None,
        *,
        run_hooks: bool = True,
    ) -> Dict[str, Any]:
        record: Dict[str, Any] = {
            "plantId": plant_id,
            "action": action,
            "timestamp": datetime.now().isoformat(),
            "notes": notes or "",
        }
        if plant_name:
            record["plantName"] = plant_name
        return await self.add_care_record(device_id, record, run_hooks=run_hooks)
