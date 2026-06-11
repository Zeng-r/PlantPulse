from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from app_services.tts_service import tts_service

router = APIRouter()


class TTSRequest(BaseModel):
    text: str
    voice: Optional[str] = "default"


@router.post("/tts")
async def text_to_speech(body: TTSRequest):
    """将文本转为语音，返回 base64 音频"""
    if not body.text or not body.text.strip():
        raise HTTPException(status_code=400, detail="文本不能为空")

    audio_data = await tts_service.synthesize(body.text.strip(), voice=body.voice or "default")
    if audio_data:
        return {"success": True, "audio": audio_data, "format": "mp3"}
    else:
        raise HTTPException(status_code=500, detail="语音合成失败")
