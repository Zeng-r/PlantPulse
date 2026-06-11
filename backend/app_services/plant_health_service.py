"""
植物有效健康分 — P4 单一派生实现
全站展示分：相册 AI > 植物主表 > 默认 80
"""
from typing import Dict, Any, List, Optional


class PlantHealthService:
    DEFAULT_SCORE = 80
    DEFAULT_STATUS = "healthy"

    def __init__(self, memory_service=None):
        self.memory = memory_service

    @staticmethod
    def status_from_score(score: int) -> str:
        if score >= 70:
            return "healthy"
        if score >= 40:
            return "warning"
        return "critical"

    async def get_effective_health(
        self,
        device_id: str,
        plant_id: str,
        plant: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """取植物有效健康分：优先最新相册 AI 分析，其次植物主表，最后默认 80"""
        if not self.memory:
            return self._default_health()

        latest_album = None
        entries = await self.memory.get_album_entries(device_id, plant_id)
        for entry in entries:
            if entry.get("healthScore") is not None:
                latest_album = entry
                break

        if latest_album:
            score = int(latest_album["healthScore"])
            status = latest_album.get("healthStatus") or self.status_from_score(score)
            return {
                "healthScore": score,
                "healthStatus": status,
                "healthSource": "album",
                "analyzedAt": latest_album.get("timestamp"),
                "issues": latest_album.get("healthIssues") or [],
                "suggestions": latest_album.get("healthSuggestions") or [],
            }

        if plant is None:
            plants = await self.memory.get_plants(device_id, enrich=False)
            plant = next((p for p in plants if p.get("id") == plant_id), {})

        if plant and plant.get("id"):
            score = int(plant.get("healthScore") or self.DEFAULT_SCORE)
            return {
                "healthScore": score,
                "healthStatus": plant.get("healthStatus") or self.status_from_score(score),
                "healthSource": "plant",
                "analyzedAt": plant.get("healthUpdatedAt") or plant.get("updatedAt") or plant.get("addedAt"),
                "issues": plant.get("healthIssues") or [],
                "suggestions": plant.get("healthSuggestions") or [],
            }

        return self._default_health()

    @staticmethod
    def _default_health() -> Dict[str, Any]:
        return {
            "healthScore": PlantHealthService.DEFAULT_SCORE,
            "healthStatus": PlantHealthService.DEFAULT_STATUS,
            "healthSource": "default",
            "analyzedAt": None,
            "issues": [],
            "suggestions": [],
        }

    async def enrich_plant(self, device_id: str, plant: Dict[str, Any]) -> Dict[str, Any]:
        """就地覆盖 healthScore/healthStatus，并附加 effectiveHealth"""
        eh = await self.get_effective_health(device_id, plant.get("id", ""), plant)
        plant["healthScore"] = eh["healthScore"]
        plant["healthStatus"] = eh["healthStatus"]
        plant["healthSource"] = eh["healthSource"]
        if eh.get("analyzedAt"):
            plant["healthAnalyzedAt"] = eh["analyzedAt"]
        plant["effectiveHealth"] = eh
        return plant

    async def enrich_plants(
        self, device_id: str, plants: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        for p in plants:
            await self.enrich_plant(device_id, p)
        return plants
