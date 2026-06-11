from fastapi import APIRouter, HTTPException
from typing import Dict, Any, Optional

from app_services.service_container import weather_service

router = APIRouter()


@router.get("/weather/{city_name}")
async def get_weather(city_name: str) -> Dict[str, Any]:
    """获取城市天气和空气质量（植物养护综合信息）"""
    try:
        result = await weather_service.get_weather_for_plant(city_name)
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/weather/geo/{city_name}")
async def lookup_city(city_name: str) -> Dict[str, Any]:
    """搜索城市获取 LocationID"""
    try:
        result = await weather_service.lookup_city(city_name)
        if result:
            # 不返回缓存时间
            return {"success": True, "location": {k: v for k, v in result.items() if k != "_time"}}
        return {"success": False, "message": f"未找到城市: {city_name}"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
