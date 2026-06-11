"""
聊天提醒时间解析 — P5.4
用户消息优先，LLM 回复兜底；无时间词时使用默认延迟。
"""
import re
from datetime import datetime, timedelta
from typing import Dict, Any, Optional

_WEEKDAY_MAP = {
    "一": 0, "二": 1, "三": 2, "四": 3, "五": 4, "六": 5,
    "日": 6, "天": 6,
}


class ReminderScheduleParser:
    DEFAULT_DELAY_HOURS = 1

    @classmethod
    def has_time_hint(cls, text: str) -> bool:
        if not text:
            return False
        hints = [
            r"\d+\s*分钟", r"半小时", r"\d+\s*小时", r"明天",
            r"后天", r"每周", r"每天", r"定期",
        ]
        return any(re.search(p, text) for p in hints)

    @classmethod
    def parse(
        cls,
        user_message: str,
        llm_response: str = "",
        *,
        now: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        返回 scheduledAt (ISO)、repeatType、repeatInterval
        """
        now = now or datetime.now()
        combined = f"{user_message or ''}\n{llm_response or ''}"

        result = cls._parse_from_text(user_message, now)
        if result:
            return result

        result = cls._parse_from_text(llm_response, now)
        if result:
            return result

        if cls.has_time_hint(combined):
            pass

        default_at = now + timedelta(hours=cls.DEFAULT_DELAY_HOURS)
        return {
            "scheduledAt": default_at.strftime("%Y-%m-%dT%H:%M:%S"),
            "repeatType": "none",
            "repeatInterval": 1,
        }

    @classmethod
    def _parse_from_text(cls, text: str, now: datetime) -> Optional[Dict[str, Any]]:
        if not text:
            return None

        m = re.search(r"(\d+)\s*分钟(?:后|之内)?", text)
        if m:
            minutes = int(m.group(1))
            at = now + timedelta(minutes=minutes)
            return cls._once(at)

        if re.search(r"半(?:个)?小时(?:后)?", text):
            at = now + timedelta(minutes=30)
            return cls._once(at)

        m = re.search(r"(\d+)\s*小时(?:后)?", text)
        if m:
            hours = int(m.group(1))
            at = now + timedelta(hours=hours)
            return cls._once(at)

        m = re.search(
            r"明天(?:早上|上午|早晨|清晨)?\s*(\d{1,2})\s*点(?:半)?",
            text,
        )
        if m:
            hour = int(m.group(1))
            minute = 30 if "点半" in m.group(0) else 0
            at = (now + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            return cls._once(at)

        if re.search(r"明天(?:早上|上午|早晨|清晨)", text):
            at = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
            return cls._once(at)

        m = re.search(
            r"明天(?:下午|午后|傍晚|晚上)?\s*(\d{1,2})\s*点(?:半)?",
            text,
        )
        if m:
            hour = int(m.group(1))
            if hour < 12 and re.search(r"下午|午后|傍晚|晚上", m.group(0)):
                hour += 12
            minute = 30 if "点半" in m.group(0) else 0
            at = (now + timedelta(days=1)).replace(hour=hour, minute=minute, second=0, microsecond=0)
            return cls._once(at)

        m = re.search(r"每周([一二三四五六日天])", text)
        if m:
            target_weekday = _WEEKDAY_MAP.get(m.group(1), 0)
            days_ahead = (target_weekday - now.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            at = (now + timedelta(days=days_ahead)).replace(hour=9, minute=0, second=0, microsecond=0)
            return {
                "scheduledAt": at.strftime("%Y-%m-%dT%H:%M:%S"),
                "repeatType": "weekly",
                "repeatInterval": 1,
            }

        if re.search(r"每天|每日", text):
            at = (now + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
            return {
                "scheduledAt": at.strftime("%Y-%m-%dT%H:%M:%S"),
                "repeatType": "daily",
                "repeatInterval": 1,
            }

        return None

    @staticmethod
    def _once(at: datetime) -> Dict[str, Any]:
        return {
            "scheduledAt": at.strftime("%Y-%m-%dT%H:%M:%S"),
            "repeatType": "none",
            "repeatInterval": 1,
        }

    @classmethod
    def is_short_term(cls, scheduled_at: str, *, now: Optional[datetime] = None) -> bool:
        now = now or datetime.now()
        try:
            at = datetime.fromisoformat(scheduled_at.replace("Z", "").split("+")[0])
        except ValueError:
            return False
        return 0 < (at - now).total_seconds() < 3600
