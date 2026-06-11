"""P4 健康分统一冒烟测试"""
import asyncio
import sys
import os
from datetime import datetime
from uuid import uuid4

sys.path.insert(0, os.path.dirname(__file__))

from app_services.db_service import db_service
from app_services.memory_service import MemoryService
from app_services.plant_health_service import PlantHealthService
from config import DATA_DIR


async def main():
    did = f"test_p4_device_{uuid4().hex[:8]}"
    pid = "plant_p4_test"
    db_service.ensure_device(did)
    db_service.add_plant(did, {
        "id": pid,
        "name": "P4测试绿萝",
        "healthScore": 65,
        "healthStatus": "warning",
    })

    memory = MemoryService(data_dir=DATA_DIR, db_service=db_service)
    phs = PlantHealthService(memory_service=memory)
    memory.set_plant_health_service(phs)

    # 主表 65 分
    from_table = await phs.get_effective_health(did, pid)
    assert from_table["healthScore"] == 65
    assert from_table["healthSource"] == "plant"

    # 相册 92 分应优先
    entry = await memory.add_album_entry(did, pid, {
        "photo": "data:image/jpeg;base64,test",
        "timestamp": datetime.now().isoformat(),
        "healthScore": 92,
        "healthStatus": "healthy",
    })
    assert entry.get("id")

    from_album = await phs.get_effective_health(did, pid)
    assert from_album["healthScore"] == 92
    assert from_album["healthSource"] == "album"

    mem = await memory.get_memory(did)
    plant_in_mem = next(p for p in mem["plants"] if p["id"] == pid)
    assert plant_in_mem["healthScore"] == 92
    assert plant_in_mem["healthStatus"] == "healthy"
    assert plant_in_mem["healthSource"] == "album"
    assert plant_in_mem.get("effectiveHealth", {}).get("healthScore") == 92

    print("ALL P4 TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
