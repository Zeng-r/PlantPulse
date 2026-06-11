"""
主动天气预警服务 - 心跳任务检测天气变化并主动推送提醒
参考PPT幻灯片3：主动（定时、心跳）
参考HEARTBEAT.md：天气突变主动提醒

功能：
1. 定时检查用户所在城市的天气
2. 检测极端天气（暴雨/高温/寒潮/大风）
3. 生成植物保护建议
4. 推送预警到提醒系统
5. 记录预警到每日日志和MEMORY.md
"""

import os
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta


class WeatherAlertService:
    """主动天气预警服务"""

    ALERT_COOLDOWN_HOURS = 6

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self._last_alerts: Dict[str, Dict[str, datetime]] = {}

    def _device_dir(self, device_id: str) -> str:
        return os.path.join(self.base_dir, device_id)

    # ==================== 天气异常检测 ====================

    def detect_weather_alerts(
        self,
        weather_data: Dict[str, Any],
        air_quality: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        检测天气异常，返回预警列表

        每个预警: {
            "type": alert_type,
            "level": "warning" | "urgent",
            "title": 预警标题,
            "message": 预警消息,
            "plant_advice": 植物保护建议,
        }
        """
        alerts = []
        weather = weather_data or {}

        try:
            temp = float(weather.get("temp", 0))
        except (TypeError, ValueError):
            temp = None

        try:
            humidity = float(weather.get("humidity", 0))
        except (TypeError, ValueError):
            humidity = None

        text = weather.get("text", "")

        try:
            wind_scale = float(weather.get("windScale", 0))
        except (TypeError, ValueError):
            wind_scale = None

        if temp is not None and temp >= 38:
            alerts.append({
                "type": "extreme_heat",
                "level": "urgent",
                "title": "极端高温预警",
                "message": f"当前气温{temp}°C，已达极端高温标准",
                "plant_advice": "立即将植物移至阴凉处，避免任何阳光直射。暂停浇水直至傍晚，可在周围喷水降温增湿。",
            })
        elif temp is not None and temp >= 35:
            alerts.append({
                "type": "high_heat",
                "level": "warning",
                "title": "高温预警",
                "message": f"当前气温{temp}°C，需注意植物防暑",
                "plant_advice": "喜阴植物移至室内或遮阴处，早晚浇水避免正午高温。多肉和仙人掌注意通风。",
            })
        elif temp is not None and temp >= 30:
            alerts.append({
                "type": "warm_weather",
                "level": "warning",
                "title": "较高温提醒",
                "message": f"当前气温{temp}°C，注意养护调整",
                "plant_advice": "避开正午浇水，早晚时段为宜。喜阴植物注意遮阴。",
            })

        if temp is not None and temp <= -5:
            alerts.append({
                "type": "extreme_cold",
                "level": "urgent",
                "title": "严寒预警",
                "message": f"当前气温{temp}°C，已达严寒标准",
                "plant_advice": "所有不耐寒植物必须移入室内！室外植物用保温膜或旧布覆盖。绝对不要浇水。",
            })
        elif temp is not None and temp <= 0:
            alerts.append({
                "type": "freeze",
                "level": "warning",
                "title": "冰冻预警",
                "message": f"当前气温{temp}°C，有结冰风险",
                "plant_advice": "热带植物和多肉移入室内，减少浇水频率。室外植物注意覆盖保温。",
            })
        elif temp is not None and temp <= 5:
            alerts.append({
                "type": "cold",
                "level": "warning",
                "title": "低温预警",
                "message": f"当前气温{temp}°C，注意防寒",
                "plant_advice": "不耐寒植物移到温暖处，减少浇水。夜间关窗避免冷风直吹。",
            })
        elif temp is not None and temp <= 10:
            alerts.append({
                "type": "cool_weather",
                "level": "warning",
                "title": "偏低温提醒",
                "message": f"当前气温{temp}°C，注意调整养护",
                "plant_advice": "热带植物注意保温，适当减少浇水频率。",
            })

        if "暴雨" in text or "大暴雨" in text:
            alerts.append({
                "type": "heavy_rain",
                "level": "urgent",
                "title": "暴雨预警",
                "message": f"当前天气: {text}",
                "plant_advice": "将室外盆栽移入室内或遮雨处，检查花盆排水孔是否通畅。阳台植物注意防风。",
            })
        elif "大雨" in text:
            alerts.append({
                "type": "rain",
                "level": "warning",
                "title": "大雨提醒",
                "message": f"当前天气: {text}",
                "plant_advice": "室外植物注意排水防涝，暂停浇水。多肉植物特别注意防雨。",
            })

        if "雪" in text and temp is not None and temp <= 0:
            alerts.append({
                "type": "snow",
                "level": "warning",
                "title": "降雪预警",
                "message": f"当前天气: {text}，气温{temp}°C",
                "plant_advice": "室外植物用保温材料覆盖，室内植物远离窗户。不要浇水也不要施肥。",
            })

        if wind_scale is not None and wind_scale >= 8:
            alerts.append({
                "type": "strong_wind",
                "level": "warning",
                "title": "大风预警",
                "message": f"当前风力{int(wind_scale)}级",
                "plant_advice": "高株植物和阳台花盆移至避风处，避免被风吹倒。检查花盆稳固性。",
            })

        if humidity is not None and humidity > 75:
            alerts.append({
                "type": "high_humidity",
                "level": "warning",
                "title": "高湿提醒",
                "message": f"当前湿度{int(humidity)}%",
                "plant_advice": "减少浇水频率，加强通风防止真菌感染。多肉植物特别注意控水。",
            })
        elif humidity is not None and humidity < 30:
            alerts.append({
                "type": "dry",
                "level": "warning",
                "title": "干燥提醒",
                "message": f"当前湿度{int(humidity)}%",
                "plant_advice": "适当增加浇水频率，喜湿植物可喷雾增湿。注意空气干燥可能导致叶尖干枯。",
            })

        if "雾" in text or "霾" in text:
            alerts.append({
                "type": "fog",
                "level": "warning",
                "title": "雾/霾天提醒",
                "message": f"当前天气: {text}",
                "plant_advice": "空气水分充足，减少浇水。不宜施肥，雾天吸收效率低。",
            })

        if "阴" in text and temp is not None and temp < 25:
            alerts.append({
                "type": "cloudy",
                "level": "warning",
                "title": "阴天提醒",
                "message": f"当前天气: {text}",
                "plant_advice": "喜阳植物注意补光，适当减少浇水。",
            })

        if air_quality:
            try:
                aqi = int(air_quality.get("aqi", 0))
            except (TypeError, ValueError):
                aqi = 0
            if aqi > 200:
                alerts.append({
                    "type": "bad_air",
                    "level": "urgent",
                    "title": "严重空气污染预警",
                    "message": f"当前AQI={aqi}，空气质量严重污染",
                    "plant_advice": "将所有植物移入室内，关闭门窗。不要在室外进行任何养护操作。",
                })
            elif aqi > 150:
                alerts.append({
                    "type": "poor_air",
                    "level": "warning",
                    "title": "空气污染提醒",
                    "message": f"当前AQI={aqi}，空气质量较差",
                    "plant_advice": "敏感植物建议移入室内，减少开窗通风时间。",
                })

        return alerts

    # ==================== 预警去重 ====================

    def _should_send_alert(self, device_id: str, alert_type: str) -> bool:
        """检查是否应该发送预警（冷却时间内不重复发送）"""
        if device_id not in self._last_alerts:
            self._last_alerts[device_id] = {}

        last_time = self._last_alerts[device_id].get(alert_type)
        if last_time and datetime.now() - last_time < timedelta(hours=self.ALERT_COOLDOWN_HOURS):
            return False

        return True

    def _mark_alert_sent(self, device_id: str, alert_type: str):
        """标记预警已发送"""
        if device_id not in self._last_alerts:
            self._last_alerts[device_id] = {}
        self._last_alerts[device_id][alert_type] = datetime.now()

    # ==================== 预警生成与推送 ====================

    async def check_and_generate_alerts(
        self,
        device_id: str,
        user_location: str,
        weather_service: Any,
        memory_service: Any,
    ) -> List[Dict[str, Any]]:
        """
        检查天气并生成预警提醒
        返回新生成的提醒列表
        """
        if not user_location or not weather_service.is_configured:
            return []

        weather_result = await weather_service.get_weather_for_plant(user_location)
        weather_data = weather_result.get("weather")
        air_quality = weather_result.get("airQuality")

        if not weather_data:
            return []

        all_alerts = self.detect_weather_alerts(weather_data, air_quality)

        new_alerts = []
        for alert in all_alerts:
            if not self._should_send_alert(device_id, alert["type"]):
                continue

            level_icon = "🔴" if alert["level"] == "urgent" else "🟡"
            content = f"{level_icon} **{alert['title']}**\n\n{alert['message']}\n\n🌿 **植物保护建议**：{alert['plant_advice']}"

            await memory_service.add_conversation(
                device_id=device_id,
                role="assistant",
                content=content,
            )

            new_alerts.append(alert)
            self._mark_alert_sent(device_id, alert["type"])

        return new_alerts

    # ==================== 用户位置提取 ====================

    async def get_user_location(self, device_id: str, ltm_service: Any) -> Optional[str]:
        """从长期记忆中获取用户位置"""
        profile = await ltm_service.get_user_profile(device_id)
        for line in profile.split("\n"):
            if "位置:" in line or "位置：" in line:
                location = line.split(":", 1)[-1].split("：", 1)[-1].strip().lstrip("- ")
                if location and location != "(待了解)":
                    return location
        return None

    # ==================== 记录预警到记忆 ====================

    async def record_alert_to_memory(
        self,
        device_id: str,
        alerts: List[Dict[str, Any]],
        ltm_service: Any,
    ):
        """将预警记录写入每日日志和MEMORY.md"""
        if not alerts:
            return

        from app_services.long_term_memory_service import LongTermMemoryService

        alert_summary = ", ".join(a["title"] for a in alerts)
        await ltm_service.write_daily_log(
            device_id,
            f"**天气预警**: {alert_summary}"
        )

        if any(a["level"] == "urgent" for a in alerts):
            await ltm_service.add_to_memory_index(
                device_id, "养护经验",
                f"天气预警触发: {alert_summary[:100]}"
            )

    # ==================== 批量检查所有设备 ====================

    async def check_all_devices(
        self,
        device_ids: List[str],
        ltm_service: Any,
        memory_service: Any,
        weather_service: Any,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """对所有设备执行天气预警检查"""
        results = {}
        for device_id in device_ids:
            try:
                location = await self.get_user_location(device_id, ltm_service)
                if not location:
                    continue

                alerts = await self.check_and_generate_alerts(
                    device_id, location, weather_service, memory_service
                )
                if alerts:
                    await self.record_alert_to_memory(device_id, alerts, ltm_service)
                    results[device_id] = alerts
            except Exception as e:
                print(f"[WeatherAlert] 设备 {device_id} 检查失败: {e}")

        return results
