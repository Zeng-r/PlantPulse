from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
from app_services.service_container import memory_service, active_push_service, calendar_event_service

router = APIRouter()


class AddPlantRequest(BaseModel):
    name: str
    image: str = ""
    category: str = ""
    subCategory: str = ""
    location: str = ""
    dateOffset: int = 0
    tasks: List[Dict[str, Any]] = []


class AddPlantPhotoRequest(BaseModel):
    image: str


class AddCareRecordRequest(BaseModel):
    plantId: str
    action: str
    notes: Optional[str] = None


class AddGrowthRecordRequest(BaseModel):
    heightCm: Optional[float] = None
    leafCount: Optional[int] = None
    notes: Optional[str] = None
    photo: Optional[str] = None  # 可选照片 base64
    timestamp: Optional[str] = None  # ISO date string, 默认当前时间


class CreateSessionRequest(BaseModel):
    title: Optional[str] = None


class AddMessageRequest(BaseModel):
    role: str  # "user" | "assistant" | "system"
    content: str
    sessionId: Optional[str] = None
    image: Optional[str] = None
    extra: Optional[Dict[str, Any]] = None


@router.get("/memory/{device_id}")
async def get_memory(device_id: str) -> Dict[str, Any]:
    try:
        memory = await memory_service.get_memory(device_id)
        return memory
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/memory/{device_id}/plants")
async def get_plants(device_id: str) -> List[Dict[str, Any]]:
    try:
        plants = await memory_service.get_plants(device_id)
        return plants
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/memory/{device_id}/history")
async def get_conversation_history(device_id: str, limit: int = 10) -> List[Dict[str, str]]:
    try:
        history = await memory_service.get_conversation_history(device_id, limit)
        return history
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/memory/{device_id}/plant")
async def add_plant(device_id: str, body: AddPlantRequest):
    try:
        plant = await memory_service.add_plant(device_id, {
            "name": body.name,
            "image": body.image,
            "category": body.category,
            "subCategory": body.subCategory,
            "location": body.location,
            "dateOffset": body.dateOffset,
            "tasks": body.tasks,
        })
        return {"success": True, "plant": plant}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/memory/{device_id}/{plant_id}/photo")
async def add_plant_photo(device_id: str, plant_id: str, body: AddPlantPhotoRequest):
    try:
        plant = await memory_service.add_plant_photo(device_id, plant_id, body.image)
        if not plant:
            raise HTTPException(status_code=404, detail="植物不存在")
        return {"success": True, "plant": plant}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/memory/{device_id}/{plant_id}/photo/{photo_index}")
async def delete_plant_photo(device_id: str, plant_id: str, photo_index: int):
    try:
        plant = await memory_service.delete_plant_photo(device_id, plant_id, photo_index)
        if not plant:
            raise HTTPException(status_code=404, detail="植物或照片不存在")
        return {"success": True, "plant": plant}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/memory/{device_id}/care-record")
async def add_care_record(device_id: str, body: AddCareRecordRequest):
    try:
        result = await memory_service.add_care_record_with_meta(
            device_id, body.plantId, body.action, body.notes
        )
        return {
            "success": True,
            "record": result.get("record", {}),
            "completedTasks": result.get("completedTasks", 0),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== 生长记录 ====================

@router.get("/memory/{device_id}/{plant_id}/growth-records")
async def get_growth_records(device_id: str, plant_id: str):
    """获取植物的生长记录列表"""
    try:
        records = await memory_service.get_growth_records(device_id, plant_id)
        return {"success": True, "records": records}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/memory/{device_id}/{plant_id}/growth-record")
async def add_growth_record(device_id: str, plant_id: str, body: AddGrowthRecordRequest):
    """添加一条生长记录"""
    try:
        record = await memory_service.add_growth_record(
            device_id, plant_id,
            height_cm=body.heightCm,
            leaf_count=body.leafCount,
            notes=body.notes,
            photo=body.photo,
            timestamp=body.timestamp,
        )
        return {"success": True, "record": record}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/memory/{device_id}/plants/{plant_id}")
async def update_plant(device_id: str, plant_id: str, plant_data: Dict[str, Any]):
    """更新植物信息"""
    try:
        updated_plant = await memory_service.update_plant(device_id, plant_id, plant_data)
        return {"success": True, "plant": updated_plant}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/memory/{device_id}/plants/{plant_id}")
async def delete_plant(device_id: str, plant_id: str):
    """删除植物"""
    try:
        await memory_service.delete_plant(device_id, plant_id)
        return {"success": True}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ==================== 会话管理 ====================

@router.get("/memory/{device_id}/sessions")
async def list_sessions(device_id: str):
    """获取会话列表"""
    try:
        sessions = await memory_service.list_sessions(device_id)
        return {"success": True, "sessions": sessions}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/memory/{device_id}/sessions")
async def create_session(device_id: str, body: CreateSessionRequest = None):
    try:
        title = body.title if body else None
        session = await memory_service.create_session(device_id, title)
        return {"success": True, "session": session}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/memory/{device_id}/sessions/{session_id}")
async def get_session(device_id: str, session_id: str):
    """获取会话详情（含消息）"""
    try:
        session = await memory_service.get_session(device_id, session_id)
        if not session:
            raise HTTPException(status_code=404, detail="会话不存在")
        return {"success": True, "session": session}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.put("/memory/{device_id}/sessions/{session_id}/current")
async def set_current_session(device_id: str, session_id: str):
    """切换当前会话"""
    try:
        await memory_service.set_current_session(device_id, session_id)
        return {"success": True}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/memory/{device_id}/sessions/{session_id}")
async def delete_session(device_id: str, session_id: str):
    """删除会话"""
    try:
        await memory_service.delete_session(device_id, session_id)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/memory/{device_id}/messages")
async def add_message(device_id: str, body: AddMessageRequest):
    """添加单条消息到会话"""
    try:
        await memory_service.add_conversation(
            device_id=device_id,
            role=body.role,
            content=body.content,
            session_id=body.sessionId,
            image=body.image,
            extra=body.extra,
        )
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 主动推送管理 ====================

@router.get("/memory/{device_id}/active-pushes")
async def get_active_pushes(device_id: str):
    """获取未读主动推送消息"""
    try:
        pushes = await active_push_service.get_unread_pushes(device_id)
        return pushes
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/memory/{device_id}/active-pushes/mark-read")
async def mark_pushes_read(device_id: str):
    """标记所有主动推送为已读"""
    try:
        await active_push_service.mark_pushes_read(device_id)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
