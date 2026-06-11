from fastapi import APIRouter, HTTPException, UploadFile, File
from app_services.plantnet_service import PlantNetService
from typing import Dict, Any, Optional

router = APIRouter()
plantnet_service = PlantNetService()

@router.post("/plant/identify")
async def identify_plant(file: UploadFile = File(...)) -> Dict[str, Any]:
    """识别植物品种(通过文件上传)"""
    try:
        # 读取图片文件
        image_data = await file.read()
        
        # 转換為base64
        import base64
        image_base64 = base64.b64encode(image_data).decode('utf-8')
        
        # 识别植物
        result = await plantnet_service.identify_plant(image_base64)
        # 获取养护信息
        care_info = plantnet_service.get_care_info(result["name"])
        if care_info:
            result["careTips"] = care_info["careTips"]
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))

@router.get("/plant/care/{plant_name}")
async def get_care_info(plant_name: str) -> Dict[str, Any]:
    """获取植物养护信息"""
    try:
        care_info = plantnet_service.get_care_info(plant_name)
        if care_info:
            return care_info
        else:
            raise HTTPException(status_code=404, detail=f"未找到{plant_name}的养护信息")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
