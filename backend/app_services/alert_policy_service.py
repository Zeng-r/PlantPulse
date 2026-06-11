"""
智能预警策略 — P5 单一阈值配置
日历待办由 CareTaskService 负责；本服务基于 care_records 历史检测频率/逾期异常。
"""
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional


ALERT_POLICY: Dict[str, float] = {
    "water_double_interval_hours": 12,
    "water_overdue_hours": 168,
    "water_critical_overdue_hours": 336,
    "fertilize_double_interval_days": 7,
    "fertilize_overdue_days": 90,
    "push_no_care_hours": 24,
    "push_rapid_water_count": 3,
    "push_rapid_water_window_hours": 6,
}


class AlertPolicyService:
    def __init__(self, care_record_service=None):
        self.care_records = care_record_service
        self.policy = ALERT_POLICY

    @staticmethod
    def _parse_ts(ts: str) -> Optional[datetime]:
        if not ts:
            return None
        try:
            normalized = ts.strip()
            if " " in normalized and "T" not in normalized:
                normalized = normalized.replace(" ", "T", 1)
            return datetime.fromisoformat(normalized)
        except (ValueError, TypeError):
            return None

    def detect_alerts(
        self,
        device_id: str,
        plants: List[Dict[str, Any]],
        care_records: Optional[List[Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        if care_records is None:
            if self.care_records:
                care_records = self.care_records.get_care_records(device_id)
            else:
                care_records = []

        if not care_records:
            return []

        plant_map = {p.get("id", ""): p for p in plants}
        now = datetime.now()
        result: List[Dict[str, Any]] = []

        water_by_plant: Dict[str, List[datetime]] = {}
        fertilize_by_plant: Dict[str, List[datetime]] = {}

        for r in care_records:
            pid = r.get("plantId", "")
            ts = self._parse_ts(r.get("timestamp", ""))
            if not pid or not ts:
                continue
            if r.get("action") == "water":
                water_by_plant.setdefault(pid, []).append(ts)
            elif r.get("action") == "fertilize":
                fertilize_by_plant.setdefault(pid, []).append(ts)

        water_double_h = self.policy["water_double_interval_hours"]
        water_overdue_h = self.policy["water_overdue_hours"]
        water_critical_h = self.policy["water_critical_overdue_hours"]
        fert_double_d = self.policy["fertilize_double_interval_days"]
        fert_overdue_d = self.policy["fertilize_overdue_days"]

        for pid, times in water_by_plant.items():
            times.sort(reverse=True)
            plant = plant_map.get(pid, {})
            plant_name = plant.get("name") or pid

            if len(times) >= 2:
                hours_between = (times[0] - times[1]).total_seconds() / 3600
                if hours_between < water_double_h:
                    avg_hours = (
                        (times[0] - times[-1]).total_seconds() / ((len(times) - 1) * 3600)
                        if len(times) > 2
                        else 48
                    )
                    ratio = avg_hours / hours_between if hours_between > 0 else 1
                    result.append({
                        "id": f"water_frequent_{pid}",
                        "type": "water_frequent",
                        "severity": "high" if ratio > 3 else "medium" if ratio > 2 else "low",
                        "plantId": pid,
                        "plantName": plant_name,
                        "message": f'"{plant_name}"在{hours_between:.0f}小时内浇水2次，频率异常',
                        "detail": f"最近间隔{hours_between:.1f}小时，历史平均{avg_hours:.1f}小时",
                        "suggestions": [
                            {"label": "推迟浇水日程", "action": "postpone_water"},
                            {"label": "忽略", "action": "dismiss"},
                        ],
                        "createdAt": now.isoformat(),
                        "dismissed": False,
                    })

            if times:
                hours_since = (now - times[0]).total_seconds() / 3600
                if hours_since > water_overdue_h:
                    result.append({
                        "id": f"water_overdue_{pid}",
                        "type": "water_overdue",
                        "severity": "high" if hours_since > water_critical_h else "medium",
                        "plantId": pid,
                        "plantName": plant_name,
                        "message": f'"{plant_name}"已{round(hours_since / 24)}天未浇水',
                        "detail": f"上次浇水：{self._format_time(times[0])}",
                        "suggestions": [
                            {"label": "立即浇水", "action": "water_now"},
                            {"label": "推迟提醒", "action": "snooze"},
                        ],
                        "createdAt": now.isoformat(),
                        "dismissed": False,
                    })

        for pid, times in fertilize_by_plant.items():
            times.sort(reverse=True)
            plant = plant_map.get(pid, {})
            plant_name = plant.get("name") or pid

            if len(times) >= 2:
                days_between = (times[0] - times[1]).total_seconds() / 86400
                if days_between < fert_double_d:
                    result.append({
                        "id": f"fertilize_frequent_{pid}",
                        "type": "fertilize_frequent",
                        "severity": "medium",
                        "plantId": pid,
                        "plantName": plant_name,
                        "message": f'"{plant_name}"在{days_between:.0f}天内施肥2次，过于频繁',
                        "detail": "建议施肥间隔至少2-4周",
                        "suggestions": [
                            {"label": "推迟施肥日程", "action": "postpone_fertilize"},
                            {"label": "忽略", "action": "dismiss"},
                        ],
                        "createdAt": now.isoformat(),
                        "dismissed": False,
                    })

            if times:
                days_since = (now - times[0]).total_seconds() / 86400
                if days_since > fert_overdue_d:
                    result.append({
                        "id": f"fertilize_overdue_{pid}",
                        "type": "fertilize_overdue",
                        "severity": "low",
                        "plantId": pid,
                        "plantName": plant_name,
                        "message": f'"{plant_name}"已{round(days_since)}天未施肥',
                        "detail": f"上次施肥：{self._format_time(times[0])}",
                        "suggestions": [
                            {"label": "立即施肥", "action": "fertilize_now"},
                            {"label": "忽略", "action": "dismiss"},
                        ],
                        "createdAt": now.isoformat(),
                        "dismissed": False,
                    })

        severity_order = {"high": 0, "medium": 1, "low": 2}
        result.sort(key=lambda a: severity_order.get(a.get("severity", "low"), 9))
        return result

    @staticmethod
    def _format_time(dt: datetime) -> str:
        return f"{dt.month}/{dt.day} {dt.hour:02d}:{dt.minute:02d}"
