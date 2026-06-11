"""P5 告警策略 + 提醒时间解析冒烟测试"""
import sys
import os
from datetime import datetime, timedelta
from uuid import uuid4

sys.path.insert(0, os.path.dirname(__file__))

from app_services.db_service import db_service
from app_services.alert_policy_service import AlertPolicyService, ALERT_POLICY
from app_services.care_record_service import CareRecordService
from app_services.reminder_schedule_parser import ReminderScheduleParser
from app_services.chat_post_processor import ChatPostProcessor


def test_reminder_parser():
    now = datetime(2026, 6, 8, 10, 0, 0)

    r5 = ReminderScheduleParser.parse("5分钟后提醒我给月季浇水", "", now=now)
    at5 = datetime.fromisoformat(r5["scheduledAt"])
    assert abs((at5 - now).total_seconds() - 300) < 2

    r_tom = ReminderScheduleParser.parse("明天早上8点提醒施肥", "", now=now)
    at_tom = datetime.fromisoformat(r_tom["scheduledAt"])
    assert at_tom.date() == (now + timedelta(days=1)).date()
    assert at_tom.hour == 8

    assert ReminderScheduleParser.is_short_term(r5["scheduledAt"], now=now)
    assert not ReminderScheduleParser.is_short_term(r_tom["scheduledAt"], now=now)


def test_alert_policy():
    did = f"test_p5_{uuid4().hex[:8]}"
    pid = "p5_plant"
    db_service.ensure_device(did)
    db_service.add_plant(did, {"id": pid, "name": "P5绿萝"})

    now = datetime.now()
    db_service.add_care_record(did, {
        "plantId": pid,
        "action": "water",
        "timestamp": now.isoformat(),
        "notes": "recent",
    })
    db_service.add_care_record(did, {
        "plantId": pid,
        "action": "water",
        "timestamp": (now - timedelta(hours=6)).isoformat(),
        "notes": "6h ago",
    })

    svc = AlertPolicyService(care_record_service=CareRecordService(db_service=db_service))
    alerts = svc.detect_alerts(did, [{"id": pid, "name": "P5绿萝"}])
    frequent = [a for a in alerts if a["type"] == "water_frequent"]
    assert len(frequent) >= 1, "12h 内浇 2 次应触发浇水过频预警"

    assert ALERT_POLICY["water_overdue_hours"] == 168


def test_post_processor_user_reminder():
    pp = ChatPostProcessor()
    plants = [{"id": "p1", "name": "月季"}]
    details = pp.extract_reminder_details(
        "好的，我会提醒你",
        "5分钟后提醒我给月季浇水",
        plants,
    )
    assert len(details) >= 1
    assert details[0]["action"] == "water"
    assert "scheduledAt" in details[0]
    at = datetime.fromisoformat(details[0]["scheduledAt"])
    assert (at - datetime.now()).total_seconds() < 360


def main():
    test_reminder_parser()
    test_alert_policy()
    test_post_processor_user_reminder()
    print("ALL P5 TESTS PASSED")


if __name__ == "__main__":
    main()
