"""
养护日历与报告服务 - 生成养护日历和统计报告
参考PPT幻灯片4：体验原则-渐进式了解

功能：
1. 生成月度养护日历（日历视图数据）
2. 生成养护报告（周报/月报）
3. 养护趋势分析
4. 植物健康评分
5. 养护建议优先级排序
"""

import os
import json
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict


class CareCalendarService:
    """养护日历与报告服务"""

    def __init__(self, base_dir: str):
        self.base_dir = base_dir

    # ==================== 养护日历生成 ====================

    def generate_monthly_calendar(
        self,
        care_records: List[Dict[str, Any]],
        plants: List[Dict[str, Any]],
        *,
        scheduled_occurrences: Optional[List[Dict[str, Any]]] = None,
        year: int = None,
        month: int = None,
    ) -> Dict[str, Any]:
        """
        生成月度养护日历（P8：actualCare / scheduledCare 分层）

        Returns:
            days[date].actualCare — 实际养护记录
            days[date].scheduledCare — 日历展开的计划日程
        """
        now = datetime.now()
        year = year or now.year
        month = month or now.month

        import calendar as cal_mod
        _, days_in_month = cal_mod.monthrange(year, month)

        days: Dict[str, Dict[str, Any]] = {}
        for day in range(1, days_in_month + 1):
            date_str = f"{year}-{month:02d}-{day:02d}"
            days[date_str] = self._empty_day_cell()

        for r in care_records:
            ts = r.get("timestamp", "")
            if not ts:
                continue
            try:
                normalized = ts.strip().replace(" ", "T", 1) if " " in ts and "T" not in ts else ts
                record_date = datetime.fromisoformat(normalized.split("+")[0])
                if record_date.year == year and record_date.month == month:
                    date_str = record_date.strftime("%Y-%m-%d")
                    if date_str in days:
                        entry = {
                            "action": r.get("action"),
                            "plantId": r.get("plantId"),
                            "notes": r.get("notes", ""),
                            "time": record_date.strftime("%H:%M"),
                        }
                        days[date_str]["actualCare"].append(entry)
            except ValueError:
                continue

        schedule_source = scheduled_occurrences or []
        for item in schedule_source:
            scheduled = item.get("scheduledAt", "")
            if not scheduled:
                continue
            try:
                normalized = scheduled.strip().replace(" ", "T", 1) if " " in scheduled and "T" not in scheduled else scheduled
                sched_date = datetime.fromisoformat(normalized.split("+")[0])
                if sched_date.year == year and sched_date.month == month:
                    date_str = sched_date.strftime("%Y-%m-%d")
                    if date_str in days:
                        days[date_str]["scheduledCare"].append({
                            "action": item.get("action"),
                            "plantName": item.get("plantName"),
                            "plantId": item.get("plantId"),
                            "eventId": item.get("eventId"),
                            "status": item.get("status", "pending"),
                            "time": sched_date.strftime("%H:%M"),
                        })
            except ValueError:
                continue

        plant_map = {p.get("id", ""): p.get("name", "") for p in plants}
        for date_str, day_data in days.items():
            action_counts = defaultdict(int)
            for r in day_data["actualCare"]:
                action_label = {"water": "浇水", "fertilize": "施肥", "repot": "换盆"}.get(r["action"], r["action"])
                action_counts[action_label] += 1
            if action_counts:
                day_data["summary"] = ", ".join(f"{k}{v}次" for k, v in action_counts.items())

            for r in day_data["actualCare"]:
                r["plantName"] = plant_map.get(r.get("plantId", ""), "未知")

            day_data["careCount"] = len(day_data["actualCare"])
            day_data["scheduledCount"] = len(day_data["scheduledCare"])
            # 兼容旧字段
            day_data["records"] = day_data["actualCare"]
            day_data["scheduled"] = day_data["scheduledCare"]

        total_actual = sum(d["careCount"] for d in days.values())
        total_scheduled = sum(d["scheduledCount"] for d in days.values())
        active_days = sum(1 for d in days.values() if d["careCount"] > 0)

        return {
            "year": year,
            "month": month,
            "days": days,
            "overview": {
                "total_actual_care": total_actual,
                "total_scheduled": total_scheduled,
                "total_records": total_actual,
                "active_days": active_days,
                "total_days": days_in_month,
                "completion_rate": round(active_days / days_in_month * 100, 1) if days_in_month > 0 else 0,
            },
        }

    @staticmethod
    def _empty_day_cell() -> Dict[str, Any]:
        return {
            "actualCare": [],
            "scheduledCare": [],
            "careCount": 0,
            "scheduledCount": 0,
            "summary": "",
            "records": [],
            "scheduled": [],
        }

    # ==================== 养护报告生成 ====================

    def generate_weekly_report(
        self,
        care_records: List[Dict[str, Any]],
        plants: List[Dict[str, Any]],
        conversation_history: List[Dict[str, Any]],
        care_stats: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        生成周报

        Returns:
            包含报告各部分的字典
        """
        now = datetime.now()
        week_start = now - timedelta(days=7)

        week_records = self._filter_records_since(care_records, week_start)
        week_conversations = self._filter_conversations_since(conversation_history, week_start)

        action_summary = defaultdict(int)
        for r in week_records:
            action_summary[r.get("action", "unknown")] += 1

        plant_map = {p.get("id", ""): p.get("name", "") for p in plants}
        plant_records = defaultdict(list)
        for r in week_records:
            pname = plant_map.get(r.get("plantId", ""), "未知")
            plant_records[pname].append(r)

        report = {
            "period": {
                "start": week_start.strftime("%Y-%m-%d"),
                "end": now.strftime("%Y-%m-%d"),
            },
            "summary": {
                "total_actions": len(week_records),
                "total_conversations": len(week_conversations),
                "water_count": action_summary.get("water", 0),
                "fertilize_count": action_summary.get("fertilize", 0),
                "repot_count": action_summary.get("repot", 0),
            },
            "per_plant": {
                name: {
                    "total": len(records),
                    "actions": defaultdict(int, {
                        r.get("action"): sum(1 for x in records if x.get("action") == r.get("action"))
                        for r in records
                    }),
                }
                for name, records in plant_records.items()
            },
            "highlights": self._generate_highlights(week_records, plants, plant_map),
            "recommendations": self._generate_recommendations(week_records, plants, plant_map),
            "careComplianceScores": {
                p.get("name", "未知"): self._compute_plant_health_score(p, care_records)
                for p in plants
            },
            "generated_at": now.isoformat(),
        }

        return report

    def generate_monthly_report(
        self,
        care_records: List[Dict[str, Any]],
        plants: List[Dict[str, Any]],
        conversation_history: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """生成月报"""
        now = datetime.now()
        month_start = now - timedelta(days=30)

        month_records = self._filter_records_since(care_records, month_start)
        month_conversations = self._filter_conversations_since(conversation_history, month_start)

        weekly_breakdown = []
        for week_num in range(4):
            week_end = now - timedelta(weeks=week_num)
            week_start_w = week_end - timedelta(weeks=1)
            week_recs = self._filter_records_between(care_records, week_start_w, week_end)
            weekly_breakdown.append({
                "week": f"第{4 - week_num}周",
                "start": week_start_w.strftime("%m-%d"),
                "end": week_end.strftime("%m-%d"),
                "total": len(week_recs),
                "water": sum(1 for r in week_recs if r.get("action") == "water"),
                "fertilize": sum(1 for r in week_recs if r.get("action") == "fertilize"),
            })

        plant_map = {p.get("id", ""): p.get("name", "") for p in plants}

        return {
            "period": {
                "start": month_start.strftime("%Y-%m-%d"),
                "end": now.strftime("%Y-%m-%d"),
            },
            "summary": {
                "total_actions": len(month_records),
                "total_conversations": len(month_conversations),
                "active_plants": len(set(r.get("plantId") for r in month_records)),
            },
            "weekly_breakdown": weekly_breakdown,
            "careComplianceScores": {
                p.get("name", "未知"): self._compute_plant_health_score(p, care_records)
                for p in plants
            },
            "generated_at": now.isoformat(),
        }

    # ==================== 植物健康评分 ====================

    def _compute_plant_health_score(
        self,
        plant: Dict[str, Any],
        all_records: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        计算单株植物的健康评分
        评分维度：养护频率(40分) + 养护均衡(30分) + 时效性(30分)
        """
        plant_id = plant.get("id", "")
        records = [r for r in all_records if r.get("plantId") == plant_id]

        score = 0
        details = {}

        water_records = [r for r in records if r.get("action") == "water"]
        fertilize_records = [r for r in records if r.get("action") == "fertilize"]

        if len(water_records) >= 4:
            score += 40
            details["water_frequency"] = "良好"
        elif len(water_records) >= 2:
            score += 25
            details["water_frequency"] = "一般"
        elif len(water_records) >= 1:
            score += 15
            details["water_frequency"] = "偏少"
        else:
            details["water_frequency"] = "缺失"

        has_water = len(water_records) > 0
        has_fertilize = len(fertilize_records) > 0
        if has_water and has_fertilize:
            score += 30
            details["balance"] = "均衡"
        elif has_water:
            score += 15
            details["balance"] = "缺少施肥"
        elif has_fertilize:
            score += 10
            details["balance"] = "缺少浇水"
        else:
            details["balance"] = "无养护记录"

        now = datetime.now()
        recent_7_days = [r for r in records if self._is_within_days(r, 7)]
        if recent_7_days:
            score += 30
            details["timeliness"] = "及时"
        else:
            recent_30_days = [r for r in records if self._is_within_days(r, 30)]
            if recent_30_days:
                score += 15
                details["timeliness"] = "延迟"
            else:
                details["timeliness"] = "久未养护"

        if score >= 80:
            grade = "优秀"
        elif score >= 60:
            grade = "良好"
        elif score >= 40:
            grade = "一般"
        else:
            grade = "需关注"

        return {
            "score": score,
            "grade": grade,
            "details": details,
        }

    def _is_within_days(self, record: Dict[str, Any], days: int) -> bool:
        ts = record.get("timestamp", "")
        if not ts:
            return False
        try:
            return datetime.fromisoformat(ts) >= datetime.now() - timedelta(days=days)
        except ValueError:
            return False

    # ==================== 辅助方法 ====================

    def _filter_records_since(
        self, records: List[Dict], since: datetime
    ) -> List[Dict]:
        result = []
        for r in records:
            ts = r.get("timestamp", "")
            if not ts:
                continue
            try:
                if datetime.fromisoformat(ts) >= since:
                    result.append(r)
            except ValueError:
                continue
        return result

    def _filter_records_between(
        self, records: List[Dict], start: datetime, end: datetime
    ) -> List[Dict]:
        result = []
        for r in records:
            ts = r.get("timestamp", "")
            if not ts:
                continue
            try:
                t = datetime.fromisoformat(ts)
                if start <= t <= end:
                    result.append(r)
            except ValueError:
                continue
        return result

    def _filter_conversations_since(
        self, conversations: List[Dict], since: datetime
    ) -> List[Dict]:
        result = []
        for c in conversations:
            ts = c.get("timestamp", "")
            if not ts:
                continue
            try:
                if datetime.fromisoformat(ts) >= since:
                    result.append(c)
            except ValueError:
                continue
        return result

    def _generate_highlights(
        self,
        records: List[Dict],
        plants: List[Dict],
        plant_map: Dict[str, str],
    ) -> List[str]:
        """生成报告亮点"""
        highlights = []

        if not records:
            highlights.append("本周暂无养护记录，建议定期浇水")
            return highlights

        plant_ids = set(r.get("plantId") for r in records)
        if len(plant_ids) == len(plants) and len(plants) > 0:
            highlights.append("所有植物都有养护记录，做得很好！")

        water_count = sum(1 for r in records if r.get("action") == "water")
        if water_count >= 7:
            highlights.append(f"本周浇水{water_count}次，保持良好的浇水习惯")

        fertilize_count = sum(1 for r in records if r.get("action") == "fertilize")
        if fertilize_count > 0:
            highlights.append(f"本周施肥{fertilize_count}次，定期施肥有助于植物生长")

        if len(records) >= 10:
            highlights.append(f"本周共养护{len(records)}次，养护非常积极！")

        return highlights[:5]

    def _generate_recommendations(
        self,
        records: List[Dict],
        plants: List[Dict],
        plant_map: Dict[str, str],
    ) -> List[str]:
        """生成养护建议"""
        recommendations = []
        now = datetime.now()

        for plant in plants:
            pid = plant.get("id", "")
            pname = plant.get("name", "")
            plant_records = [r for r in records if r.get("plantId") == pid]

            water_records = [r for r in plant_records if r.get("action") == "water"]
            if not water_records:
                recommendations.append(f"{pname}本周未浇水，建议及时补充水分")
            elif len(water_records) < 2:
                last_water = max(
                    (datetime.fromisoformat(r["timestamp"]) for r in water_records if r.get("timestamp")),
                    default=None,
                )
                if last_water and (now - last_water).days > 3:
                    recommendations.append(f"{pname}已{((now - last_water).days)}天未浇水")

        if not recommendations and records:
            recommendations.append("养护记录良好，继续保持！")

        return recommendations[:5]
