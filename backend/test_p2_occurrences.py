"""P2 日历展开单一实现冒烟测试"""
import asyncio
import sys
import os
from datetime import datetime

sys.path.insert(0, os.path.dirname(__file__))

from app_services.db_service import db_service
from app_services.memory_service import MemoryService
from app_services.calendar_event_service import CalendarEventService
from app_services.calendar_occurrence_service import CalendarOccurrenceService
from config import DATA_DIR


async def main():
    did = "test_p2_device"
    db_service.ensure_device(did)

    memory = MemoryService(data_dir=DATA_DIR, db_service=db_service)
    calendar = CalendarEventService(base_dir=DATA_DIR, memory_service=memory, db_service=db_service)

    evt = await calendar.create_event(did, {
        "title": "月度浇水",
        "eventTime": "2026-01-15T09:00:00",
        "repeatType": "monthly",
        "repeatInterval": 1,
        "repeatEndDate": "2026-06-15",
        "plantId": "p1",
        "plantName": "绿萝",
        "action": "water",
        "priority": "medium",
    })

    range_start = datetime(2026, 1, 1)
    range_end = datetime(2026, 6, 30, 23, 59, 59)
    occs = CalendarOccurrenceService.expand_occurrences(evt, range_start, range_end)
    assert len(occs) == 6, f"monthly should yield 6 occurrences, got {len(occs)}"
    assert occs[1].month == 2 and occs[1].day == 15

    api_occs = await calendar.get_occurrences(did, range_start, range_end, include_completed=True)
    assert len(api_occs) == 6
    assert all(o.get("occurrenceKey") for o in api_occs)

    await calendar.complete_occurrence(did, evt["id"], "2026-03-15T09:00")
    pending = await calendar.get_occurrences(
        did, range_start, range_end, include_completed=False,
    )
    assert len(pending) == 5

    pending_tasks = await calendar.get_pending_tasks(did)
    assert "overdue" in pending_tasks and "today" in pending_tasks

    print("ALL P2 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
