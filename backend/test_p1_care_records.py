"""P1 养护记录单一读写冒烟测试"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from app_services.db_service import db_service
from app_services.memory_service import MemoryService
from app_services.calendar_event_service import CalendarEventService
from app_services.care_record_service import CareRecordService
from config import DATA_DIR


async def main():
    did = "test_p1_device"
    pid = "plant_p1_test"
    db_service.ensure_device(did)
    db_service.add_plant(did, {"id": pid, "name": "测试绿萝"})

    memory = MemoryService(data_dir=DATA_DIR, db_service=db_service)
    calendar = CalendarEventService(base_dir=DATA_DIR, memory_service=memory, db_service=db_service)
    crs = CareRecordService(db_service=db_service, calendar_event_service=calendar)
    memory.set_care_record_service(crs)

    await memory.add_care_record(did, pid, "water", "P1 test water")
    last = crs.get_last_action(did, pid, "water")
    assert last is not None, "get_last_action should return timestamp"

    via_memory = crs.get_care_records(did, plant_id=pid, action="water")
    assert len(via_memory) >= 1
    assert via_memory[0].get("plantId") == pid

    mem = await memory.get_memory(did)
    assert len(mem.get("careRecords", [])) >= 1
    assert all("plantId" in r for r in mem["careRecords"])

    print("ALL P1 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
