"""
增强功能路由 - 养护日历、报告、Dream压缩、知识库、语音、按月存储
"""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional, Dict, Any, List
from datetime import datetime

from app_services.service_container import (
    memory_service, care_calendar_service, dream_service,
    daily_stats_service, knowledge_update_service, safety_llm_service,
    monthly_storage_service, voice_service, care_advice_service,
    ltm_service, weather_service, weather_alert_service, active_push_service,
    calendar_event_service,
)
from pydantic import BaseModel

router = APIRouter()


class VoiceSTTRequest(BaseModel):
    audioData: str
    format: str = "wav"
    language: str = "zh"

class VoicePreprocessRequest(BaseModel):
    text: str


# ==================== 养护日历 ====================

@router.get("/calendar/{device_id}")
async def get_care_calendar(
    device_id: str,
    year: Optional[int] = Query(None),
    month: Optional[int] = Query(None),
):
    """获取月度养护日历"""
    try:
        import calendar as cal_mod
        now = datetime.now()
        year = year or now.year
        month = month or now.month
        _, days_in_month = cal_mod.monthrange(year, month)

        memory = await memory_service.get_memory(device_id)
        plants = memory.get("plants", [])
        care_records = memory.get("careRecords", [])

        range_start = datetime(year, month, 1)
        range_end = datetime(year, month, days_in_month, 23, 59, 59)
        scheduled_occurrences = await calendar_event_service.get_occurrences(
            device_id, range_start, range_end,
            include_completed=True, include_dismissed=False,
        )

        calendar = care_calendar_service.generate_monthly_calendar(
            care_records=care_records,
            plants=plants,
            scheduled_occurrences=scheduled_occurrences,
            year=year,
            month=month,
        )
        return calendar
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取养护日历失败: {str(e)}")


# ==================== 养护报告 ====================

@router.get("/report/weekly/{device_id}")
async def get_weekly_report(device_id: str):
    """获取周报"""
    try:
        memory = await memory_service.get_memory(device_id)
        plants = memory.get("plants", [])
        care_records = memory.get("careRecords", [])
        conversation_history = await memory_service.get_conversation_history(device_id, limit=50)

        report = care_calendar_service.generate_weekly_report(
            care_records=care_records,
            plants=plants,
            conversation_history=conversation_history,
        )
        return report
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取周报失败: {str(e)}")


@router.get("/report/monthly/{device_id}")
async def get_monthly_report(device_id: str):
    """获取月报"""
    try:
        memory = await memory_service.get_memory(device_id)
        plants = memory.get("plants", [])
        care_records = memory.get("careRecords", [])
        conversation_history = await memory_service.get_conversation_history(device_id, limit=80)

        report = care_calendar_service.generate_monthly_report(
            care_records=care_records,
            plants=plants,
            conversation_history=conversation_history,
        )
        return report
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取月报失败: {str(e)}")


# ==================== Dream压缩 ====================

@router.post("/dream/{device_id}")
async def run_dream(device_id: str):
    """手动触发Dream压缩周期"""
    result = await dream_service.run_dream_cycle(device_id)
    return result


@router.post("/dream/all")
async def run_dream_all():
    """对所有设备执行Dream压缩"""
    device_ids = await memory_service.get_all_device_ids()
    results = await dream_service.run_dream_all_devices(device_ids)
    return results


# ==================== 每日统计 ====================

@router.post("/stats/{device_id}")
async def run_daily_stats(device_id: str):
    """手动触发生成每日统计"""
    memory = await memory_service.get_memory(device_id)
    memory_index = await ltm_service.get_memory_index(device_id)

    result = await daily_stats_service.run_daily_stats(
        device_id=device_id,
        care_records=memory.get("careRecords", []),
        plants=memory.get("plants", []),
        conversation_history=await memory_service.get_conversation_history(device_id, limit=50),
        memory_index_content=memory_index,
    )
    return result


# ==================== 知识库更新 ====================

