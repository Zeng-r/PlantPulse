"""
TTS 语音合成服务
使用通义千问 TTS 模型 (qwen-tts-2025-05-22) 将文本转为语音
"""
import aiohttp
import os
import base64
from typing import Optional


class TTSService:
    def __init__(self):
        self.api_key = os.getenv("TTS_API_KEY", "") or os.getenv("DASHSCOPE_API_KEY", "")
        self.model = "qwen-tts-2025-05-22"
        self.api_url = "https://dashscope.aliyuncs.com/api/v1/services/aigc/multimodal-generation/generation"

    async def synthesize(self, text: str, voice: str = "Cherry") -> Optional[str]:
        """将文本转为语音，返回 base64 编码的音频 data URL"""
        if not text or not text.strip():
            return None

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": self.model,
            "input": {
                "text": text.strip()
            },
            "parameters": {
                "voice": voice,
                "format": "mp3",
            }
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(
                    self.api_url, json=payload, headers=headers,
                    timeout=aiohttp.ClientTimeout(total=30)
                ) as resp:
                    if resp.status == 200:
                        result = await resp.json()
                        audio_url = result.get("output", {}).get("audio", {}).get("url", "")
                        if audio_url:
                            audio_b64 = await self._download_audio(audio_url)
                            if audio_b64:
                                return audio_b64
                        # 有些情况下 data 直接嵌在响应中
                        audio_data = result.get("output", {}).get("audio", {}).get("data", "")
                        if audio_data and audio_data.startswith("data:audio"):
                            return audio_data
                        print(f"[TTS] 响应中未找到音频 URL")
                        return None
                    else:
                        error_text = await resp.text()
                        print(f"[TTS] API 错误 ({resp.status}): {error_text[:300]}")
                        return None
        except Exception as e:
            print(f"[TTS] 请求异常: {e}")
            return None

    async def _download_audio(self, url: str) -> Optional[str]:
        """下载音频 URL 并转为 base64 data URL"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                    if resp.status == 200:
                        audio_bytes = await resp.read()
                        # 根据 URL 判断格式，默认 wav
                        fmt = "wav"
                        if ".mp3" in url:
                            fmt = "mp3"
                        elif ".wav" in url:
                            fmt = "wav"
                        b64 = base64.b64encode(audio_bytes).decode("utf-8")
                        return f"data:audio/{fmt};base64,{b64}"
                    else:
                        print(f"[TTS] 音频下载失败: HTTP {resp.status}")
        except Exception as e:
            print(f"[TTS] 音频下载异常: {e}")
        return None


# 模块级单例
tts_service = TTSService()
