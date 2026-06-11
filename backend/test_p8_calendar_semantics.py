"""P8 月历 actualCare / scheduledCare 分层冒烟测试"""
import asyncio
import sys
import os
from datetime import datetime
from uuid import uuid4

sys.path.insert(0, os.path.dirname(__file__))

from app_services.care_calendar_service import CareCalendarService
from config import DATA_DIR


def main():
    svc = CareCalendarService(base_dir=DATA_DIR)
    year, month = 2026, 6

    care_records = [{
        "plantId": "p1",
        "action": "water",
        "timestamp": "2026-06-08T10:00:00",
        "notes": "test",
    }]
    plants = [{"id": "p1", "name": "绿萝"}]
    occurrences = [{
        "eventId": "e1",
        "plantId": "p1",
        "plantName": "绿萝",
        "action": "water",
        "scheduledAt": "2026-06-09T09:00:00",
        "status": "pending",
    }]

    cal = svc.generate_monthly_calendar(
        care_records, plants, scheduled_occurrences=occurrences, year=year, month=month,
    )
    day8 = cal["days"]["2026-06-08"]
    day9 = cal["days"]["2026-06-09"]

    assert len(day8["actualCare"]) == 1
    assert day8["careCount"] == 1
    assert len(day9["scheduledCare"]) == 1
    assert day9["scheduledCount"] == 1
    assert cal["overview"]["total_actual_care"] == 1
    assert cal["overview"]["total_scheduled"] == 1
    assert day8["records"] == day8["actualCare"]

    print("ALL P8 TESTS PASSED")


if __name__ == "__main__":
    main()
