from fastapi import APIRouter, HTTPException
from typing import Dict, Any
from datetime import datetime

from models.schemas import (
    AlbumEntryUploadRequest,
    AlbumEntryUpdateRequest,
    AlbumCompareRequest,
    AlbumEntryResponse,
    AlbumCompareResponse,
)
from app_services.service_container import memory_service, health_check_service, weather_care_impact_service

router = APIRouter()


def _strip_data_url(image: str) -> str:
    if image and image.startswith("data:") and "," in image:
        return image.split(",", 1)[1]
    return image


async def _run_album_health_analysis(device_id: str, plant_id: str, entry_id: str, image: str) -> Dict[str, Any]:
    """调用 VL 模型分析健康状态并写回相册条目"""
    image_base64 = _strip_data_url(image)
    snapshot = await health_check_service.analyze_health(
        device_id, plant_id, image_base64, source="album"
    )
    health_data = {
        "healthScore": snapshot.get("healthScore"),
        "healthStatus": snapshot.get("healthStatus"),
        "healthIssues": snapshot.get("issues", []),
        "healthSuggestions": snapshot.get("suggestions", []),
    }
    await memory_service.update_album_entry(device_id, plant_id, entry_id, health_data)
    if health_data.get("healthScore") is not None:
        await memory_service.sync_plant_health_score(
            device_id, plant_id,
            health_data["healthScore"],
            health_data.get("healthStatus"),
            health_issues=health_data.get("healthIssues"),
            health_suggestions=health_data.get("healthSuggestions"),
        )
        weather_care_impact_service.invalidate_cache(device_id)
    return health_data


@router.post("/album/{device_id}/{plant_id}/upload")
async def upload_album_photo(device_id: str, plant_id: str, req: AlbumEntryUploadRequest) -> Dict[str, Any]:
    """上传照片到智能相册，自动触发 AI 健康检测"""
    try:
        # 1. 创建相册条目（暂不填健康数据）
        entry = await memory_service.add_album_entry(device_id, plant_id, {
            "photo": req.image,
            "timestamp": datetime.now().isoformat(),
            "heightCm": req.heightCm,
            "leafCount": req.leafCount,
            "notes": req.notes,
        })

        # 2. 自动 AI 健康检测（通义千问 VL 模型）并持久化结果
        try:
            await _run_album_health_analysis(device_id, plant_id, entry["id"], req.image)
        except Exception as e:
            print(f"[Album] 健康检测失败 (非致命): {e}")

        # 3. 自动打养护标签
        try:
            await memory_service.auto_tag_recent_entry(device_id, plant_id, "water")
            await memory_service.auto_tag_recent_entry(device_id, plant_id, "fertilize")
            await memory_service.auto_tag_recent_entry(device_id, plant_id, "repot")
        except Exception as e:
            print(f"[Album] 自动标签失败 (非致命): {e}")

        # 4. 重新读取最终条目（含健康数据）
        final_entry = await memory_service.get_album_entry(device_id, plant_id, entry["id"])
        return {"success": True, "entry": final_entry}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/album/{device_id}/{plant_id}/entries")
async def list_album_entries(device_id: str, plant_id: str, tag: str = "", sort: str = "desc") -> Dict[str, Any]:
    """获取相册条目列表"""
    try:
        entries = await memory_service.get_album_entries(device_id, plant_id)

        # 按标签过滤
        if tag:
            entries = [e for e in entries if tag in (e.get("autoTags") or [])]

        # 排序
        if sort == "asc":
            entries = list(reversed(entries))  # get_album_entries 默认 desc

        return {"success": True, "entries": entries}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/album/{device_id}/{plant_id}/compare")
