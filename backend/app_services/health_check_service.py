import os
import json
import re
import httpx
from typing import Dict, Any, List, Optional
from datetime import datetime
from uuid import uuid4


class HealthCheckService:
    def __init__(self, llm_service=None, memory_service=None, calendar_event_service=None):
        self.llm_service = llm_service
        self.memory_service = memory_service
        self.calendar_event_service = calendar_event_service
        self._api_key = os.getenv("DASHSCOPE_API_KEY", "")
        self._vl_model = os.getenv("HEALTH_VL_MODEL", "qwen3.5-omni-plus")

    async def analyze_health(
        self, device_id: str, plant_id: str, image_base64: str, source: str = "health_check"
    ) -> Dict[str, Any]:
        now = datetime.now()
        plant_name = ""
        previous_snapshots = []

        if self.memory_service:
            memory = await self.memory_service.get_memory(device_id)
            plants = memory.get("plants", [])
            for p in plants:
                if p.get("id") == plant_id:
                    plant_name = p.get("name", "")
                    break
            previous_snapshots = await self.memory_service.get_health_snapshots(device_id, plant_id)

        analysis = await self._analyze_with_llm(plant_name, image_base64, previous_snapshots)

        health_score = analysis.get("healthScore", 80)
        if health_score > 100:
            health_score = 100
        if health_score < 0:
            health_score = 0

        if health_score >= 70:
            health_status = "healthy"
        elif health_score >= 40:
            health_status = "warning"
        else:
            health_status = "critical"

        trend = self._compute_trend(previous_snapshots, health_score)

        snapshot = {
            "id": f"hs_{uuid4().hex[:12]}",
            "plantId": plant_id,
            "date": now.strftime("%Y-%m-%d"),
            "healthScore": health_score,
            "healthStatus": health_status,
            "issues": analysis.get("issues", []),
            "suggestions": analysis.get("suggestions", []),
            "trend": trend,
            "source": source,
            "createdAt": now.isoformat(),
        }

        if self.memory_service:
            await self.memory_service.add_health_snapshot(device_id, snapshot)
            await self.memory_service.sync_plant_health_score(
                device_id, plant_id, health_score, health_status,
                health_issues=analysis.get("issues", []),
                health_suggestions=analysis.get("suggestions", []),
            )

            if health_status in ("warning", "critical"):
                await self._create_health_reminder(device_id, plant_id, plant_name, snapshot)

        return snapshot

    def _normalize_image_base64(self, image_base64: str) -> str:
        if image_base64 and image_base64.startswith("data:") and "," in image_base64:
            return image_base64.split(",", 1)[1]
        return image_base64

    async def _analyze_with_llm(self, plant_name: str, image_base64: str, previous_snapshots: List) -> Dict[str, Any]:
        if not self._api_key:
            return {"healthScore": 80, "issues": [], "suggestions": []}

        image_base64 = self._normalize_image_base64(image_base64)

        prev_info = ""
        if previous_snapshots:
            last = previous_snapshots[-1]
            prev_info = f"\n上次检测(score={last.get('healthScore', '?')}, issues={last.get('issues', [])})"

        text_prompt = f"""分析这株植物的图片，判断其健康状态。植物品种: {plant_name}{prev_info}

请返回JSON格式:
{{"healthScore": 0-100, "issues": ["问题1","问题2"], "suggestions": ["建议1","建议2"]}}

健康评分标准: 90-100非常健康, 70-89轻微问题, 40-69明显问题, 0-39严重问题。
常见问题: 黄叶、徒长、萎蔫、病斑、虫害、缺光、水多、水少等。
只返回JSON，不要其他内容。"""

        try:
            messages = [
                {
                    "role": "user",
                    "content": [
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"}},
                        {"type": "text", "text": text_prompt},
                    ],
                }
            ]
            payload = {
                "model": self._vl_model,
                "messages": messages,
            }
            headers = {
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            }
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()

            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
            json_match = re.search(r'\{[\s\S]*\}', content)
            if json_match:
                result = json.loads(json_match.group())
                return {
                    "healthScore": int(result.get("healthScore", 80)),
                    "issues": result.get("issues", []),
                    "suggestions": result.get("suggestions", []),
                }
        except Exception as e:
            print(f"[HealthCheck] VL模型调用失败: {e}")
        return {"healthScore": 80, "issues": [], "suggestions": []}

    def _compute_trend(self, previous_snapshots: List, current_score: int) -> str:
        if not previous_snapshots:
            return "initial"
        last_score = previous_snapshots[-1].get("healthScore", 80)
        diff = current_score - last_score
        if diff > 5:
            return "improving"
        elif diff < -5:
            return "declining"
        return "stable"

    async def _create_health_reminder(self, device_id: str, plant_id: str, plant_name: str, snapshot: Dict):
        if not self.calendar_event_service:
            return
        issues_str = "、".join(snapshot.get("issues", []))
        message = f"⚠️ {plant_name}健康异常: {issues_str or '请检查植物状态'}"
        event_data = {
            "title": f"健康检查 {plant_name}",
            "eventTime": datetime.now().isoformat(),
            "repeatType": "none",
            "repeatInterval": 1,
            "plantId": plant_id,
            "plantName": plant_name,
            "action": "health_check",
            "priority": "high",
            "notes": message,
        }
        await self.calendar_event_service.create_event(device_id, event_data)

    async def get_health_history(self, device_id: str, plant_id: str) -> List[Dict[str, Any]]:
        if not self.memory_service:
            return []
        snapshots = await self.memory_service.get_health_snapshots(device_id, plant_id)
        result = []
        for i, s in enumerate(snapshots):
            entry = dict(s)
            if i > 0 and "trend" not in entry:
                prev_score = snapshots[i - 1].get("healthScore", 80)
                entry["trend"] = self._compute_trend(snapshots[:i], entry.get("healthScore", 80))
            elif i == 0 and "trend" not in entry:
                entry["trend"] = "initial"
            result.append(entry)
        return result

    async def get_health_trend(self, device_id: str, plant_id: str) -> Dict[str, Any]:
        snapshots = await self.get_health_history(device_id, plant_id)
        if not snapshots:
            return {"plantId": plant_id, "snapshots": [], "trendDirection": None, "avgScore": None}
        scores = [s.get("healthScore", 0) for s in snapshots]
        avg_score = sum(scores) / len(scores)
        trend_direction = "stable"
        if len(scores) >= 2:
            recent = scores[-3:] if len(scores) >= 3 else scores
            if recent[-1] > recent[0] + 5:
                trend_direction = "improving"
            elif recent[-1] < recent[0] - 5:
                trend_direction = "declining"
        return {
            "plantId": plant_id,
            "snapshots": snapshots,
            "trendDirection": trend_direction,
            "avgScore": round(avg_score, 1),
        }
