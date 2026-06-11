from fastapi import APIRouter, HTTPException
from typing import Dict, Any, Optional
from pydantic import BaseModel

from app_services.service_container import ltm_service

router = APIRouter()


class FeedbackMemoryRequest(BaseModel):
    rule: str
    why: str
    howToApply: str
    source: str = "user_correction"
    plantName: Optional[str] = None


class MemoryIndexRequest(BaseModel):
    section: str
    entry: str


class ProfileUpdateRequest(BaseModel):
    section: str
    content: str


class HeartbeatUpdateRequest(BaseModel):
    content: str


class IdentityUpdateRequest(BaseModel):
    section: str
    content: str


class SoulUpdateRequest(BaseModel):
    section: str
    content: str


# ==================== MEMORY.md 索引 ====================

@router.get("/ltm/{device_id}/index")
async def get_memory_index(device_id: str) -> Dict[str, Any]:
    """获取 MEMORY.md 索引"""
    try:
        content = await ltm_service.get_memory_index(device_id)
        return {"success": True, "content": content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/ltm/{device_id}/index")
async def add_to_memory_index(device_id: str, req: MemoryIndexRequest) -> Dict[str, Any]:
    """向 MEMORY.md 添加一条记忆"""
    try:
        await ltm_service.add_to_memory_index(device_id, req.section, req.entry)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 反馈记忆 ====================

@router.post("/ltm/{device_id}/feedback")
async def add_feedback_memory(device_id: str, req: FeedbackMemoryRequest) -> Dict[str, Any]:
    """添加反馈记忆（Rule + Why + How to apply）"""
    try:
        await ltm_service.add_feedback_memory(
            device_id=device_id,
            rule=req.rule,
            why=req.why,
            how_to_apply=req.howToApply,
            source=req.source,
            plant_name=req.plantName,
        )
        return {"success": True, "message": "反馈记忆已保存"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/ltm/{device_id}/feedback")
async def get_feedback_memories(device_id: str, plantName: Optional[str] = None) -> Dict[str, Any]:
    """获取反馈记忆列表"""
    try:
        memories = await ltm_service.get_feedback_memories(device_id, plantName)
        return {"success": True, "memories": memories}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 用户档案 ====================

@router.get("/ltm/{device_id}/profile")
async def get_user_profile(device_id: str) -> Dict[str, Any]:
    """获取用户档案"""
    try:
        content = await ltm_service.get_user_profile(device_id)
        return {"success": True, "content": content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/ltm/{device_id}/profile")
async def update_user_profile(device_id: str, req: ProfileUpdateRequest) -> Dict[str, Any]:
    """更新用户档案的某个section"""
    try:
        await ltm_service.update_user_profile(device_id, req.section, req.content)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== IDENTITY.md 身份 ====================

@router.get("/ltm/{device_id}/identity")
async def get_identity(device_id: str) -> Dict[str, Any]:
    """获取 IDENTITY.md 身份文件"""
    try:
        content = await ltm_service.get_identity(device_id)
        return {"success": True, "content": content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/ltm/{device_id}/identity")
async def update_identity(device_id: str, req: IdentityUpdateRequest) -> Dict[str, Any]:
    """更新身份文件的某个section"""
    try:
        await ltm_service.update_identity(device_id, req.section, req.content)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== SOUL.md 灵魂 ====================

@router.get("/ltm/{device_id}/soul")
async def get_soul(device_id: str) -> Dict[str, Any]:
    """获取 SOUL.md 灵魂文件"""
    try:
        content = await ltm_service.get_soul(device_id)
        return {"success": True, "content": content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/ltm/{device_id}/soul")
async def update_soul(device_id: str, req: SoulUpdateRequest) -> Dict[str, Any]:
    """更新灵魂文件的某个section"""
    try:
        await ltm_service.update_soul(device_id, req.section, req.content)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== HEARTBEAT.md 心跳任务 ====================

@router.get("/ltm/{device_id}/heartbeat")
async def get_heartbeat(device_id: str) -> Dict[str, Any]:
    """获取 HEARTBEAT.md 心跳任务"""
    try:
        content = await ltm_service.get_heartbeat(device_id)
        return {"success": True, "content": content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/ltm/{device_id}/heartbeat")
async def update_heartbeat(device_id: str, req: HeartbeatUpdateRequest) -> Dict[str, Any]:
    """更新心跳任务文件"""
    try:
        await ltm_service.update_heartbeat(device_id, req.content)
        return {"success": True}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== LLM记忆上下文 ====================

@router.get("/ltm/{device_id}/context")
async def get_memory_context(device_id: str, plantName: Optional[str] = None) -> Dict[str, Any]:
    """获取给LLM使用的记忆上下文"""
    try:
        context = await ltm_service.build_memory_context(device_id, plantName)
        return {"success": True, "context": context}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 会话启动加载 ====================

@router.get("/ltm/{device_id}/session")
async def load_session_context(device_id: str) -> Dict[str, Any]:
    """
    会话启动时加载所有记忆上下文
    参考 PPT 幻灯片33：会话启动加载 profile.md + MEMORY.md
    """
    try:
        context = await ltm_service.load_session_context(device_id)
        return {"success": True, "context": context}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 每日日志 ====================

@router.get("/ltm/{device_id}/daily")
async def get_daily_log(device_id: str, date: Optional[str] = None) -> Dict[str, Any]:
    """获取每日日志"""
    try:
        content = await ltm_service.get_daily_log(device_id, date)
        return {"success": True, "content": content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/ltm/{device_id}/daily/recent")
async def get_recent_daily_logs(device_id: str, days: int = 3) -> Dict[str, Any]:
    """获取最近几天的日志"""
    try:
        content = await ltm_service.get_recent_daily_logs(device_id, days)
        return {"success": True, "content": content}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ==================== 记忆统计 ====================

@router.get("/ltm/{device_id}/stats")
async def get_memory_stats(device_id: str) -> Dict[str, Any]:
    """获取记忆系统统计信息"""
    try:
        stats = await ltm_service.get_memory_stats(device_id)
        return {"success": True, "stats": stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
