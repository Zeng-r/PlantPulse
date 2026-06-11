"""
养护记录查询服务（按月/范围聚合）
写入已统一至 CareRecordService；本模块仅负责读取与统计。
"""

import os
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict


class MonthlyStorageService:
    """养护记录读取与统计（DB-backed，经 CareRecordService）"""

    def __init__(self, base_dir: str = None, db_service=None):
        self.base_dir = base_dir or "data/memory"
        self.db = db_service
        self._care_record_service = None

    def set_care_record_service(self, service):
        self._care_record_service = service

    def _get_records(self, device_id: str) -> List[Dict[str, Any]]:
        if self._care_record_service:
            return self._care_record_service.get_care_records(device_id)
        if self.db:
            return self.db.get_care_records(device_id)
        return []

    async def add_care_record_legacy(self, device_id: str, record: Dict[str, Any]) -> str:
        """仅 JSON 兼容路径；SQLite 模式请使用 CareRecordService"""
        if self._care_record_service:
            await self._care_record_service.add_care_record(device_id, record, run_hooks=False)
        elif self.db:
            self.db.add_care_record(device_id, record)
        return "db"

    # ==================== 读取记录 ====================

    async def get_records_for_month(
        self,
        device_id: str,
        year: int,
        month: int,
    ) -> List[Dict[str, Any]]:
        start = datetime(year, month, 1)
        if month == 12:
            end = datetime(year + 1, 1, 1)
        else:
            end = datetime(year, month + 1, 1)
        return await self.get_records_for_range(device_id, start, end)

    async def get_records_for_range(
        self,
        device_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> List[Dict[str, Any]]:
        if self._care_record_service:
            return self._care_record_service.get_care_records(
                device_id, since=start_date, until=end_date
            )
        records = self._get_records(device_id)
        result = []
        for r in records:
            ts = r.get("timestamp", "")
            if not ts:
                continue
            try:
                rt = datetime.fromisoformat(ts.replace(" ", "T", 1) if " " in ts and "T" not in ts else ts)
                if start_date <= rt <= end_date:
                    result.append(r)
            except ValueError:
                continue
        return result

    async def get_recent_records(
        self,
        device_id: str,
        days: int = 30,
    ) -> List[Dict[str, Any]]:
        now = datetime.now()
        start = now - timedelta(days=days)
        return await self.get_records_for_range(device_id, start, now)

    async def get_all_records(self, device_id: str) -> List[Dict[str, Any]]:
        return self._get_records(device_id)

    async def get_records_by_plant(
        self,
        device_id: str,
        plant_id: str,
        days: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        if self._care_record_service:
            if days:
                since = datetime.now() - timedelta(days=days)
                return self._care_record_service.get_care_records(
                    device_id, plant_id=plant_id, since=since
                )
            return self._care_record_service.get_care_records(device_id, plant_id=plant_id)
        records = await self.get_recent_records(device_id, days) if days else await self.get_all_records(device_id)
        return [r for r in records if r.get("plantId") == plant_id]

    async def get_records_by_action(
        self,
        device_id: str,
        action: str,
        days: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        if self._care_record_service:
            if days:
                since = datetime.now() - timedelta(days=days)
                return self._care_record_service.get_care_records(
                    device_id, action=action, since=since
                )
            return self._care_record_service.get_care_records(device_id, action=action)
        records = await self.get_recent_records(device_id, days) if days else await self.get_all_records(device_id)
        return [r for r in records if r.get("action") == action]

    # ==================== 统计 ====================

    async def get_monthly_stats(
        self,
        device_id: str,
        year: int,
        month: int,
    ) -> Dict[str, Any]:
        records = await self.get_records_for_month(device_id, year, month)
        action_counts = defaultdict(int)
        plant_counts = defaultdict(int)
        for r in records:
            action_counts[r.get("action", "unknown")] += 1
            plant_counts[r.get("plantId", "unknown")] += 1
        return {
            "year": year,
            "month": month,
            "total_records": len(records),
            "by_action": dict(action_counts),
            "by_plant": dict(plant_counts),
        }

    # ==================== 数据迁移 ====================

    async def migrate_from_single_file(
        self,
        device_id: str,
        care_records: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """从旧数据迁移到 DB（去重插入，不触发钩子）"""
        if not self.db and not self._care_record_service:
            return {"status": "skipped", "total_records": 0}
        existing = {
            f"{r.get('plantId', '')}_{r.get('action', '')}_{r.get('timestamp', '')}"
            for r in self._get_records(device_id)
        }
        count = 0
        for r in care_records:
            key = f"{r.get('plantId', '')}_{r.get('action', '')}_{r.get('timestamp', '')}"
            if key not in existing:
                if self._care_record_service:
                    await self._care_record_service.add_care_record(device_id, r, run_hooks=False)
                else:
                    self.db.add_care_record(device_id, r)
                existing.add(key)
                count += 1
        return {"status": "migrated", "total_records": count}

    # ==================== 级联清理 ====================

    async def delete_plant_records(self, device_id: str, plant_id: str) -> int:
        if self.db:
            return self.db.delete_care_records_by_plant(device_id, plant_id)
        return 0

    # ==================== 存储信息 ====================

    async def get_storage_info(self, device_id: str) -> Dict[str, Any]:
        records = self._get_records(device_id)
        return {
            "total_records": len(records),
            "storage": "sqlite",
        }
