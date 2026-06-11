"""
语音交互服务 - 基础语音输入支持
参考PPT幻灯片4：多模态交互原则

功能：
1. 语音转文字（STT）接口定义
2. 文字转语音（TTS）接口定义
3. 支持浏览器端Web Speech API（零配置）
4. 可选服务端STT/TTS（如阿里云/百度）
5. 语音意图识别（语音输入通常更短更口语化）
"""

import os
from typing import Dict, Any, Optional
from datetime import datetime


class VoiceService:
    """语音交互服务"""

    def __init__(self):
        self.stt_provider = os.getenv("VOICE_STT_PROVIDER", "browser")
        self.tts_provider = os.getenv("VOICE_TTS_PROVIDER", "browser")
        self.dashscope_key = os.getenv("DASHSCOPE_API_KEY", "")

    # ==================== STT (语音转文字) ====================

    def get_stt_config(self) -> Dict[str, Any]:
        """
        获取STT配置，供前端使用

        browser模式：前端使用Web Speech API
        server模式：后端使用云端STT
        """
        if self.stt_provider == "browser":
            return {
                "provider": "browser",
                "supported": True,
                "language": "zh-CN",
                "continuous": True,
                "interimResults": True,
                "instructions": "使用浏览器原生Web Speech API，无需服务端配置",
            }

        elif self.stt_provider == "dashscope" and self.dashscope_key:
            return {
                "provider": "dashscope",
                "supported": True,
                "language": "zh-CN",
                "api_endpoint": "/api/voice/stt",
                "instructions": "使用阿里云DashScope语音识别服务",
            }

        return {
            "provider": self.stt_provider,
            "supported": False,
            "instructions": "语音识别服务未配置，请在.env中设置VOICE_STT_PROVIDER",
        }

    async def speech_to_text(
        self,
        audio_data: bytes,
        format: str = "wav",
        language: str = "zh",
    ) -> Dict[str, Any]:
        """
        服务端语音转文字

        Args:
            audio_data: 音频二进制数据
            format: 音频格式 (wav/mp3/ogg)
            language: 语言代码

        Returns:
            {"text": 识别文本, "confidence": 置信度, "provider": 提供者}
        """
        if self.stt_provider == "dashscope" and self.dashscope_key:
            return await self._dashscope_stt(audio_data, format, language)

        return {
            "text": "",
            "confidence": 0,
            "provider": self.stt_provider,
            "error": "STT provider not configured or not supported",
        }

    async def _dashscope_stt(
        self,
        audio_data: bytes,
        format: str,
        language: str,
    ) -> Dict[str, Any]:
        """阿里云DashScope STT"""
        try:
            import httpx

            url = "https://dashscope.aliyuncs.com/api/v1/services/audio/asr/transcription"
            headers = {
                "Authorization": f"Bearer {self.dashscope_key}",
                "Content-Type": "application/json",
            }
            payload = {
                "model": "sensevoice-v1",
                "input": {
                    "audio": audio_data.hex() if isinstance(audio_data, bytes) else audio_data,
                    "format": format,
                },
                "parameters": {
                    "language": language,
                },
            }

            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(url, headers=headers, json=payload)
                data = response.json()

            if data.get("output", {}).get("text"):
                return {
                    "text": data["output"]["text"],
                    "confidence": data["output"].get("confidence", 0.8),
                    "provider": "dashscope",
                }

            return {
                "text": "",
                "confidence": 0,
                "provider": "dashscope",
                "error": data.get("message", "Unknown error"),
            }

        except Exception as e:
            return {
                "text": "",
                "confidence": 0,
                "provider": "dashscope",
                "error": str(e),
            }

    # ==================== TTS (文字转语音) ====================

    def get_tts_config(self) -> Dict[str, Any]:
        """获取TTS配置，供前端使用"""
        if self.tts_provider == "browser":
            return {
                "provider": "browser",
                "supported": True,
                "language": "zh-CN",
                "voice": "default",
                "rate": 1.0,
                "pitch": 1.0,
                "instructions": "使用浏览器原生Web Speech API",
            }

        return {
            "provider": self.tts_provider,
            "supported": False,
            "instructions": "语音合成服务未配置",
        }

    async def text_to_speech(
        self,
        text: str,
        language: str = "zh-CN",
        voice: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        服务端文字转语音

        Returns:
            {"audio_url": 音频URL, "provider": 提供者} 或 {"instructions": 前端本地合成}
        """
        if self.tts_provider == "browser":
            return {
                "provider": "browser",
                "instructions": "请使用前端Web Speech API的speechSynthesis进行合成",
                "text": text,
                "language": language,
            }

        return {
            "provider": self.tts_provider,
            "text": text,
            "error": "TTS provider not configured",
        }

    # ==================== 语音意图预处理 ====================

    def preprocess_voice_input(self, text: str) -> Dict[str, Any]:
        """
        预处理语音输入
        语音输入特点：更短、更口语化、可能有填充词、语序不同

        Returns:
            {"cleaned_text": 清洗后的文本, "is_short": 是否短句, "intent_hint": 意图提示}
        """
        cleaned = text.strip()

        fillers = ["嗯", "啊", "呃", "那个", "就是", "然后", "对对对", "就是那个"]
        for filler in fillers:
            cleaned = cleaned.replace(filler, " ")
        cleaned = " ".join(cleaned.split())

        is_short = len(cleaned) <= 8

        intent_hint = None
        quick_patterns = {
            "care_water": ["浇水", "浇点水", "该浇水了", "要不要浇水", "喝点水"],
            "care_fertilize": ["施肥", "该施肥了", "加点肥"],
            "health_diagnose": ["黄了", "蔫了", "枯了", "有虫", "不好了", "生病了"],
            "info_identify": ["这是什么", "帮我看看", "认一下", "叫什么"],
            "care_record": ["浇了", "施了", "换盆了", "修了"],
        }

        for intent, patterns in quick_patterns.items():
            for pattern in patterns:
                if pattern in cleaned:
                    intent_hint = intent
                    break
            if intent_hint:
                break

        return {
            "cleaned_text": cleaned,
            "is_short": is_short,
            "intent_hint": intent_hint,
            "original_text": text,
            "preprocessed_at": datetime.now().isoformat(),
        }

    # ==================== 语音交互完整配置 ====================

    def get_voice_config(self) -> Dict[str, Any]:
        """获取语音交互的完整配置"""
        return {
            "stt": self.get_stt_config(),
            "tts": self.get_tts_config(),
            "supported_features": {
                "voice_input": self.stt_provider in ("browser", "dashscope"),
                "voice_output": self.tts_provider in ("browser",),
                "realtime": self.stt_provider == "browser",
            },
            "instructions": {
                "browser": "浏览器端使用Web Speech API，无需额外配置。调用speechRecognition进行语音识别，speechSynthesis进行语音合成。",
                "dashscope": "服务端使用阿里云DashScope，需要配置DASHSCOPE_API_KEY。",
            },
        }