async def compare_album_photos(device_id: str, plant_id: str, req: AlbumCompareRequest) -> Dict[str, Any]:
    """对比两张相册照片"""
    try:
        entry1 = await memory_service.get_album_entry(device_id, plant_id, req.entryId1)
        entry2 = await memory_service.get_album_entry(device_id, plant_id, req.entryId2)

        if not entry1 or not entry2:
            raise HTTPException(status_code=404, detail="条目不存在")

        # 数值差异计算
        diff = {}
        for key in ("healthScore",):
            v1 = entry1.get(key)
            v2 = entry2.get(key)
            if v1 is not None and v2 is not None:
                diff["healthDelta"] = v2 - v1
        if entry1.get("heightCm") is not None and entry2.get("heightCm") is not None:
            diff["heightDelta"] = round(entry2["heightCm"] - entry1["heightCm"], 1)
        if entry1.get("leafCount") is not None and entry2.get("leafCount") is not None:
            diff["leafDelta"] = entry2["leafCount"] - entry1["leafCount"]

        # 趋势判断
        health_delta = diff.get("healthDelta", 0)
        if health_delta > 5:
            diff["summary"] = "健康状况明显好转 🌱"
        elif health_delta < -5:
            diff["summary"] = "健康状况有所下降 ⚠️"
        else:
            diff["summary"] = "健康状况基本稳定"

        # AI 分析（可选）
        if req.useAI and entry1.get("healthScore") is not None and entry2.get("healthScore") is not None:
            try:
                text_parts = [f"照片1({entry1.get('timestamp','')[:10]}): 健康{entry1['healthScore']}分",
                              f"照片2({entry2.get('timestamp','')[:10]}): 健康{entry2['healthScore']}分"]
                if diff.get("heightDelta"):
                    text_parts.append(f"高度变化: {diff['heightDelta']}cm")
                if diff.get("leafDelta"):
                    text_parts.append(f"叶片变化: {diff['leafDelta']}片")
                # 只在有 LLM 服务时使用 AI
                if health_check_service.llm_service:
                    ai_summary = await health_check_service.llm_service.chat(
                        message=f"根据以下数据，用一句话总结植物状态变化：{'；'.join(text_parts)}",
                        conversation_history=[], plant_info=None, user_plants=[], care_records=[],
                    )
                    diff["aiSummary"] = ai_summary
            except Exception as e:
                print(f"[Album] AI对比分析失败 (非致命): {e}")

        return {
            "success": True,
            "entry1": entry1,
            "entry2": entry2,
            "diff": diff,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/album/{device_id}/{plant_id}/entries/{entry_id}/reanalyze")
async def reanalyze_album_entry(device_id: str, plant_id: str, entry_id: str) -> Dict[str, Any]:
    """对已有照片重新触发 AI 健康分析"""
    try:
        entry = await memory_service.get_album_entry(device_id, plant_id, entry_id)
        if not entry or not entry.get("photo"):
            raise HTTPException(status_code=404, detail="条目不存在或无照片")
        await _run_album_health_analysis(device_id, plant_id, entry_id, entry["photo"])
        final_entry = await memory_service.get_album_entry(device_id, plant_id, entry_id)
        return {"success": True, "entry": final_entry}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/album/{device_id}/{plant_id}/entries/{entry_id}")
async def update_album_entry(device_id: str, plant_id: str, entry_id: str, req: AlbumEntryUpdateRequest) -> Dict[str, Any]:
    """更新相册条目（生长数据+备注）"""
    try:
        entry = await memory_service.update_album_entry(device_id, plant_id, entry_id, {
            "heightCm": req.heightCm,
            "leafCount": req.leafCount,
            "notes": req.notes,
        })
        if entry is None:
            raise HTTPException(status_code=404, detail="条目不存在")
        return {"success": True, "entry": entry}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/album/{device_id}/{plant_id}/entries/{entry_id}")
async def delete_album_entry(device_id: str, plant_id: str, entry_id: str) -> Dict[str, Any]:
    """删除相册条目"""
    try:
        ok = await memory_service.delete_album_entry(device_id, plant_id, entry_id)
        if not ok:
            raise HTTPException(status_code=404, detail="条目不存在")
        return {"success": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
