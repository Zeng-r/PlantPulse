"""天气推送：消息元数据展平 + 忽略后不再推送"""
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta
from uuid import uuid4

sys.path.insert(0, os.path.dirname(__file__))

from app_services.db_service import db_service
from app_services.memory_service import MemoryService
from app_services.weather_care_impact_service import WeatherCareImpactService
from config import DATA_DIR


async def test_message_weather_impact_flattened():
    did = f"test_wi_{uuid4().hex[:8]}"
    db_service.ensure_device(did)
    session = db_service.create_session(did, {"title": "测试"})
    sid = session["id"]
    push_meta = {
        "weatherImpact": {
            "title": "天气变化提醒",
            "level": "moderate",
            "content": "小雨，建议减少浇水",
            "hasScheduleChange": True,
            "impactId": "wimpact_test123",
        }
    }
    db_service.add_message(sid, {
        "role": "assistant",
        "content": "小雨，建议减少浇水",
        "metadata": push_meta,
        "timestamp": datetime.now().isoformat(),
    })
    loaded = db_service.get_session_with_messages(did, sid)
    msg = loaded["messages"][0]
    assert "weatherImpact" in msg, f"weatherImpact 应展平到消息顶层，实际 keys={list(msg.keys())}"
    assert msg["weatherImpact"]["hasScheduleChange"] is True
    print("PASS: weatherImpact metadata flattened")


async def test_push_suppressed_after_dismiss():
    did = f"test_wi_{uuid4().hex[:8]}"
    svc = WeatherCareImpactService(base_dir=os.path.join(DATA_DIR, "memory"))
    cache_path = svc._cache_path(did)
    os.makedirs(os.path.dirname(cache_path), exist_ok=True)
    dismissed_until = (datetime.now() + timedelta(hours=4)).isoformat()
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump({
            "impactLevel": "moderate",
            "pushDismissedUntil": dismissed_until,
            "scheduleAdjustments": [],
            "plantImpacts": [{"plantName": "测试"}],
            "weatherSnapshot": {"text": "小雨", "temp": "26", "humidity": "90"},
            "evaluatedAt": datetime.now().isoformat(),
        }, f)
    impact = svc._load_cache(did)
    result = await svc.generate_push_message(did, impact)
    assert result is None, "忽略后不应再生成推送消息"
    print("PASS: push suppressed after dismiss")


async def main():
    await test_message_weather_impact_flattened()
    await test_push_suppressed_after_dismiss()
    print("ALL WEATHER PUSH TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
