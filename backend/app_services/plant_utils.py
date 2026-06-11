"""植物分类与控制台统计工具 — P7/P10 后端单一实现"""
from datetime import datetime, timedelta, date
from typing import Dict, Any, List, Optional

from app_services.calendar_occurrence_service import CalendarOccurrenceService


def parse_datetime(ts: str) -> Optional[datetime]:
    """统一 ISO 时间戳解析（委托 CalendarOccurrenceService）"""
    return CalendarOccurrenceService.parse_datetime(ts)


def is_watered_on_or_after(last_watered: str, due_date: date) -> bool:
    """养护记录中的浇水时间是否已覆盖该到期日"""
    watered_at = parse_datetime(last_watered)
    if not watered_at:
        return False
    return watered_at.date() >= due_date


def guess_category(name: str) -> str:
    name_lower = name.lower() if name else ""
    if any(k in name_lower for k in ["瓶", "微景观", "雨林", "苔藓", "蕨"]):
        return "微景观/雨林缸"
    if any(k in name for k in ["狸藻", "猪笼草", "捕蝇草", "茅膏菜", "食虫", "瓶子草", "捕虫"]):
        return "食虫植物"
    if any(k in name for k in ["兰花", "兰", "蝴蝶兰", "蕙兰", "石斛", "蕨"]):
        return "兰花/蕨类"
    if any(k in name for k in ["多肉", "块根", "仙人掌", "仙人", "玉露", "生石花", "十二卷"]):
        return "多肉/块根"
    if any(k in name for k in ["海棠", "秋海棠"]):
        return "秋海棠"
    if any(k in name for k in ["绿萝", "龟背竹", "蔓绿绒", "花烛", "海芋", "合果芋", "彩叶芋", "春羽", "天南星", "喜林芋", "粗肋草"]):
        return "天南星科"
    if any(k in name for k in ["非洲堇", "苦苣苔", "堇"]):
        return "非洲堇/苦苣苔"
    if any(k in name for k in ["设备", "传感器", "检测"]):
        return "设备"
    return "其他植物"


def calc_companion_days(added_at: str, now: datetime = None) -> int:
    if not added_at:
        return 1
    now = now or datetime.now()
    added = parse_datetime(added_at.strip().replace(" ", "T", 1) if " " in added_at and "T" not in added_at else added_at)
    if not added:
        return 1
    return max(1, (now.date() - added.date()).days + 1)


def _record_date_prefix(record: Dict[str, Any]) -> str:
    ts = record.get("timestamp", "")
    return ts[:10] if ts else ""


def calc_month_care_count(care_records: List[Dict[str, Any]], now: datetime = None) -> int:
    now = now or datetime.now()
    prefix = f"{now.year}-{now.month:02d}"
    return sum(1 for r in care_records if _record_date_prefix(r).startswith(prefix))


def calc_streak_days(care_records: List[Dict[str, Any]], now: datetime = None) -> int:
    """连续有养护记录的天数（含今天）"""
    if not care_records:
        return 0
    now = now or datetime.now()
    dates = {_record_date_prefix(r) for r in care_records if _record_date_prefix(r)}
    if not dates:
        return 0
    streak = 0
    d = now.date()
    for _ in range(365):
        ds = d.isoformat()
        if ds in dates:
            streak += 1
        elif streak > 0:
            break
        d = d - timedelta(days=1)
    return streak
