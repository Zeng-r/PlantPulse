"""P3 待办/浇水状态统一冒烟测试"""
import asyncio
import sys
import os
from datetime import datetime
from uuid import uuid4

sys.path.insert(0, os.path.dirname(__file__))

from app_services.db_service import db_service
from app_services.memory_service import MemoryService
from app_services.calendar_event_service import CalendarEventService
from app_services.care_record_service import CareRecordService
from app_services.care_task_service import CareTaskService
from config import DATA_DIR


async def main():
    did = f"test_p3_device_{uuid4().hex[:8]}"
    pid = "plant_p3_test"
    db_service.ensure_device(did)
    db_service.add_plant(did, {"id": pid, "name": "P3测试绿萝"})

    memory = MemoryService(data_dir=DATA_DIR, db_service=db_service)
    calendar = CalendarEventService(base_dir=DATA_DIR, memory_service=memory, db_service=db_service)
    crs = CareRecordService(db_service=db_service, calendar_event_service=calendar)
    tasks = CareTaskService(calendar_event_service=calendar, care_record_service=crs)
    calendar.care_task_service = tasks

    now = datetime.now()
    today_event_time = now.replace(hour=9, minute=0, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M:%S")

    await calendar.create_event(did, {
        "title": "今日浇水",
        "eventTime": today_event_time,
        "repeatType": "none",
        "plantId": pid,
        "plantName": "P3测试绿萝",
        "action": "water",
        "priority": "medium",
    })

    pending_before = await tasks.get_due_today_tasks(did)
    water_before = [
        t for t in pending_before["overdue"] + pending_before["today"]
        if t.get("plantId") == pid and t.get("action") == "water"
    ]
    assert len(water_before) >= 1, "浇水待办应在记录前出现"

    status_before = await tasks.get_plant_task_status(did, pid)
    assert status_before["needsWater"] is True
    assert status_before["pendingTaskCount"] >= 1

    # 仅写养护记录、不触发日历完成钩子，验证浇水抵扣逻辑
    await crs.add_care_record(
        did,
        {"plantId": pid, "action": "water", "timestamp": now.isoformat(), "notes": "P3 deduct test"},
        run_hooks=False,
    )

    pending_after = await tasks.get_due_today_tasks(did)
    water_after = [
        t for t in pending_after["overdue"] + pending_after["today"]
        if t.get("plantId") == pid and t.get("action") == "water"
    ]
    assert len(water_after) == 0, "今日浇过水后浇水待办应被抵扣"

    status_after = await tasks.get_plant_task_status(did, pid)
    assert status_after["needsWater"] is False
    assert status_after["lastWatered"] is not None

    dashboard = await tasks.get_dashboard_tasks(did)
    dash_water = [
        t for t in dashboard["overdue"] + dashboard["upcoming"]
        if t.get("plantId") == pid and t.get("action") == "water"
    ]
    assert len(dash_water) == 0, "控制台也不应再显示该浇水待办"

    # calendar.get_pending_tasks 应委托 CareTaskService
    via_calendar = await calendar.get_pending_tasks(did)
    cal_water = [
        t for t in via_calendar["overdue"] + via_calendar["today"]
        if t.get("plantId") == pid and t.get("action") == "water"
    ]
    assert len(cal_water) == 0

    print("ALL P3 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
