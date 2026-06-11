from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List, Optional

from app_services.service_container import (
    memory_service, ltm_service, weather_service, care_record_service, care_task_service,
)
from app_services.plant_utils import (
    guess_category, calc_companion_days, calc_month_care_count, calc_streak_days,
)

router = APIRouter()


def _attach_task_categories(tasks: List[Dict[str, Any]], plant_by_id: Dict[str, Dict]) -> None:
    for t in tasks:
        pid = t.get("plantId", "")
        plant = plant_by_id.get(pid, {})
        t["plantCategory"] = plant.get("category") or guess_category(t.get("plantName", ""))


@router.get("/dashboard/{device_id}")
async def get_dashboard(device_id: str) -> Dict[str, Any]:
    """获取控制台聚合数据"""
    try:
        memory = await memory_service.get_memory(device_id)
        plants = memory.get("plants", [])
        care_records = care_record_service.get_care_records(device_id)
        plant_by_id = {p.get("id", ""): p for p in plants}

        task_groups = await care_task_service.get_dashboard_tasks(device_id)
        overdue_tasks = task_groups["overdue"]
        upcoming_tasks = task_groups["upcoming"]
        _attach_task_categories(overdue_tasks, plant_by_id)
        _attach_task_categories(upcoming_tasks, plant_by_id)

        user_profile = await ltm_service.get_user_profile(device_id)
        city = None
        for line in user_profile.split("\n"):
            if "位置:" in line or "位置：" in line:
                raw = line.split(":", 1)[-1].split("：", 1)[-1].strip().lstrip("- ")
                if raw and raw != "(待了解)" and len(raw) >= 2:
                    city = raw
                    break

        weather_data = None
        if city and weather_service.is_configured:
            try:
                weather_data = await weather_service.get_weather_for_plant(city)
            except Exception:
                pass

        action_counts = {"water": 0, "fertilize": 0, "repot": 0}
        plant_categories: Dict[str, int] = {}
        for p in plants:
            cat = p.get("category") or guess_category(p.get("name", ""))
            plant_categories[cat] = plant_categories.get(cat, 0) + 1

        for t in upcoming_tasks:
            action = t.get("action", "")
            if action in action_counts:
                action_counts[action] += 1

        return {
            "success": True,
            "data": {
                "summary": {
                    "totalPlants": len(plants),
                    "pendingTasks": len(overdue_tasks) + len(upcoming_tasks),
                    "overdueCount": len(overdue_tasks),
                    "upcomingCount": len(upcoming_tasks),
                    "monthCareCount": calc_month_care_count(care_records),
                    "streakDays": calc_streak_days(care_records),
                },
                "weather": weather_data,
                "city": city,
                "overdueTasks": overdue_tasks,
                "upcomingTasks": upcoming_tasks,
                "actionCounts": action_counts,
                "plantCategories": [
                    {"name": k, "count": v} for k, v in sorted(plant_categories.items())
                ],
                "plants": plants,
                "careRecords": care_records,
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/plants-library/{device_id}")
async def get_plants_library(
    device_id: str,
    category: Optional[str] = None,
    status: Optional[str] = None,
    tab: Optional[str] = None,
) -> Dict[str, Any]:
    """获取植物库数据（基于 memory 快照 + 筛选）"""
    try:
        memory = await memory_service.get_memory(device_id)
        plants = list(memory.get("plants", []))

        enriched = []
        for p in plants:
            pid = p.get("id", "")
            plant_records = care_record_service.get_care_records(device_id, plant_id=pid, limit=5)
            enriched.append({
                **p,
                "category": p.get("category") or guess_category(p.get("name", "")),
                "daysCount": p.get("daysCount") or calc_companion_days(p.get("addedAt") or ""),
                "recentRecords": plant_records[:5],
            })

        if tab == "plants":
            enriched = [p for p in enriched if p.get("category") != "设备"]
        elif tab == "devices":
            enriched = [p for p in enriched if p.get("category") == "设备"]

        if category:
            enriched = [p for p in enriched if p.get("category") == category]

        if status == "urgent":
            enriched = [p for p in enriched if p.get("needsWater")]
        elif status == "pending":
            enriched = [p for p in enriched if p.get("pendingTaskCount", 0) > 0]

        cats: Dict[str, int] = {}
        for p in enriched:
            c = p.get("category", "其他")
            cats[c] = cats.get(c, 0) + 1

        return {
            "success": True,
            "data": {
                "plants": enriched,
                "total": len(enriched),
                "categories": [{"name": k, "count": v} for k, v in sorted(cats.items())],
                "stats": {
                    "total": len(plants),
                    "plants": sum(1 for p in plants if (p.get("category") or guess_category(p.get("name", ""))) != "设备"),
                    "devices": sum(1 for p in plants if (p.get("category") or guess_category(p.get("name", ""))) == "设备"),
                    "needsWater": sum(1 for p in plants if p.get("needsWater")),
                },
            },
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
