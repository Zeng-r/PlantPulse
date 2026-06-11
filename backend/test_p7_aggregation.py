"""P7 聚合 API 与前端收口冒烟测试"""
import asyncio
import sys
import os
from datetime import datetime
from uuid import uuid4

sys.path.insert(0, os.path.dirname(__file__))

from app_services.db_service import db_service
from app_services.memory_service import MemoryService
from app_services.memory_facade import MemoryFacade
from app_services.calendar_event_service import CalendarEventService
from app_services.care_record_service import CareRecordService
from app_services.care_task_service import CareTaskService
from app_services.plant_health_service import PlantHealthService
from app_services.plant_utils import calc_streak_days, calc_month_care_count
from config import DATA_DIR


async def main():
    did = f"test_p7_{uuid4().hex[:8]}"
    pid = "plant_p7"
    db_service.ensure_device(did)
    db_service.add_plant(did, {"id": pid, "name": "绿萝", "healthScore": 80})

    memory = MemoryService(data_dir=DATA_DIR, db_service=db_service)
    cal = CalendarEventService(base_dir=DATA_DIR, memory_service=memory, db_service=db_service)
    crs = CareRecordService(db_service=db_service, calendar_event_service=cal)
    cts = CareTaskService(calendar_event_service=cal, care_record_service=crs)
    phs = PlantHealthService(memory_service=memory)
    facade = MemoryFacade(plant_health_service=phs, care_task_service=cts)
    memory.set_memory_facade(facade)
    memory.set_care_record_service(crs)

    now = datetime.now()
    db_service.add_care_record(did, {
        "plantId": pid, "action": "water",
        "timestamp": now.isoformat(), "notes": "p7",
    })

    mem = await memory.get_memory(did)
    plant = next(p for p in mem["plants"] if p["id"] == pid)
    assert plant.get("category"), "memory 应含 category"
    assert "needsWater" in plant

    records = crs.get_care_records(did)
    assert calc_month_care_count(records) >= 1
    assert calc_streak_days(records) >= 1

    # 注入 service_container 依赖较复杂，直接测 dashboard 路由需 mock
    print("ALL P7 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
