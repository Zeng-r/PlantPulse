from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Dict, Any, List, Optional

from app_services.service_container import calendar_event_service
from models.schemas import (
    CalendarEventRequest, CalendarEventUpdateRequest,
    CalendarEventResponse, CalendarConflictInfo,
)

router = APIRouter()


class CompleteOccurrenceRequest(BaseModel):
    occurrenceTime: str

@router.get("/calendar/{device_id}/occurrences")
async def get_occurrences(
    device_id: str,
    from_: str = Query(..., alias="from"),
    to: str = Query(...),
    plantId: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    includeCompleted: bool = Query(True),
    includeDismissed: bool = Query(False),
) -> Dict[str, Any]:
    """展开区间内所有日程发生次（P2 统一 API）"""
    from app_services.calendar_occurrence_service import CalendarOccurrenceService

    range_start = CalendarOccurrenceService.parse_range_start(from_)
    range_end = CalendarOccurrenceService.parse_range_end(to)
    if not range_start or not range_end:
        raise HTTPException(status_code=400, detail="无效的 from/to 日期参数")
    try:
        occurrences = await calendar_event_service.get_occurrences(
            device_id, range_start, range_end,
            plant_id=plantId, action=action, priority=priority,
            include_completed=includeCompleted,
            include_dismissed=includeDismissed,
        )
        return {"success": True, "occurrences": occurrences}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/calendar/{device_id}/events")
async def get_events(
    device_id: str,
    plantId: Optional[str] = Query(None),
    action: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    startDate: Optional[str] = Query(None),
    endDate: Optional[str] = Query(None),
    includeArchived: bool = Query(False),
) -> Dict[str, Any]:
    try:
        events = await calendar_event_service.get_events(
            device_id=device_id, plant_id=plantId,
            action=action, priority=priority,
            start_date=startDate, end_date=endDate,
            include_archived=includeArchived,
        )
        return {"success": True, "events": events}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/calendar/{device_id}/events/{event_id}")
async def get_event(device_id: str, event_id: str) -> Dict[str, Any]:
    try:
        event = await calendar_event_service.get_event(device_id, event_id)
        if not event:
            raise HTTPException(status_code=404, detail="日程不存在")
        return {"success": True, "event": event}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calendar/{device_id}/events")
async def create_event(device_id: str, req: CalendarEventRequest) -> Dict[str, Any]:
    try:
        conflict = await calendar_event_service.check_conflict(
            device_id=device_id, event_time_str=req.eventTime,
            repeat_type=req.repeatType.value,
        )
        if conflict["hasConflict"]:
            raise HTTPException(
                status_code=409,
                detail=conflict["message"] or "存在时间冲突"
            )
        event_data = {
            "title": req.title,
            "eventTime": req.eventTime,
            "repeatType": req.repeatType.value,
            "repeatInterval": req.repeatInterval,
            "repeatEndDate": req.repeatEndDate,
            "reminderOffsets": [r.value for r in req.reminderOffsets],
            "plantId": req.plantId,
            "plantName": req.plantName,
            "action": req.action,
            "priority": req.priority.value,
            "notes": req.notes,
            "sourceCarePlan": req.sourceCarePlan,
        }
        event = await calendar_event_service.create_event(device_id, event_data)
        return {"success": True, "event": event}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/calendar/{device_id}/events/{event_id}")
async def update_event(
    device_id: str, event_id: str, req: CalendarEventUpdateRequest
) -> Dict[str, Any]:
    try:
        existing = await calendar_event_service.get_event(device_id, event_id)
        if not existing:
            raise HTTPException(status_code=404, detail="日程不存在")
        updates = {}
        if req.title is not None:
            updates["title"] = req.title
        if req.eventTime is not None:
            updates["eventTime"] = req.eventTime
        if req.repeatType is not None:
            updates["repeatType"] = req.repeatType.value
        if req.repeatInterval is not None:
            updates["repeatInterval"] = req.repeatInterval
        if req.repeatEndDate is not None:
            updates["repeatEndDate"] = req.repeatEndDate
        if req.reminderOffsets is not None:
            updates["reminderOffsets"] = [r.value for r in req.reminderOffsets]
        if req.priority is not None:
            updates["priority"] = req.priority.value
        if req.notes is not None:
            updates["notes"] = req.notes
        if req.operationNote:
            updates["operationNote"] = req.operationNote

        event = await calendar_event_service.update_event(device_id, event_id, updates)
        if not event:
            raise HTTPException(status_code=500, detail="更新失败")
        return {"success": True, "event": event}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calendar/{device_id}/events/{event_id}/dismiss-occurrence")
