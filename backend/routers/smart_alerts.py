from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any
from datetime import datetime, timedelta

from app_services.service_container import (
    memory_service, calendar_event_service, alert_policy_service,
)


router = APIRouter()


class AlertResolveRequest(BaseModel):
    alertType: str
    plantId: str
    action: str


@router.get("/alerts/{device_id}")
async def get_alerts(device_id: str) -> Dict[str, Any]:
    """智能预警列表（P5：后端统一检测，前端只展示）"""
    try:
        memory = await memory_service.get_memory(device_id)
        plants = memory.get("plants", [])
        alerts = alert_policy_service.detect_alerts(device_id, plants)
        return {"success": True, "alerts": alerts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart-alerts/{device_id}/resolve")
async def resolve_alert(device_id: str, req: AlertResolveRequest) -> Dict[str, Any]:
    try:
        if req.action == "dismiss":
            from app_services.service_container import weather_care_impact_service
            weather_care_impact_service.dismiss_push(device_id)
            return {"success": True, "message": "已忽略"}
        if req.action == "postpone_water":
            return await _postpone_care_event(device_id, req.plantId, "water", days=3)
        elif req.action == "postpone_fertilize":
            return await _postpone_care_event(device_id, req.plantId, "fertilize", days=14)
        elif req.action == "water_now":
            await memory_service.add_care_record(
                device_id, req.plantId, "water", "智能预警触发：立即浇水"
            )
            return {"success": True, "message": "已记录浇水"}
        elif req.action == "fertilize_now":
            await memory_service.add_care_record(device_id, req.plantId, "fertilize", "智能预警触发：立即施肥")
            return {"success": True, "message": "已记录施肥"}
        elif req.action == "snooze":
            return {"success": True, "message": "已推迟提醒"}
        else:
            return {"success": False, "message": "未知操作"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def _postpone_care_event(device_id: str, plant_id: str, action: str, days: int = 3) -> Dict[str, Any]:
    events = await calendar_event_service.get_events(device_id, plant_id=plant_id, action=action)
    active_events = [e for e in events if e.get("status", "active") != "completed"]

    if not active_events:
        return {"success": True, "message": "未找到相关日程，已跳过调整"}

    active_events.sort(key=lambda e: e.get("eventTime", ""))
    event = active_events[0]

    try:
        current_time = datetime.fromisoformat(event["eventTime"])
        new_time = (current_time + timedelta(days=days)).isoformat()
        updated = await calendar_event_service.update_event(device_id, event["id"], {
            "eventTime": new_time,
            "operationNote": f"智能预警：{action}频率异常，自动推迟{days}天",
        })
        if updated:
            action_label = "浇水" if action == "water" else "施肥"
            return {"success": True, "message": f"已将{action_label}日程推迟{days}天"}
        return {"success": False, "message": "日程更新失败"}
    except ValueError:
        return {"success": False, "message": "日程时间格式异常"}
