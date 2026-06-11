"""
每日定时统计服务 - 每日生成养护统计摘要并更新记忆
参考PPT幻灯片34：统计摘要每日定时定期更新

功能：
1. 统计养护操作频率（浇水/施肥/换盆次数）
2. 统计植物健康趋势
3. 统计用户互动模式
4. 生成统计摘要写入MEMORY.md
5. 更新用户画像的行为阶段数据
"""

import os
import json
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import Counter


class DailyStatsService:
    """每日定时统计服务"""

    def __init__(self, base_dir: str):
        self.base_dir = base_dir

    def _device_dir(self, device_id: str) -> str:
        return os.path.join(self.base_dir, device_id)

    # ==================== 养护操作统计 ====================

    def compute_care_stats(
        self,
        care_records: List[Dict[str, Any]],
        plants: List[Dict[str, Any]],
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        计算最近N天的养护操作统计

        Returns:
            {
                "total_actions": 总操作次数,
                "water_count": 浇水次数,
                "fertilize_count": 施肥次数,
                "repot_count": 换盆次数,
                "active_plants": 活跃植物数,
                "per_plant": {plant_name: {"water": n, "fertilize": n}},
                "streak_days": 连续养护天数,
                "avg_daily_actions": 日均操作次数,
            }
        """
        now = datetime.now()
        cutoff = now - timedelta(days=days)

        recent_records = []
        for r in care_records:
            ts = r.get("timestamp", "")
            if not ts:
                continue
            try:
                record_time = datetime.fromisoformat(ts)
                if record_time >= cutoff:
                    recent_records.append(r)
            except ValueError:
                continue

        water_count = sum(1 for r in recent_records if r.get("action") == "water")
        fertilize_count = sum(1 for r in recent_records if r.get("action") == "fertilize")
        repot_count = sum(1 for r in recent_records if r.get("action") == "repot")

        plant_map = {p.get("id", ""): p.get("name", "未知") for p in plants}
        per_plant: Dict[str, Dict[str, int]] = {}
        for r in recent_records:
            pid = r.get("plantId", "")
            pname = plant_map.get(pid, "未知")
            if pname not in per_plant:
                per_plant[pname] = {"water": 0, "fertilize": 0, "repot": 0}
            action = r.get("action", "")
            if action in per_plant[pname]:
                per_plant[pname][action] += 1

        active_plant_ids = set(r.get("plantId", "") for r in recent_records)
        active_plants = len(active_plant_ids)

        streak_days = self._compute_streak(care_records)
        avg_daily = round(len(recent_records) / days, 1) if days > 0 else 0

        return {
            "total_actions": len(recent_records),
            "water_count": water_count,
            "fertilize_count": fertilize_count,
            "repot_count": repot_count,
            "active_plants": active_plants,
            "per_plant": per_plant,
            "streak_days": streak_days,
            "avg_daily_actions": avg_daily,
            "period_days": days,
        }

    def _compute_streak(self, care_records: List[Dict[str, Any]]) -> int:
        """计算连续养护天数"""
        if not care_records:
            return 0

        dates = set()
        for r in care_records:
            ts = r.get("timestamp", "")
            if not ts:
                continue
            try:
                dates.add(datetime.fromisoformat(ts).date())
            except ValueError:
                continue

        if not dates:
            return 0

        streak = 0
        check_date = datetime.now().date()
        while check_date in dates:
            streak += 1
            check_date -= timedelta(days=1)

        return streak

    # ==================== 健康趋势统计 ====================

    def compute_health_trend(
        self,
        memory_index_content: str,
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        从MEMORY.md中分析健康趋势
        统计常见症状和问题类型
        """
        symptom_keywords = {
            "叶子发黄": ["发黄", "黄叶", "变黄"],
            "烂根": ["烂根", "根部腐烂", "根腐"],
            "虫害": ["有虫", "虫子", "蚜虫", "红蜘蛛", "介壳虫"],
            "枯萎": ["枯萎", "萎蔫", "干枯"],
            "掉叶": ["掉叶", "落叶", "叶子掉"],
            "不开花": ["不开花", "不结花"],
            "长斑": ["长斑", "黑斑", "褐斑"],
        }

        symptom_counts: Dict[str, int] = {}
        for symptom, keywords in symptom_keywords.items():
            count = 0
            for kw in keywords:
                count += memory_index_content.count(kw)
            if count > 0:
                symptom_counts[symptom] = count

        total_symptoms = sum(symptom_counts.values())
        top_symptoms = sorted(symptom_counts.items(), key=lambda x: -x[1])[:5]

        return {
            "total_symptom_mentions": total_symptoms,
            "top_symptoms": top_symptoms,
            "health_trend": "需关注" if total_symptoms > 10 else ("正常" if total_symptoms > 0 else "良好"),
        }

    # ==================== 互动模式统计 ====================

    def compute_interaction_stats(
        self,
        conversation_history: List[Dict[str, Any]],
        days: int = 30,
    ) -> Dict[str, Any]:
        """统计用户互动模式"""
        now = datetime.now()
        cutoff = now - timedelta(days=days)

        recent_msgs = []
        for msg in conversation_history:
            ts = msg.get("timestamp", "")
            if not ts:
                continue
            try:
                msg_time = datetime.fromisoformat(ts)
                if msg_time >= cutoff and msg.get("role") == "user":
                    recent_msgs.append(msg)
            except ValueError:
                continue

        if not recent_msgs:
            return {"total_messages": 0, "avg_daily_messages": 0, "peak_day": None}

        day_counts: Dict[str, int] = {}
        for msg in recent_msgs:
            ts = msg.get("timestamp", "")
            try:
                day = datetime.fromisoformat(ts).strftime("%Y-%m-%d")
                day_counts[day] = day_counts.get(day, 0) + 1
            except ValueError:
                continue

        avg_daily = round(len(recent_msgs) / days, 1)
        peak_day = max(day_counts.items(), key=lambda x: x[1]) if day_counts else (None, 0)

        return {
            "total_messages": len(recent_msgs),
            "avg_daily_messages": avg_daily,
            "peak_day": peak_day[0],
            "peak_day_count": peak_day[1],
            "active_days": len(day_counts),
        }

    # ==================== 统计摘要生成 ====================

    def generate_summary(self, care_stats: Dict, health_trend: Dict, interaction_stats: Dict) -> str:
        """生成可读的统计摘要文本"""
        parts = [f"## {datetime.now().strftime('%Y-%m-%d')} 养护统计摘要"]

        parts.append(f"- 养护操作: {care_stats['total_actions']}次(浇水{care_stats['water_count']}次, "
                      f"施肥{care_stats['fertilize_count']}次, 换盆{care_stats['repot_count']}次)")
        parts.append(f"- 连续养护: {care_stats['streak_days']}天")
        parts.append(f"- 日均操作: {care_stats['avg_daily_actions']}次")
        parts.append(f"- 活跃植物: {care_stats['active_plants']}株")

        if care_stats.get("per_plant"):
            top_plants = sorted(care_stats["per_plant"].items(),
                                key=lambda x: sum(x[1].values()), reverse=True)[:3]
            for pname, actions in top_plants:
                total = sum(actions.values())
                parts.append(f"  - {pname}: {total}次操作")

        parts.append(f"- 健康趋势: {health_trend['health_trend']}")
        if health_trend.get("top_symptoms"):
            for symptom, count in health_trend["top_symptoms"][:3]:
                parts.append(f"  - {symptom}: {count}次")

        parts.append(f"- 互动: {interaction_stats['total_messages']}条消息, "
                      f"日均{interaction_stats['avg_daily_messages']}条")

        return "\n".join(parts)

    # ==================== 持久化统计结果 ====================

    async def save_stats_to_memory(
        self,
        device_id: str,
        summary_text: str,
        care_stats: Dict,
    ) -> str:
        """将统计结果保存到记忆文件"""
        stats_dir = os.path.join(self._device_dir(device_id), "stats")
        os.makedirs(stats_dir, exist_ok=True)

        today = datetime.now().strftime("%Y-%m-%d")
        stats_path = os.path.join(stats_dir, f"{today}.json")
        stats_data = {
            "date": today,
            "care_stats": care_stats,
            "summary": summary_text,
            "generated_at": datetime.now().isoformat(),
        }
        with open(stats_path, "w", encoding="utf-8") as f:
            json.dump(stats_data, f, ensure_ascii=False, indent=2)

        daily_dir = os.path.join(self._device_dir(device_id), "daily")
        os.makedirs(daily_dir, exist_ok=True)
        daily_path = os.path.join(daily_dir, f"{today}.md")
        with open(daily_path, "a", encoding="utf-8") as f:
            f.write(f"\n{summary_text}\n")

        return stats_path

    # ==================== 完整统计流程 ====================

    async def run_daily_stats(
        self,
        device_id: str,
        care_records: List[Dict[str, Any]],
        plants: List[Dict[str, Any]],
        conversation_history: List[Dict[str, Any]],
        memory_index_content: str = "",
    ) -> Dict[str, Any]:
        """执行完整的每日统计流程"""
        care_stats = self.compute_care_stats(care_records, plants)
        health_trend = self.compute_health_trend(memory_index_content)
        interaction_stats = self.compute_interaction_stats(conversation_history)

        summary = self.generate_summary(care_stats, health_trend, interaction_stats)
        stats_path = await self.save_stats_to_memory(device_id, summary, care_stats)

        return {
            "care_stats": care_stats,
            "health_trend": health_trend,
            "interaction_stats": interaction_stats,
            "summary": summary,
            "stats_file": stats_path,
        }

    async def run_daily_stats_all_devices(
        self,
        device_ids: List[str],
        memories: Dict[str, Dict[str, Any]],
        memory_service: Any = None,
    ) -> Dict[str, Dict[str, Any]]:
        """对所有设备执行每日统计"""
        results = {}
        for device_id in device_ids:
            try:
                memory = memories.get(device_id, {})
                memory_index_path = os.path.join(self._device_dir(device_id), "MEMORY.md")
                memory_index_content = ""
                if os.path.exists(memory_index_path):
                    with open(memory_index_path, "r", encoding="utf-8") as f:
                        memory_index_content = f.read()

                if memory_service:
                    conversation_history = await memory_service.get_conversation_history(device_id, limit=50)
                else:
                    conversation_history = memory.get("conversationHistory", [])
                result = await self.run_daily_stats(
                    device_id=device_id,
                    care_records=memory.get("careRecords", []),
                    plants=memory.get("plants", []),
                    conversation_history=conversation_history,
                    memory_index_content=memory_index_content,
                )
                results[device_id] = result
            except Exception as e:
                results[device_id] = {"status": "error", "error": str(e)}

        return results
