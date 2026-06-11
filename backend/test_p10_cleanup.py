"""P10 技术债清理：工具函数统一 + 核心服务单元测试"""
import asyncio
import sys
import os
import warnings
from datetime import datetime, date
from uuid import uuid4

sys.path.insert(0, os.path.dirname(__file__))

from app_services.db_service import db_service
from app_services.memory_service import MemoryService
from app_services.calendar_event_service import CalendarEventService
from app_services.calendar_occurrence_service import CalendarOccurrenceService
from app_services.care_record_service import CareRecordService
from app_services.care_task_service import CareTaskService
from app_services.plant_health_service import PlantHealthService
from app_services.care_calendar_service import CareCalendarService
from app_services.plant_utils import parse_datetime, is_watered_on_or_after, guess_category
from config import DATA_DIR


def test_plant_utils_datetime():
    assert parse_datetime("2026-06-08 10:00:00").hour == 10
    assert parse_datetime("2026-06-08T10:00:00").day == 8
    assert is_watered_on_or_after("2026-06-08T12:00:00", date(2026, 6, 8))
    assert not is_watered_on_or_after("2026-06-07T12:00:00", date(2026, 6, 8))
    assert guess_category("绿萝") == "天南星科"


def test_expand_occurrences_monthly():
    evt = {
        "eventTime": "2026-01-15T09:00:00",
        "repeatType": "monthly",
        "repeatInterval": 1,
        "repeatEndDate": "2026-06-15",
    }
    occs = CalendarOccurrenceService.expand_occurrences(
        evt, datetime(2026, 1, 1), datetime(2026, 6, 30, 23, 59, 59),
    )
    assert len(occs) == 6
    assert occs[1].month == 2 and occs[1].day == 15


async def test_resolve_tasks_water_deduction():
    did = f"test_p10_{uuid4().hex[:8]}"
    pid = "plant_p10"
    db_service.ensure_device(did)
    db_service.add_plant(did, {"id": pid, "name": "P10绿萝"})

    cal = CalendarEventService(base_dir=DATA_DIR, db_service=db_service)
    crs = CareRecordService(db_service=db_service, calendar_event_service=cal)
    tasks = CareTaskService(calendar_event_service=cal, care_record_service=crs)

    now = datetime.now()
    await cal.create_event(did, {
        "title": "浇水", "eventTime": now.replace(hour=9, minute=0, second=0).strftime("%Y-%m-%dT%H:%M:%S"),
        "repeatType": "none", "plantId": pid, "plantName": "P10绿萝", "action": "water",
    })
    before = await tasks.get_due_today_tasks(did)
    assert any(t.get("plantId") == pid for t in before["overdue"] + before["today"])

    await crs.add_care_record(
        did, {"plantId": pid, "action": "water", "timestamp": now.isoformat()}, run_hooks=False,
    )
    after = await tasks.get_due_today_tasks(did)
    assert not any(t.get("plantId") == pid and t.get("action") == "water" for t in after["overdue"] + after["today"])


async def test_effective_health_default_80():
    did = f"test_p10_h_{uuid4().hex[:8]}"
    pid = "plant_p10_h"
    db_service.ensure_device(did)
    db_service.add_plant(did, {"id": pid, "name": "无分植物"})

    mem = MemoryService(data_dir=DATA_DIR, db_service=db_service)
    phs = PlantHealthService(memory_service=mem)
    eh = await phs.get_effective_health(did, pid)
    assert eh["healthScore"] == 80
    assert eh["healthSource"] in ("default", "plant")


def test_care_calendar_no_reminders_param():
    svc = CareCalendarService(base_dir=DATA_DIR)
    cal = svc.generate_monthly_calendar(
        care_records=[], plants=[], scheduled_occurrences=[], year=2026, month=6,
    )
    assert "days" in cal
    assert cal["overview"]["total_scheduled"] == 0


def test_reminders_deprecated():
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        db_service.get_reminders("nonexistent_device_p10")
        assert any(issubclass(x.category, DeprecationWarning) for x in w)


async def main():
    test_plant_utils_datetime()
    test_expand_occurrences_monthly()
    await test_resolve_tasks_water_deduction()
    await test_effective_health_default_80()
    test_care_calendar_no_reminders_param()
    test_reminders_deprecated()
    print("ALL P10 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
