"""
Memory 聚合 Facade — P6
在 get_memory 快照上组装健康分、待办、浇水状态等派生字段。
"""
from datetime import datetime
from typing import Dict, Any, List, Optional

from app_services.plant_utils import guess_category, calc_companion_days


class MemoryFacade:
    SCHEMA_VERSION = 3

    WORKFLOW_KEYS = (
        "_pendingCarePlan",
        "_pendingPlanPlantId",
        "_awaitingCalendarConfirm",
        "_awaitingPlanConfirmation",
    )

    DERIVED_PLANT_FIELDS = frozenset({
        "needsWater", "pendingTaskCount", "lastWatered",
        "effectiveHealth", "healthSource", "healthAnalyzedAt",
    })

    WRITABLE_TOP_LEVEL = frozenset({
        "plants", "preferences", "currentSessionId",
        "activePushes", "indoorEnvironment",
        *WORKFLOW_KEYS,
    })

    IGNORED_TOP_LEVEL = frozenset({
        "schemaVersion", "careRecords", "sessions", "conversationHistory",
        "healthSnapshots", "createdAt", "updatedAt",
    })

    def __init__(self, plant_health_service=None, care_task_service=None):
        self.plant_health = plant_health_service
        self.care_tasks = care_task_service

    async def enrich_plants(self, device_id: str, plants: List[Dict[str, Any]]) -> None:
        if self.plant_health:
            await self.plant_health.enrich_plants(device_id, plants)
        if not self.care_tasks:
            return
        for p in plants:
            pid = p.get("id", "")
            if not pid:
                continue
            status = await self.care_tasks.get_plant_task_status(device_id, pid)
            p["lastWatered"] = status.get("lastWatered")
            p["needsWater"] = status.get("needsWater", False)
            p["pendingTaskCount"] = status.get("pendingTaskCount", 0)
            p["category"] = guess_category(p.get("name", ""))
            p["daysCount"] = calc_companion_days(p.get("addedAt") or p.get("created_at", ""))

    @classmethod
    def apply_workflow_fields(cls, snapshot: Dict[str, Any], prefs: Dict[str, Any]) -> None:
        workflow = (prefs.get("preferences") or {}).get("chatWorkflow") or {}
        for key in cls.WORKFLOW_KEYS:
            if key in workflow:
                snapshot[key] = workflow[key]

    @classmethod
    def extract_workflow_patch(cls, memory_data: Dict[str, Any]) -> Dict[str, Any]:
        return {k: memory_data[k] for k in cls.WORKFLOW_KEYS if k in memory_data}

    @classmethod
    def strip_derived_plant_fields(cls, plant: Dict[str, Any]) -> Dict[str, Any]:
        return {k: v for k, v in plant.items() if k not in cls.DERIVED_PLANT_FIELDS}

    @classmethod
    def warn_unknown_fields(cls, memory_data: Dict[str, Any]) -> None:
        allowed = cls.WRITABLE_TOP_LEVEL | cls.IGNORED_TOP_LEVEL
        unknown = set(memory_data.keys()) - allowed
        if unknown:
            print(f"[MemoryFacade] update_memory ignored unknown top-level keys: {sorted(unknown)}")
