"""P9 天气缓存失效钩子 + 默认值规范冒烟测试"""
import asyncio
import json
import os
import sys
import tempfile
from datetime import datetime
from uuid import uuid4

sys.path.insert(0, os.path.dirname(__file__))

from app_services.memory_service import MemoryService
from app_services.calendar_event_service import CalendarEventService
from app_services.weather_care_impact_service import WeatherCareImpactService
from app_services.plant_utils import calc_companion_days
from app_services.db_service import db_service
from config import DATA_DIR


class _TrackingWeatherImpact(WeatherCareImpactService):
    def __init__(self, base_dir: str):
        super().__init__(base_dir=base_dir)
        self.invalidated: list[str] = []

    def invalidate_cache(self, device_id: str):
        self.invalidated.append(device_id)
        super().invalidate_cache(device_id)


async def test_normalize_defaults():
    plant = {"id": "p1", "name": "测试"}
    MemoryService._normalize_plant(plant)
    assert plant["healthScore"] == 80
    assert plant["healthStatus"] == "healthy"
    assert plant["waterEveryDays"] == 7
    assert plant["fertilizeEveryDays"] == 30


def test_companion_days_min_one():
    today = datetime.now().strftime("%Y-%m-%dT12:00:00")
    assert calc_companion_days(today) == 1
    assert calc_companion_days("") == 1


async def test_calendar_create_invalidates_cache():
    tmp = tempfile.mkdtemp()
    did = f"test_p9_{uuid4().hex[:8]}"
    os.makedirs(os.path.join(tmp, did), exist_ok=True)
    cache_path = os.path.join(tmp, did, "weather_impact_cache.json")
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump({"evaluatedAt": datetime.now().isoformat()}, f)

    weather = _TrackingWeatherImpact(base_dir=tmp)
    cal = CalendarEventService(base_dir=DATA_DIR, db_service=db_service, weather_care_impact_service=weather)
    db_service.ensure_device(did)

    assert os.path.exists(cache_path)
    await cal.create_event(did, {
        "title": "浇水", "eventTime": "2026-06-10T09:00:00",
        "plantId": "p1", "plantName": "绿萝", "action": "water",
    })
    assert did in weather.invalidated
    assert not os.path.exists(cache_path)


async def test_sync_health_invalidates():
    tmp = tempfile.mkdtemp()
    did = f"test_p9_health_{uuid4().hex[:8]}"
    os.makedirs(os.path.join(tmp, did), exist_ok=True)
    cache_path = os.path.join(tmp, did, "weather_impact_cache.json")
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump({"evaluatedAt": datetime.now().isoformat()}, f)

    weather = _TrackingWeatherImpact(base_dir=tmp)
    mem = MemoryService(data_dir=DATA_DIR, db_service=db_service)
    mem.set_weather_care_impact_service(weather)
    db_service.ensure_device(did)
    db_service.add_plant(did, {"id": "p1", "name": "绿萝"})

    await mem.sync_plant_health_score(did, "p1", 75, "warning")
    assert did in weather.invalidated
    assert not os.path.exists(cache_path)


async def main():
    await test_normalize_defaults()
    test_companion_days_min_one()
    await test_calendar_create_invalidates_cache()
    await test_sync_health_invalidates()
    print("ALL P9 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
