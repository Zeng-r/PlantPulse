"""P6 Memory 聚合边界冒烟测试"""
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
from config import DATA_DIR


async def main():
    did = f"test_p6_{uuid4().hex[:8]}"
    pid = "plant_p6"
    db_service.ensure_device(did)
    db_service.add_plant(did, {"id": pid, "name": "P6绿萝", "healthScore": 80})

    memory = MemoryService(data_dir=DATA_DIR, db_service=db_service)
    cal = CalendarEventService(base_dir=DATA_DIR, memory_service=memory, db_service=db_service)
    crs = CareRecordService(db_service=db_service, calendar_event_service=cal)
    cts = CareTaskService(calendar_event_service=cal, care_record_service=crs)
    phs = PlantHealthService(memory_service=memory)
    facade = MemoryFacade(plant_health_service=phs, care_task_service=cts)

    memory.set_care_record_service(crs)
    memory.set_plant_health_service(phs)
    memory.set_memory_facade(facade)

    now = datetime.now()
    await cal.create_event(did, {
        "title": "今日浇水",
        "eventTime": now.replace(hour=9, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%S"),
        "repeatType": "none",
        "plantId": pid,
        "plantName": "P6绿萝",
        "action": "water",
    })

    mem1 = await memory.get_memory(did)
    assert mem1["schemaVersion"] == 3
    p1 = next(p for p in mem1["plants"] if p["id"] == pid)
    assert p1.get("needsWater") is True
    assert p1.get("pendingTaskCount", 0) >= 1
    assert "healthScore" in p1

    await crs.add_care_record(
        did,
        {"plantId": pid, "action": "water", "timestamp": now.isoformat()},
        run_hooks=False,
    )
    mem2 = await memory.get_memory(did)
    p2 = next(p for p in mem2["plants"] if p["id"] == pid)
    assert p2.get("needsWater") is False
    assert p2.get("lastWatered") is not None

    push = [{"type": "test", "message": "hello", "timestamp": now.isoformat(), "read": False}]
    await memory.update_memory(did, {"activePushes": push})
    mem3 = await memory.get_memory(did)
    assert len(mem3.get("activePushes", [])) == 1

    plan = {"plantId": pid, "plantName": "P6绿萝", "waterEveryDays": 7}
    await memory.update_memory(did, {"_pendingCarePlan": plan, "_awaitingCalendarConfirm": True})
    mem4 = await memory.get_memory(did)
    assert mem4.get("_pendingCarePlan", {}).get("plantId") == pid
    assert mem4.get("_awaitingCalendarConfirm") is True

    print("ALL P6 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
