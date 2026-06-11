from fastapi import APIRouter, HTTPException
from typing import Dict, Any

from app_services.service_container import (
    weather_care_impact_service,
    memory_service,
    scheduler,
)
from models.schemas import ScheduleAdjustRequest, ScheduleDismissRequest
import app_services.service_container as _sc_mod

router = APIRouter()


@router.get("/weather-impact/{device_id}")
async def get_weather_impact(device_id: str) -> Dict[str, Any]:
    try:
        result = await weather_care_impact_service.evaluate_impact(device_id)
        return {"success": True, **result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/weather-impact/{device_id}/refresh")
async def refresh_weather_impact(device_id: str) -> Dict[str, Any]:
    try:
        result = await weather_care_impact_service.evaluate_impact(device_id, force_refresh=True)
        return {"success": True, **result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/weather-impact/{device_id}/adjust-schedule")
async def adjust_schedule(device_id: str, req: ScheduleAdjustRequest) -> Dict[str, Any]:
    try:
        ok = await weather_care_impact_service.execute_schedule_adjustment(
            device_id, req.eventId, req.newTime
        )
        if not ok:
            raise HTTPException(status_code=400, detail="日程调整失败")
        return {"success": True, "message": "日程已调整"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/weather-impact/{device_id}/dismiss-adjustment")
async def dismiss_adjustment(device_id: str, req: ScheduleDismissRequest) -> Dict[str, Any]:
    cache = weather_care_impact_service._load_cache(device_id)
    adjustments = cache.get("scheduleAdjustments", [])
    cache["scheduleAdjustments"] = [
        a for a in adjustments if a.get("eventId") != req.eventId
    ]
    weather_care_impact_service._save_cache(device_id, cache)
    return {"success": True, "message": "已忽略调整建议"}


@router.post("/weather-impact/{device_id}/dismiss-push")
async def dismiss_push(device_id: str) -> Dict[str, Any]:
    """忽略当前天气养护推送，冷却期内不再主动推送到对话"""
    weather_care_impact_service.dismiss_push(device_id)
    return {"success": True, "message": "已忽略，4小时内不再推送类似提醒"}


@router.post("/weather-impact/{device_id}/push")
async def trigger_push(device_id: str) -> Dict[str, Any]:
    try:
        impact = await weather_care_impact_service.evaluate_impact(device_id, force_refresh=True)
        pushed = await weather_care_impact_service.push_to_conversation(device_id, impact)
        return {"success": True, "pushed": pushed}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/weather-impact-config")
async def get_impact_config() -> Dict[str, Any]:
    hours = _sc_mod.weather_impact_interval_hours
    return {"success": True, "intervalHours": hours}


@router.put("/weather-impact-config")
async def set_impact_config(data: Dict[str, Any]) -> Dict[str, Any]:
    hours = data.get("intervalHours")
    if hours not in [1, 2, 3, 4, 6, 8, 12]:
        raise HTTPException(status_code=400, detail="仅支持1/2/3/4/6/8/12小时间隔")
    _sc_mod.weather_impact_interval_hours = hours
    sched = _sc_mod.scheduler
    if sched:
        try:
            sched.reschedule_job(
                "weather_care_impact",
                trigger="interval",
                hours=hours,
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"定时任务调整失败: {e}")
    return {"success": True, "intervalHours": hours}
