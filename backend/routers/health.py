from fastapi import APIRouter, HTTPException
from typing import Dict, Any

from app_services.service_container import health_check_service
from models.schemas import HealthCheckRequest

router = APIRouter()


@router.post("/health/{device_id}/{plant_id}/check")
async def check_plant_health(
    device_id: str, plant_id: str, req: HealthCheckRequest
) -> Dict[str, Any]:
    """上传照片进行植物健康检测"""
    try:
        snapshot = await health_check_service.analyze_health(
            device_id, plant_id, req.image
        )
        return {"success": True, "snapshot": snapshot}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health/{device_id}/{plant_id}/history")
async def get_health_history(device_id: str, plant_id: str) -> Dict[str, Any]:
    """获取植物健康快照历史"""
    try:
        history = await health_check_service.get_health_history(device_id, plant_id)
        return {"success": True, "history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/health/{device_id}/{plant_id}/trend")
async def get_health_trend(device_id: str, plant_id: str) -> Dict[str, Any]:
    """获取植物健康趋势"""
    try:
        trend = await health_check_service.get_health_trend(device_id, plant_id)
        return {"success": True, "trend": trend}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