async def dismiss_occurrence(
    device_id: str, event_id: str, req: CompleteOccurrenceRequest
) -> Dict[str, Any]:
    """忽略单次提醒（不记为已完成）"""
    try:
        event = await calendar_event_service.dismiss_occurrence(
            device_id, event_id, req.occurrenceTime
        )
        if not event:
            raise HTTPException(status_code=404, detail="日程不存在")
        return {"success": True, "event": event}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calendar/{device_id}/events/{event_id}/complete-occurrence")
async def complete_occurrence(
    device_id: str, event_id: str, req: CompleteOccurrenceRequest
) -> Dict[str, Any]:
    """标记单次日程出现为已完成（不删除事件本身）"""
    try:
        event = await calendar_event_service.complete_occurrence(
            device_id, event_id, req.occurrenceTime
        )
        if not event:
            raise HTTPException(status_code=404, detail="日程不存在")
        return {"success": True, "event": event}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/calendar/{device_id}/events/{event_id}")
async def delete_event(
    device_id: str, event_id: str, deleteSeries: bool = Query(False)
) -> Dict[str, Any]:
    try:
        if deleteSeries:
            count = await calendar_event_service.delete_event_series(device_id, event_id)
            return {"success": True, "deletedCount": count}
        ok = await calendar_event_service.delete_event(device_id, event_id)
        if not ok:
            raise HTTPException(status_code=404, detail="日程不存在")
        return {"success": True, "deletedCount": 1}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calendar/{device_id}/create-from-plan")
async def create_from_care_plan(device_id: str, carePlan: Dict[str, Any]) -> Dict[str, Any]:
    try:
        events = await calendar_event_service.create_events_from_care_plan(device_id, carePlan)
        return {"success": True, "events": events, "createdCount": len(events)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calendar/{device_id}/check-conflict")
async def check_conflict_endpoint(
    device_id: str,
    eventTime: str,
    excludeEventId: Optional[str] = Query(None),
) -> Dict[str, Any]:
    try:
        result = await calendar_event_service.check_conflict(
            device_id=device_id, event_time_str=eventTime,
            exclude_event_id=excludeEventId,
        )
        return {"success": True, "conflict": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/calendar/{device_id}/pending-tasks")
async def get_pending_tasks(device_id: str) -> Dict[str, Any]:
    """从日历事件展开获取逾期和本周即将到期的养护任务（替代 reminders 的养护提醒）"""
    try:
        tasks = await calendar_event_service.get_pending_tasks(device_id)
        return {"success": True, **tasks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/calendar/{device_id}/completed-tasks")
async def get_completed_tasks(device_id: str) -> Dict[str, Any]:
    try:
        tasks = await calendar_event_service.get_completed_tasks(device_id)
        return {"success": True, "completed": tasks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/calendar/{device_id}/check-notifications")
async def check_calendar_notifications(device_id: str) -> Dict[str, Any]:
    """前端主动触发日历通知检查"""
    try:
        notifications = await calendar_event_service.check_calendar_notifications(device_id)
        return {"success": True, "notifications": notifications, "count": len(notifications)}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/calendar/{device_id}/logs")
async def get_operation_logs(
    device_id: str,
    eventId: Optional[str] = Query(None),
    limit: int = Query(100),
) -> Dict[str, Any]:
    try:
        logs = await calendar_event_service.get_operation_logs(
            device_id=device_id, event_id=eventId, limit=limit,
        )
        return {"success": True, "logs": logs}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