@router.post("/knowledge/update/{device_id}")
async def run_knowledge_update(device_id: str):
    """手动触发知识库更新"""
    feedbacks = await ltm_service.get_feedback_memories(device_id)
    memory_index = await ltm_service.get_memory_index(device_id)
    memory = await memory_service.get_memory(device_id)
    history = await memory_service.get_conversation_history(device_id, limit=50)

    result = await knowledge_update_service.run_knowledge_update(
        feedback_memories=feedbacks,
        memory_index_content=memory_index,
        conversation_history=history,
        care_advice_service=care_advice_service,
    )
    return result


@router.get("/knowledge")
async def get_learned_knowledge():
    """获取学习到的知识库"""
    knowledge = knowledge_update_service.load_learned_knowledge()
    return knowledge


# ==================== 增强安全检查 ====================

class EnhancedSafetyRequest(BaseModel):
    message: str
    plantName: Optional[str] = None
    deviceId: Optional[str] = None
    useLLM: bool = True

@router.post("/safety/enhanced")
async def enhanced_safety_check(request: EnhancedSafetyRequest):
    """增强安全检查（含LLM隐含风险识别）"""
    from app_services.intent_service import IntentService
    from models.schemas import SafetyLevel

    intent_svc = IntentService()
    _, basic_safety = await intent_svc.recognize(request.message)

    user_profile = ""
    if request.deviceId:
        user_profile = await ltm_service.get_user_profile(request.deviceId)

    result = await safety_llm_service.enhanced_safety_check(
        message=request.message,
        basic_safety_result=basic_safety,
        plant_name=request.plantName,
        user_profile=user_profile,
        user_plants=None,
        use_llm=request.useLLM,
    )
    return result.model_dump()


# ==================== 按月存储 ====================

@router.post("/storage/migrate/{device_id}")
async def migrate_to_monthly_storage(device_id: str):
    """将养护记录迁移到按月分文件"""
    memory = await memory_service.get_memory(device_id)
    care_records = memory.get("careRecords", [])

    result = await monthly_storage_service.migrate_from_single_file(
        device_id, care_records
    )
    return result


@router.get("/storage/info/{device_id}")
async def get_storage_info(device_id: str):
    """获取按月存储信息"""
    return await monthly_storage_service.get_storage_info(device_id)


@router.get("/storage/records/{device_id}")
async def get_monthly_records(
    device_id: str,
    year: int = Query(...),
    month: int = Query(...),
):
    """获取指定月的养护记录"""
    records = await monthly_storage_service.get_records_for_month(
        device_id, year, month
    )
    return {"year": year, "month": month, "records": records, "total": len(records)}


# ==================== 语音交互 ====================

@router.get("/voice/config")
async def get_voice_config():
    """获取语音交互配置"""
    return voice_service.get_voice_config()


@router.post("/voice/preprocess")
async def preprocess_voice_input(request: VoicePreprocessRequest):
    """预处理语音输入文本"""
    return voice_service.preprocess_voice_input(request.text)


@router.post("/voice/stt")
async def speech_to_text(request: VoiceSTTRequest):
    """语音转文字"""
    audio_bytes = request.audioData.encode("utf-8")
    result = await voice_service.speech_to_text(
        audio_data=audio_bytes,
        format=request.format,
        language=request.language,
    )
    return result


# ==================== 天气预警 ====================

@router.post("/weather-alert/check/{device_id}")
async def check_weather_alert(device_id: str):
    """手动触发天气预警检查"""
    location = await weather_alert_service.get_user_location(device_id, ltm_service)
    if not location:
        return {"status": "no_location", "message": "用户未设置位置"}

    alerts = await weather_alert_service.check_and_generate_alerts(
        device_id=device_id,
        user_location=location,
        weather_service=weather_service,
        memory_service=memory_service,
    )

    if alerts:
        await weather_alert_service.record_alert_to_memory(device_id, alerts, ltm_service)

    return {
        "location": location,
        "alerts": alerts,
        "alert_count": len(alerts),
    }


@router.post("/active-push/check/{device_id}")
async def check_active_push(device_id: str):
    """手动触发养护主动推送检查（浇水过频、长期未养护）"""
    await active_push_service.check_single_device(device_id)
    pushes = await active_push_service.get_unread_pushes(device_id)
    return {
        "success": True,
        "push_count": len(pushes),
        "pushes": pushes,
    }
