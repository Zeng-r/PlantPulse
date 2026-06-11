from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import asyncio
import json
import os

from app_services.alert_policy_service import ALERT_POLICY


class ActivePushService:
    """主动推送服务 - 实现用户长期未养护关心和浇水频率异常预警"""

    INACTIVE_THRESHOLD_HOURS = int(ALERT_POLICY["push_no_care_hours"])
    INACTIVE_CHECK_INTERVAL_HOURS = 6
    WATERING_FREQUENCY_THRESHOLD_HOURS = int(ALERT_POLICY["push_rapid_water_window_hours"])
    WATERING_EXCESS_THRESHOLD = int(ALERT_POLICY["push_rapid_water_count"])

    def __init__(self, base_dir: str, memory_service=None):
        self.base_dir = base_dir
        self.memory_service = memory_service
        self._last_push_times: Dict[str, datetime] = {}
        self._push_history: Dict[str, List[Dict[str, Any]]] = {}

    async def check_and_push_all_devices(self):
        """检查所有设备并推送提醒"""
        if not self.memory_service:
            return
        
        device_ids = await self.memory_service.get_all_device_ids()
        for device_id in device_ids:
            await self.check_single_device(device_id)

    async def check_single_device(self, device_id: str):
        """检查单个设备的推送需求"""
        memory = await self.memory_service.get_memory(device_id)
        
        await self._check_inactive_care(device_id, memory)
        
        await self._check_watering_frequency(device_id, memory)

    async def _check_inactive_care(self, device_id: str, memory: Dict[str, Any]):
        """检查用户是否长期未养护"""
        now = datetime.now()
        last_push = self._last_push_times.get(f"inactive_{device_id}")
        if last_push and (now - last_push).total_seconds() < self.INACTIVE_CHECK_INTERVAL_HOURS * 3600:
            return

        care_records = memory.get("careRecords", [])
        if not care_records:
            return

        last_care_time = None
        for record in care_records:
            record_time = record.get("timestamp")
            if record_time:
                try:
                    record_dt = datetime.fromisoformat(record_time)
                    if not last_care_time or record_dt > last_care_time:
                        last_care_time = record_dt
                except (ValueError, TypeError):
                    pass

        if last_care_time:
            hours_since_last_care = (now - last_care_time).total_seconds() / 3600
            if hours_since_last_care >= self.INACTIVE_THRESHOLD_HOURS:
                await self._send_inactive_notification(device_id, hours_since_last_care)

    async def _check_watering_frequency(self, device_id: str, memory: Dict[str, Any]):
        """检查浇水频率异常"""
        plants = memory.get("plants", [])
        care_records = memory.get("careRecords", [])
        
        if not plants or not care_records:
            return

        now = datetime.now()
        plant_watering_counts: Dict[str, List[datetime]] = {}
        
        for record in care_records:
            if record.get("action") == "water":
                plant_id = record.get("plantId")
                timestamp = record.get("timestamp")
                if plant_id and timestamp:
                    try:
                        dt = datetime.fromisoformat(timestamp)
                        if plant_id not in plant_watering_counts:
                            plant_watering_counts[plant_id] = []
                        plant_watering_counts[plant_id].append(dt)
                    except (ValueError, TypeError):
                        pass

        for plant in plants:
            plant_id = plant.get("id")
            plant_name = plant.get("name", "植物")
            waterings = plant_watering_counts.get(plant_id, [])
            
            if len(waterings) >= self.WATERING_EXCESS_THRESHOLD:
                waterings.sort(reverse=True)
                recent_waterings = waterings[:self.WATERING_EXCESS_THRESHOLD]
                time_diff = (recent_waterings[0] - recent_waterings[-1]).total_seconds() / 3600
                
                if time_diff <= self.WATERING_FREQUENCY_THRESHOLD_HOURS:
                    push_key = f"watering_{device_id}_{plant_id}"
                    last_push = self._last_push_times.get(push_key)
                    if last_push and (now - last_push).total_seconds() < 6 * 3600:
                        continue
                    await self._send_watering_alert(device_id, plant_name, len(recent_waterings), time_diff)
                    self._last_push_times[push_key] = now

    async def _send_inactive_notification(self, device_id: str, hours_inactive: float):
        """发送长期未养护提醒"""
        message = self._generate_inactive_message(hours_inactive)
        await self._push_to_memory(device_id, "inactive_care", message)
        self._last_push_times[f"inactive_{device_id}"] = datetime.now()

    async def _send_watering_alert(self, device_id: str, plant_name: str, count: int, hours_diff: float):
        """发送浇水频率异常警告"""
        message = self._generate_watering_alert(plant_name, count, hours_diff)
        memory = await self.memory_service.get_memory(device_id)
        recent = memory.get("activePushes", [])[-5:]
        if any(p.get("type") == "watering_frequency" and plant_name in p.get("message", "") for p in recent):
            return
        await self._push_to_memory(device_id, "watering_frequency", message)

    def _generate_inactive_message(self, hours_inactive: float) -> str:
        """生成长期未养护消息"""
        if hours_inactive < 48:
            return f"已经{int(hours_inactive)}小时没有照顾你的植物啦，它们在等你哦~"
        elif hours_inactive < 168:
            days = int(hours_inactive / 24)
            return f"已经{days}天没有养护记录了，记得给植物浇水施肥哦！"
        else:
            days = int(hours_inactive / 24)
            return f"哇，已经{days}天没来看你的植物了，它们想念你了！记得来看看它们~"

    def _generate_watering_alert(self, plant_name: str, count: int, hours_diff: float) -> str:
        """生成浇水频率异常消息"""
        return f"⚠️ 注意：你在过去{int(hours_diff)}小时内给「{plant_name}」浇水了{count}次，过于频繁的浇水可能导致根部腐烂哦！建议减少浇水频率。"

    async def _push_to_memory(self, device_id: str, push_type: str, message: str):
        """推送消息到记忆系统"""
        if not self.memory_service:
            return

        push_record = {
            "type": push_type,
            "message": message,
            "timestamp": datetime.now().isoformat(),
            "read": False
        }

        await self.memory_service.append_active_push(device_id, push_record)

        await self.memory_service.add_conversation(
            device_id=device_id,
            role="system",
            content=message,
            session_id=None
        )

    async def get_unread_pushes(self, device_id: str) -> List[Dict[str, Any]]:
        """获取未读推送消息"""
        pushes = await self.memory_service.get_active_pushes(device_id)
        return [p for p in pushes if not p.get("read")]

    async def mark_pushes_read(self, device_id: str):
        """标记所有推送为已读"""
        pushes = await self.memory_service.get_active_pushes(device_id)
        for push in pushes:
            push["read"] = True
        await self.memory_service.set_active_pushes(device_id, pushes)
