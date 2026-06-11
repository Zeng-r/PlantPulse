from fastapi import APIRouter, HTTPException
from typing import Dict, Any, Optional

from app_services.service_container import environment_adjustment_service
from models.schemas import EnvironmentUpdateRequest

router = APIRouter()


@router.get("/environment/{device_id}")
async def get_environment(device_id: str) -> Dict[str, Any]:
    """获取当前室内环境数据"""
    try:
        env = await environment_adjustment_service.get_indoor_environment(device_id)
        return {"success": True, "environment": env}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/environment/{device_id}")
async def update_environment(device_id: str, req: EnvironmentUpdateRequest) -> Dict[str, Any]:
    """更新室内环境数据"""
    try:
        env = await environment_adjustment_service.update_indoor_environment(
            device_id,
            temperature=req.temperature,
            humidity=req.humidity,
            light_level=req.lightLevel,
            source=req.source.value,
        )
        return {"success": True, "environment": env}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/environment/{device_id}/adjustments/{plant_name}")
async def get_care_adjustments(device_id: str, plant_name: str) -> Dict[str, Any]:
    """获取环境联动养护调整系数"""
    try:
        adjustments = await environment_adjustment_service.calculate_adjustments(device_id, plant_name)
        return {"success": True, "adjustments": adjustments}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
