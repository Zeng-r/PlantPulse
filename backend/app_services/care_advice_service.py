from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import json
import re


class CareAdviceService:
    """第三周: 养护建议与个性化计划服务"""

    def __init__(self):
        self.knowledge_base = {
            "绿萝": {
                "water_days": 3,
                "fertilize_days": 30,
                "light": "散射光,避免暴晒",
                "temperature": "15-25℃",
                "humidity": "50%-70%",
                "repot_cycle": "每年春季换盆一次",
            },
            "吊兰": {
                "water_days": 2,
                "fertilize_days": 30,
                "light": "半阴环境,避免强光直射",
                "temperature": "15-25℃",
                "humidity": "50%-70%",
                "repot_cycle": "每年春季换盆一次",
            },
            "多肉植物": {
                "water_days": 7,
                "fertilize_days": 30,
                "light": "充足光照,夏季适当遮阴",
                "temperature": "15-28℃",
                "humidity": "30%-50%",
                "repot_cycle": "每年春季或秋季换盆",
            },
            "仙客来": {
                "water_days": 4,
                "fertilize_days": 20,
                "light": "明亮散射光,避免午后直晒",
                "temperature": "10-20℃",
                "humidity": "40%-60%",
                "repot_cycle": "花后休眠期检查并换盆",
            },
            "鸡蛋花": {
                "water_days": 4,
                "fertilize_days": 20,
                "light": "全日照或充足光照",
                "temperature": "20-32℃",
                "humidity": "40%-60%",
                "repot_cycle": "每1-2年换盆一次",
            },
        }

        self.default_profile = {
            "water_days": 3,
            "fertilize_days": 30,
            "light": "明亮散射光",
            "temperature": "15-28℃",
            "humidity": "40%-70%",
            "repot_cycle": "每年春季检查换盆",
        }

    def _resolve_profile(self, plant_name: str) -> Dict[str, Any]:
        for key, profile in self.knowledge_base.items():
            if key in plant_name or plant_name in key:
                return profile
        return self.default_profile

    def has_known_profile(self, plant_name: str) -> bool:
        for key in self.knowledge_base:
            if key in plant_name or plant_name in key:
                return True
        return False

    @staticmethod
    def _filter_records(care_records: List[Dict[str, Any]], plant_id: str, action: str) -> List[Dict[str, Any]]:
        return [r for r in care_records if r.get("plantId") == plant_id and r.get("action") == action]

    @staticmethod
    def _latest_time(records: List[Dict[str, Any]]) -> datetime | None:
        parsed = []
        for r in records:
            ts = r.get("timestamp")
            if not ts:
                continue
            try:
                parsed.append(datetime.fromisoformat(ts))
            except ValueError:
                continue
        if not parsed:
            return None
        return max(parsed)

    # ==================== 第一步：基础信息+引导语 ====================

    def build_identify_response(
        self,
        plant_result: Dict[str, Any],
    ) -> str:
        """
        第一步：识别完成后，只输出基础信息+引导语
        绝对不输出具体数字（如"每3天浇水"）
        """
        chinese_name = plant_result.get("chineseName", "")
        display_name = chinese_name or plant_result.get("name", "未知植物")
        scientific_name = plant_result.get("scientificName", "")
        confidence = plant_result.get("confidence", 0)
        family = plant_result.get("familyFromDB") or plant_result.get("family", "")
        genus = plant_result.get("genusFromDB") or plant_result.get("genusC", "")
        distribution = plant_result.get("distribution", "")
        name_source = plant_result.get("nameSource", "")

        parts = []
        parts.append(f"🌿 识别结果：**{display_name}**")
        if scientific_name:
            parts.append(f"学名：*{scientific_name}*")
        parts.append(f"置信度：{confidence}%")

        tax_parts = []
        if family:
            tax_parts.append(f"科：{family}")
        if genus:
            tax_parts.append(f"属：{genus}")
        if tax_parts:
            parts.append(" | ".join(tax_parts))
        if distribution:
            parts.append(f"国内分布：{distribution}")
        if name_source and name_source != "unknown":
            source_labels = {
                "local_db": "本地植物名录",
                "chinese_index": "中文名索引",
                "common_index": "俗名索引",
                "plantnet": "PlantNet API",
            }
            parts.append(f"数据来源：{source_labels.get(name_source, name_source)}")

        parts.append("")
        parts.append("**通用养护建议：**")
        parts.append("- 保持适当浇水，避免积水")
        parts.append("- 提供适宜的光照条件")
        parts.append("- 定期施肥补充营养")
        parts.append("- 注意温度和湿度控制")
        parts.append("- 定期检查病虫害")

        parts.append("")
        parts.append(
            "🌱 需要我生成个性化养护计划吗？回复\"好的\"即可。"
        )

        return "\n".join(parts)

    # ==================== 第二步：LLM驱动的个性化计划 ====================

    def build_personalized_plan_prompt(
        self,
        plant: Dict[str, Any],
        care_records: List[Dict[str, Any]],
        user_profile: str = "",
        weather_context: str = "",
    ) -> str:
        """
        构建让LLM生成个性化养护计划的prompt
        LLM需要返回JSON格式的计划数据
        """
        plant_name = plant.get("name", "未知植物")
        plant_family = plant.get("family", "")
        plant_genus = plant.get("genusC", "")
        plant_id = plant.get("id", "")

        now = datetime.now()
        season = self._get_season(now)
        profile = self._resolve_profile(plant_name)
        is_known = self.has_known_profile(plant_name)

        water_records = self._filter_records(care_records, plant_id, "water")
        fertilize_records = self._filter_records(care_records, plant_id, "fertilize")

        care_summary = ""
        if water_records:
            latest_water = self._latest_time(water_records)
            if latest_water:
                days_since = (now - latest_water).days
                care_summary += f"\n- 最近一次浇水：{days_since}天前"
                if len(water_records) >= 3:
                    intervals = []
                    sorted_recs = sorted(water_records, key=lambda r: r.get("timestamp", ""))
                    for i in range(1, len(sorted_recs)):
                        try:
                            t1 = datetime.fromisoformat(sorted_recs[i - 1].get("timestamp", ""))
                            t2 = datetime.fromisoformat(sorted_recs[i].get("timestamp", ""))
                            intervals.append((t2 - t1).days)
                        except ValueError:
                            pass
                    if intervals:
                        avg_interval = round(sum(intervals) / len(intervals), 1)
                        care_summary += f"\n- 用户实际平均浇水间隔：{avg_interval}天"

        if fertilize_records:
            latest_fert = self._latest_time(fertilize_records)
            if latest_fert:
                days_since = (now - latest_fert).days
                care_summary += f"\n- 最近一次施肥：{days_since}天前"

        has_care_history = bool(water_records or fertilize_records)

        prompt = f"""你是专业的植物养护顾问。请为用户的植物生成个性化养护计划。

## 植物信息
- 名称：{plant_name}
- 科：{plant_family or '未知'}
- 属：{plant_genus or '未知'}
- 当前季节：{season}
- 当前月份：{now.month}月"""

        if is_known:
            prompt += f"""
## 该品种通用养护参数（作为基线参考，需根据用户实际情况调整）
- 建议浇水周期：每{profile['water_days']}天
- 建议施肥周期：每{profile['fertilize_days']}天
- 光照：{profile['light']}
- 温度：{profile['temperature']}
- 湿度：{profile['humidity']}"""
        else:
            prompt += """
## 该品种不在通用知识库中
- 请根据植物科属特性推断养护参数
- 如无法精确推断，给出保守估计并标注为"初始建议\""""

        if has_care_history:
            prompt += f"""
## 用户对该植物的养护历史
{care_summary}"""
        else:
            prompt += """
## 用户养护历史
- 暂无养护记录（新植物）"""

        if user_profile:
            for line in user_profile.split("\n"):
                stripped = line.strip()
                if stripped.startswith("- ") and ("待观察" not in stripped) and ("暂无" not in stripped) and ("待了解" not in stripped):
                    prompt += f"\n- {stripped[2:]}"

        if weather_context:
            prompt += f"""
## 用户所在城市天气
{weather_context}"""

        prompt += """

## 请返回以下JSON格式（不要返回其他内容）：
```json
{
  "waterEveryDays": 数字,
  "fertilizeEveryDays": 数字,
  "light": "光照建议（15字以内）",
  "temperature": "温度范围",
  "humidity": "湿度范围",
  "repotCycle": "换盆周期",
  "seasonalNote": "当季提醒（30字以内，只写最关键1条）",
  "habitTip": "习惯建议（30字以内）",
  "isInitial": true/false,
  "adjustmentReason": "调整原因（20字以内）"
}
```

要求：
1. seasonalNote和habitTip必须简短，只写最重要的1条
2. 如果用户有养护历史，根据实际间隔微调参数，并说明调整原因
3. 如果当前天气高温(>30°C)，浇水周期适当缩短
4. 如果当前天气多雨，浇水周期适当延长
5. 如果用户是新手或粗放型，建议偏保守
6. 新植物(isInitial=true)需标注"将根据你的实际养护节奏逐步优化"
7. waterEveryDays和fertilizeEveryDays必须是正整数
8. 所有文字字段保持精炼，不要啰嗦"""

        return prompt

    def _get_season(self, now: datetime) -> str:
        month = now.month
        if month in (3, 4, 5):
            return "春季"
        elif month in (6, 7, 8):
            return "夏季"
        elif month in (9, 10, 11):
            return "秋季"
        else:
            return "冬季"

    def parse_llm_plan_response(
        self,
        llm_response: str,
        plant: Dict[str, Any],
        care_records: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        从LLM回复中提取JSON计划数据
        同时计算nextWaterAt和nextFertilizeAt
        """
        plant_id = plant.get("id", "")
        plant_name = plant.get("name", "该植物")
        now = datetime.now()

        json_str = self._extract_json(llm_response)
        if json_str:
            try:
                plan_data = json.loads(json_str)
            except json.JSONDecodeError:
                plan_data = {}
        else:
            plan_data = {}

        water_days = plan_data.get("waterEveryDays")
        fertilize_days = plan_data.get("fertilizeEveryDays")

        try:
            water_days = int(water_days) if water_days else self._resolve_profile(plant_name)["water_days"]
        except (TypeError, ValueError):
            water_days = self._resolve_profile(plant_name)["water_days"]

        try:
            fertilize_days = int(fertilize_days) if fertilize_days else self._resolve_profile(plant_name)["fertilize_days"]
        except (TypeError, ValueError):
            fertilize_days = self._resolve_profile(plant_name)["fertilize_days"]

        water_days = max(1, min(60, water_days))
        fertilize_days = max(1, min(365, fertilize_days))

        water_records = self._filter_records(care_records, plant_id, "water")
        fertilize_records = self._filter_records(care_records, plant_id, "fertilize")

        latest_water = self._latest_time(water_records)
        latest_fertilize = self._latest_time(fertilize_records)

        next_water = (latest_water or now) + timedelta(days=water_days)
        next_fertilize = (latest_fertilize or now) + timedelta(days=fertilize_days)

        is_initial = plan_data.get("isInitial", not bool(water_records or fertilize_records))

        result = {
            "plantId": plant_id,
            "plantName": plant_name,
            "light": plan_data.get("light", self._resolve_profile(plant_name)["light"]),
            "temperature": plan_data.get("temperature", self._resolve_profile(plant_name)["temperature"]),
            "humidity": plan_data.get("humidity", self._resolve_profile(plant_name).get("humidity", "")),
            "repotCycle": plan_data.get("repotCycle", self._resolve_profile(plant_name)["repot_cycle"]),
            "waterEveryDays": water_days,
            "fertilizeEveryDays": fertilize_days,
            "nextWaterAt": next_water.isoformat(),
            "nextFertilizeAt": next_fertilize.isoformat(),
            "seasonalNote": plan_data.get("seasonalNote", ""),
            "habitTip": plan_data.get("habitTip", ""),
            "adjustmentReason": plan_data.get("adjustmentReason", ""),
            "isInitial": is_initial,
            "generatedAt": now.isoformat(),
            "source": "llm_personalized",
        }

        return result

    def _extract_json(self, text: str) -> Optional[str]:
        """从LLM回复中提取JSON"""
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            if end > start:
                return text[start:end].strip()
        elif "```" in text:
            start = text.find("```") + 3
            end = text.find("```", start)
            if end > start:
                candidate = text[start:end].strip()
                if candidate.startswith("{"):
                    return candidate

        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            candidate = text[start:end]
            try:
                json.loads(candidate)
                return candidate
            except json.JSONDecodeError:
                pass

        return None

    # ==================== 保留原方法兼容 ====================

    def generate_plan(self, plant: Dict[str, Any], care_records: List[Dict[str, Any]]) -> Dict[str, Any]:
        plant_id = plant.get("id", "")
        plant_name = plant.get("name", "该植物")
        profile = self._resolve_profile(plant_name)

        water_records = self._filter_records(care_records, plant_id, "water")
        fertilize_records = self._filter_records(care_records, plant_id, "fertilize")
        now = datetime.now()

        latest_water = self._latest_time(water_records)
        latest_fertilize = self._latest_time(fertilize_records)

        next_water = (latest_water or now) + timedelta(days=profile["water_days"])
        next_fertilize = (latest_fertilize or now) + timedelta(days=profile["fertilize_days"])

        recent_14_days = now - timedelta(days=14)
        recent_water_count = 0
        for r in water_records:
            try:
                if datetime.fromisoformat(r.get("timestamp", "")) >= recent_14_days:
                    recent_water_count += 1
            except ValueError:
                pass

        expected_water_count = max(1, 14 // profile["water_days"])
        if recent_water_count < expected_water_count // 2:
            habit_tip = "您最近浇水偏少，建议开启更积极的浇水提醒。"
        elif recent_water_count > expected_water_count + 2:
            habit_tip = "您最近浇水偏频繁，请注意避免积水烂根。"
        else:
            habit_tip = "您的近期浇水频率较稳定，继续保持。"

        return {
            "plantId": plant_id,
            "plantName": plant_name,
            "light": profile["light"],
            "temperature": profile["temperature"],
            "humidity": profile["humidity"],
            "repotCycle": profile["repot_cycle"],
            "waterEveryDays": profile["water_days"],
            "fertilizeEveryDays": profile["fertilize_days"],
            "nextWaterAt": next_water.isoformat(),
            "nextFertilizeAt": next_fertilize.isoformat(),
            "habitTip": habit_tip,
            "generatedAt": now.isoformat(),
            "source": "knowledge_base",
        }
