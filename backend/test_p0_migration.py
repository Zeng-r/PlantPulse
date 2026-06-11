"""P0 migration smoke test — run: python test_p0_migration.py"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from app_services.db_service import db_service
from app_services.memory_service import MemoryService
from config import DATA_DIR


def test_schema():
    cols = {r[1] for r in db_service._conn.execute("PRAGMA table_info(plants)").fetchall()}
    assert "health_status" in cols, f"plants cols: {cols}"
    assert "health_updated_at" in cols
    tables = [r[0] for r in db_service._conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'"
    ).fetchall()]
    assert "health_snapshots" in tables
    pref_cols = {r[1] for r in db_service._conn.execute(
        "PRAGMA table_info(device_preferences)"
    ).fetchall()}
    assert "active_pushes" in pref_cols
    print("schema OK")


async def test_persistence():
    ms = MemoryService(data_dir=DATA_DIR, db_service=db_service)
    did = "test_p0_device"
    db_service.ensure_device(did)

    await ms.set_indoor_environment_stored(did, {
        "temperature": 22, "humidity": 55, "lightLevel": "medium", "source": "manual",
    })
    await ms.append_active_push(did, {
        "type": "test", "message": "hello",
        "timestamp": "2026-06-08T12:00:00", "read": False,
    })
    mem = await ms.get_memory(did)
    assert mem["indoorEnvironment"].get("temperature") == 22
    assert len(mem["activePushes"]) >= 1

    await ms.add_health_snapshot(did, {
        "plantId": "p1", "healthScore": 65, "healthStatus": "warning",
        "source": "health_check", "issues": ["黄叶"], "suggestions": ["少浇水"],
    })
    hist = await ms.get_health_snapshots(did, "p1")
    assert len(hist) >= 1 and hist[-1]["healthScore"] == 65
    mem2 = await ms.get_memory(did)
    assert "p1" in mem2.get("healthSnapshots", {})
    print("persistence OK")


if __name__ == "__main__":
    test_schema()
    asyncio.run(test_persistence())
    print("ALL P0 TESTS PASSED")
