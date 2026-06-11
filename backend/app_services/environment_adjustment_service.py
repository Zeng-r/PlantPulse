import os
from typing import Dict, Any, Optional
from datetime import datetime


class EnvironmentAdjustmentService:
    def __init__(self, memory_service=None, weather_service=None, care_advice_service=None):
        self.memory_service = memory_service
        self.weather_service = weather_service
        self.care_advice_service = care_advice_service

    async def get_indoor_environment(self, device_id: str) -> Dict[str, Any]:
        if not self.memory_service:
            return self._default_env()
        env = await self.memory_service.get_indoor_environment_stored(device_id)
        if not env:
            return self._default_env()
        return env

    async def update_indoor_environment(self, device_id: str, temperature: Optional[float] = None,
                                         humidity: Optional[float] = None, light_level: Optional[str] = None,
                                         source: str = "manual") -> Dict[str, Any]:
        if not self.memory_service:
            return self._default_env()
        current = await self.memory_service.get_indoor_environment_stored(device_id)
        if not current:
            current = self._default_env()
        if temperature is not None:
            current["temperature"] = temperature
        if humidity is not None:
            current["humidity"] = humidity
        if light_level is not None:
            current["lightLevel"] = light_level
        current["source"] = source
        current["updatedAt"] = datetime.now().isoformat()
        await self.memory_service.set_indoor_environment_stored(device_id, current)
        return current

    async def calculate_adjustments(self, device_id: str, plant_name: str) -> Dict[str, Any]:
        indoor = await self.get_indoor_environment(device_id)
        outdoor = await self._get_outdoor_weather(device_id)

        profile = self._get_plant_profile(plant_name)

        water_adj = 1.0
        fert_adj = 1.0
        suggestions = []
        reasons = []

        temp = indoor.get("temperature")
        humidity = indoor.get("humidity")
        light = indoor.get("lightLevel", "")

        if temp is not None:
            ideal_min, ideal_max = profile.get("tempRange", (15, 30))
            if temp > 30:
                factor = min(0.8, 1.0 - (temp - 30) * 0.02)
                water_adj *= factor
                suggestions.append(f"高温{temp}°C，缩短浇水间隔")
                reasons.append(f"high_temp_{temp}")
            elif temp < 10:
                water_adj *= 1.5
                fert_adj *= 0.0
                suggestions.append(f"低温{temp}°C，减少浇水，暂停施肥")
                reasons.append(f"low_temp_{temp}")
            elif temp < ideal_min:
                water_adj *= 1.2
                suggestions.append(f"温度偏低({temp}°C)，适当减少浇水")
                reasons.append(f"cool_temp_{temp}")

        if humidity is not None:
            if humidity > 80:
                water_adj *= 1.3
                suggestions.append(f"湿度{humidity}%偏高，减少浇水频率，注意防真菌")
                reasons.append(f"high_humidity_{humidity}")
            elif humidity < 30:
                water_adj *= 0.8
                suggestions.append(f"湿度{humidity}%偏低，增加浇水频率")
                reasons.append(f"low_humidity_{humidity}")

        if light == "low" or light == "very_low":
            suggestions.append("光照不足，注意控水防止徒长")
            water_adj *= 1.15
            reasons.append("low_light")
        elif light == "very_high":
            water_adj *= 0.85
            suggestions.append("光照强烈，适当增加浇水")
            reasons.append("high_light")

        if outdoor:
            outdoor_text = outdoor.get("text", "")
            outdoor_humidity = outdoor.get("humidity")
            cloud = outdoor.get("cloud")
            if any(k in outdoor_text for k in ["雨", "阴"]):
                water_adj *= 1.2
                suggestions.append("外部阴雨天，适当减少浇水")
                reasons.append("rainy_outdoor")
            if outdoor_humidity is not None and outdoor_humidity > 85:
                water_adj *= 1.1
                reasons.append("outdoor_humid")

        water_adj = max(0.3, min(2.0, water_adj))
        fert_adj = max(0.0, min(1.5, fert_adj))

        return {
            "waterAdjustment": round(water_adj, 2),
            "fertilizeAdjustment": round(fert_adj, 2),
            "suggestions": suggestions,
            "reason": ", ".join(reasons) if reasons else None,
            "indoorEnvironment": indoor,
        }

    async def _get_outdoor_weather(self, device_id: str) -> Optional[Dict[str, Any]]:
        if not self.memory_service or not self.weather_service:
            return None
        if not self.weather_service.is_configured:
            return None
        try:
            from app_services.service_container import ltm_service
            user_profile = await ltm_service.get_user_profile(device_id)
            city = None
            for line in user_profile.split("\n"):
                if "位置:" in line or "位置：" in line:
                    raw = line.split(":", 1)[-1].split("：", 1)[-1].strip().lstrip("- ")
                    if raw and raw != "(待了解)" and len(raw) >= 2:
                        city = raw
                        break
            if city:
                return await self.weather_service.get_weather_now(city)
        except Exception:
            pass
        return None

    def _get_plant_profile(self, plant_name: str) -> Dict[str, Any]:
        profiles = {
            "绿萝": {"tempRange": (15, 28), "humRange": (50, 70)},
            "吊兰": {"tempRange": (15, 25), "humRange": (40, 60)},
            "多肉": {"tempRange": (10, 30), "humRange": (30, 50)},
            "龟背竹": {"tempRange": (18, 30), "humRange": (50, 70)},
            "猪笼草": {"tempRange": (20, 30), "humRange": (60, 80)},
        }
        name = plant_name or ""
        for key, profile in profiles.items():
            if key in name:
                return profile
        return {"tempRange": (15, 30), "humRange": (40, 70)}

    def _default_env(self) -> Dict[str, Any]:
        return {
            "temperature": None,
            "humidity": None,
            "lightLevel": None,
            "source": "manual",
            "updatedAt": datetime.now().isoformat(),
        }
