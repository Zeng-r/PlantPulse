"""
天气养护影响评估服务
功能：
1. 评估天气对用户各植物养护的影响
2. 结合实际浇水/施肥频率 + 植物健康度三维度融合决策
3. LLM生成个性化推送消息（模板兜底）
4. 生成日程调整建议
5. 推送消息到对话
"""

import os
import json
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict


class WeatherCareImpactService:

    IMPACT_CACHE_MINUTES = 30
    PUSH_COOLDOWN_HOURS = 4

    PLANT_TYPE_RULES = {
        "moisture_loving": {
            "keywords": ["绿萝", "蕨", "竹芋", "龟背竹", "常春藤", "吊兰", "白掌", "红掌", "芋", "海芋", "春羽"],
            "label": "喜湿植物",
            "high_humidity_water_adj": 0.6,
            "low_humidity_water_adj": 1.4,
            "high_humidity_actions": [
                {"type": "pause_water", "label": "高湿环境，暂缓浇水"},
                {"type": "ventilate", "label": "保持叶面通风"},
            ],
            "low_humidity_actions": [{"type": "mist", "label": "喷雾或托盘补水增湿"}],
            "rain_actions": [{"type": "pause_water", "label": "降雨补充水分，暂停人工浇水"}],
        },
        "herb": {
            "keywords": ["薄荷", "罗勒", "迷迭香", "香草", "紫苏", "百里香", "牛至"],
            "label": "香草类",
            "high_humidity_water_adj": 0.7,
            "low_humidity_water_adj": 1.3,
            "high_humidity_actions": [
                {"type": "ventilate", "label": "加强通风，防叶斑病和霉斑"},
                {"type": "water_time", "label": "减少叶面浇水，保持土表微干"},
            ],
            "low_humidity_actions": [{"type": "mist", "label": "早晚喷雾增湿"}],
            "rain_actions": [{"type": "pause_water", "label": "雨天自然补水，暂停浇水"}],
        },
        "carnivorous": {
            "keywords": ["猪笼草", "捕蝇草", "瓶子草", "茅膏菜"],
            "label": "食虫植物",
            "high_humidity_water_adj": 0.9,
            "low_humidity_water_adj": 1.5,
            "high_humidity_actions": [
                {"type": "maintain", "label": "高湿适宜生长，保持捕虫笼清澈积水"},
                {"type": "ventilate", "label": "避免密闭闷湿，适度通风"},
            ],
            "low_humidity_actions": [{"type": "tray", "label": "托盘补水或罩袋保湿"}],
            "rain_actions": [{"type": "protect", "label": "雨天避强光直射，防止笼内积水过满"}],
        },
        "drought_tolerant": {
            "keywords": ["多肉", "仙人掌", "芦荟", "虎皮兰", "景天", "十二卷", "玉露"],
            "label": "耐旱植物",
            "high_humidity_water_adj": 0.15,
            "low_humidity_water_adj": 1.0,
            "high_humidity_actions": [
                {"type": "pause_water", "label": "高湿严禁浇水，保持盆土干燥"},
                {"type": "ventilate", "label": "加强通风，严防烂根和霉菌"},
            ],
            "low_humidity_actions": [{"type": "water", "label": "干燥环境下可少量浇水"}],
            "rain_actions": [{"type": "drain", "label": "避雨防涝，确保盆底排水通畅"}],
        },
        "general": {
            "keywords": [],
            "label": "通用",
            "high_humidity_water_adj": 0.5,
            "low_humidity_water_adj": 1.2,
            "high_humidity_actions": [{"type": "ventilate", "label": "加强通风防霉菌"}],
            "low_humidity_actions": [{"type": "mist", "label": "喷雾增湿"}],
            "rain_actions": [{"type": "pause_water", "label": "降雨天气，暂停浇水"}],
        },
    }

    def __init__(self, base_dir: str, memory_service=None, weather_service=None,
                 calendar_service=None, ltm_service=None, llm_service=None,
                 care_record_service=None, care_task_service=None,
                 plant_health_service=None):
        self.base_dir = base_dir
        self.memory_service = memory_service
        self.weather_service = weather_service
        self.calendar_service = calendar_service
        self.ltm_service = ltm_service
        self.llm_service = llm_service
        self.care_record_service = care_record_service
        self.care_task_service = care_task_service
        self.plant_health_service = plant_health_service
        self._impact_cache: Dict[str, Dict] = {}
        self._last_push_time: Dict[str, datetime] = {}

    def _cache_path(self, device_id: str) -> str:
        return os.path.join(self.base_dir, device_id, "weather_impact_cache.json")

    def _load_cache(self, device_id: str) -> Dict[str, Any]:
        path = self._cache_path(device_id)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    def _save_cache(self, device_id: str, data: Dict[str, Any]):
        path = self._cache_path(device_id)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def invalidate_cache(self, device_id: str):
        """健康分等养护数据变更后清除缓存，避免展示过期评估"""
        path = self._cache_path(device_id)
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
        self._impact_cache.pop(device_id, None)

    def _is_push_dismissed(self, device_id: str) -> bool:
        cache = self._load_cache(device_id)
        dismissed_until = cache.get("pushDismissedUntil")
        if not dismissed_until:
            return False
        try:
            return datetime.fromisoformat(dismissed_until) > datetime.now()
        except ValueError:
            return False

    def dismiss_push(self, device_id: str, hours: int = None) -> None:
        """用户忽略天气推送后，在冷却期内不再主动推送"""
        hours = hours or self.PUSH_COOLDOWN_HOURS
        cache = self._load_cache(device_id)
        cache["pushDismissedUntil"] = (datetime.now() + timedelta(hours=hours)).isoformat()
        cache["scheduleAdjustments"] = []
        self._save_cache(device_id, cache)

    # ==================== 核心评估 ====================

    async def evaluate_impact(self, device_id: str, force_refresh: bool = False) -> Dict[str, Any]:
        if not force_refresh:
            cache = self._load_cache(device_id)
            if cache.get("evaluatedAt"):
                try:
                    cached_time = datetime.fromisoformat(cache["evaluatedAt"])
                    if datetime.now() - cached_time < timedelta(minutes=self.IMPACT_CACHE_MINUTES):
                        return cache
                except ValueError:
                    pass

        weather_data = await self._get_weather(device_id)
        if not weather_data:
            return self._normal_result()

        plants = []
        if self.memory_service:
            plants = await self.memory_service.get_plants(device_id)

        care_records = []
        if self.care_record_service:
            care_records = self.care_record_service.get_care_records(device_id)
        elif self.memory_service:
            memory = await self.memory_service.get_memory(device_id)
            care_records = memory.get("careRecords", [])

        plant_impacts = []
        for plant in plants:
            pid = plant.get("id", "")
            if pid:
                try:
                    if self.plant_health_service:
                        plant["_effectiveHealth"] = await self.plant_health_service.get_effective_health(
                            device_id, pid, plant
                        )
                    elif self.memory_service:
                        plant["_effectiveHealth"] = await self.memory_service.get_plant_effective_health(
                            device_id, pid, plant
                        )
                except Exception as e:
                    print(f"[WeatherImpact] 获取健康分失败: {e}")
            impact = self._evaluate_plant_impact(device_id, plant, weather_data, care_records)
            if impact:
                plant_impacts.append(impact)

        schedule_adjustments = await self._evaluate_schedule_adjustments(
            device_id, plant_impacts, weather_data
        )

        impact_level = self._determine_impact_level(weather_data, plant_impacts)
        summary = self._generate_summary(impact_level, weather_data, plant_impacts)

        result = {
            "impactLevel": impact_level,
            "summary": summary,
            "weatherSnapshot": weather_data,
            "plantImpacts": plant_impacts,
            "scheduleAdjustments": schedule_adjustments,
            "evaluatedAt": datetime.now().isoformat(),
        }

        self._save_cache(device_id, result)
        return result

    # ==================== 单植物评估 ====================

    def _evaluate_plant_impact(
        self, device_id: str, plant: Dict, weather: Dict, care_records: List[Dict]
    ) -> Optional[Dict[str, Any]]:
        weather_impact = self._calc_weather_impact(plant, weather)
        if weather_impact["water_adj"] == 1.0 and not weather_impact["actions"]:
            return None

        actual_freq = self._calc_actual_care_frequency(device_id, plant, care_records)
        health_score = plant.get("healthScore", 80)
        health_status = plant.get("healthStatus", "healthy")
        if plant.get("_effectiveHealth"):
            eh = plant["_effectiveHealth"]
            health_score = eh.get("healthScore", health_score)
            health_status = eh.get("healthStatus", health_status)

        health_factor = 1.0
        if health_status == "warning" or health_score < 70:
            health_factor = 1.3
        if health_status == "critical" or health_score < 50:
            health_factor = 1.5

        water_freq = None
        if actual_freq["water_every_days"] > 0 and weather_impact["water_adj"] != 1.0:
            suggested = round(actual_freq["water_every_days"] / weather_impact["water_adj"] * health_factor)
            suggested = max(1, suggested)
            if weather_impact["water_adj"] < 0.2:
                suggested = 0
            water_freq = {
                "currentDays": actual_freq["water_every_days"],
                "suggestedDays": suggested,
                "reason": weather_impact.get("water_reason", ""),
            }

        fert_advice = None
        if weather_impact.get("fert_action") and weather_impact["fert_action"] != "normal":
            fert_advice = {
                "action": weather_impact["fert_action"],
                "reason": weather_impact.get("fert_reason", ""),
                "resumeAfter": weather_impact.get("fert_resume"),
            }

        plant_type = weather_impact.get("plant_type", "general")
        rules = self.PLANT_TYPE_RULES[plant_type]
        actions = weather_impact.get("actions", [])
        if health_score < 70 and weather.get("humidity", 0) > 80:
            is_drought = plant_type == "drought_tolerant"
            if is_drought:
                actions.append({"type": "check", "label": "检查烂根迹象（健康分低+高湿）"})

        impact_summary = self._build_impact_summary(weather_impact, rules)
        effective = plant.get("_effectiveHealth") or {}

        return {
            "plantId": plant.get("id", ""),
            "plantName": plant.get("name", ""),
            "plantType": plant_type,
            "plantTypeLabel": rules.get("label", ""),
            "healthScore": health_score,
            "healthStatus": health_status,
            "healthSource": effective.get("healthSource", "plant"),
            "healthAnalyzedAt": effective.get("analyzedAt"),
            "impactSummary": impact_summary,
            "waterFrequency": water_freq,
            "fertilizeAdvice": fert_advice,
            "careActions": actions,
        }

    def _resolve_plant_type(self, plant_name: str) -> str:
        for ptype, rules in self.PLANT_TYPE_RULES.items():
            if ptype == "general":
                continue
            if any(kw in plant_name for kw in rules["keywords"]):
                return ptype
        return "general"

    def _build_impact_summary(self, weather_impact: Dict, rules: Dict) -> str:
        parts = []
        reason = weather_impact.get("water_reason", "")
        adj = weather_impact.get("water_adj", 1.0)
        if reason:
            if adj < 0.3:
                parts.append(f"{reason}，建议暂停浇水")
            elif adj < 1.0:
                parts.append(f"{reason}，建议延长浇水间隔")
            elif adj > 1.0:
                parts.append(f"{reason}，可适当缩短浇水间隔")
            else:
                parts.append(reason)
        type_label = rules.get("label", "")
        action_text = "；".join(a["label"] for a in weather_impact.get("actions", []))
        if action_text:
            parts.append(action_text)
        summary = "；".join(parts)
        if type_label and summary:
            return f"【{type_label}】{summary}"
        return summary

    def _calc_weather_impact(self, plant: Dict, weather: Dict) -> Dict[str, Any]:
        result = {
            "water_adj": 1.0, "water_reason": "", "fert_action": "normal",
            "fert_reason": "", "fert_resume": None, "actions": [], "plant_type": "general",
        }

        try:
            humidity = float(weather.get("humidity", 50))
        except (TypeError, ValueError):
            humidity = 50

        try:
            temp = float(weather.get("temp", 25))
        except (TypeError, ValueError):
            temp = 25

        weather_text = weather.get("text", "")
        plant_type = self._resolve_plant_type(plant.get("name", ""))
        rules = self.PLANT_TYPE_RULES[plant_type]
        result["plant_type"] = plant_type

        if humidity > 75:
            result["water_adj"] = rules["high_humidity_water_adj"]
            result["water_reason"] = f"湿度{int(humidity)}%过高"
            result["actions"].extend(rules.get("high_humidity_actions", []))
            if humidity > 85:
                result["fert_action"] = "pause"
                result["fert_reason"] = "高湿环境施肥吸收效率低"
                result["fert_resume"] = "2天"
        elif humidity < 30:
            result["water_adj"] = rules["low_humidity_water_adj"]
            result["water_reason"] = f"湿度{int(humidity)}%偏低"
            result["actions"].extend(rules.get("low_humidity_actions", []))

        if temp >= 35:
            result["water_adj"] = min(result["water_adj"] * 1.3, 2.0)
            result["actions"].append({"type": "shade", "label": "注意遮阴防晒"})
        elif temp >= 30:
            if plant_type != "drought_tolerant":
                result["actions"].append({"type": "water_time", "label": "早晚浇水避开正午"})
        elif temp <= 5:
            result["water_adj"] = min(result["water_adj"] * 0.5, 0.5)
            result["fert_action"] = "pause"
            result["fert_reason"] = "低温不宜施肥"
            result["fert_resume"] = "回暖后"
            result["actions"].append({"type": "move_indoor", "label": "不耐寒植物移入室内"})

        if "雾" in weather_text or "霾" in weather_text:
            if result["fert_action"] == "normal":
                result["fert_action"] = "pause"
                result["fert_reason"] = "雾/霾天施肥吸收效率低"
                result["fert_resume"] = "2天"
            if result["water_adj"] >= 1.0:
                result["water_adj"] = 0.6
                result["water_reason"] = "雾天空气水分充足"

        if "雨" in weather_text:
            result["water_adj"] = min(result["water_adj"], 0.3)
            if not result["water_reason"]:
                result["water_reason"] = "降雨天气，自然降水补充水分"
            result["actions"].extend(rules.get("rain_actions", []))

        # 去重（同 type 保留第一条）
        seen = set()
        deduped = []
        for action in result["actions"]:
            key = action.get("type", action.get("label", ""))
            if key in seen:
                continue
            seen.add(key)
            deduped.append(action)
        result["actions"] = deduped

        return result

    def _calc_actual_care_frequency(
        self, device_id: str, plant: Dict, care_records: List[Dict]
    ) -> Dict[str, Any]:
        plant_id = plant.get("id", "")
        cutoff = datetime.now() - timedelta(days=30)

        if self.care_record_service and plant_id:
            last_watered = self.care_record_service.get_last_action(device_id, plant_id, "water")
            last_fertilized = self.care_record_service.get_last_action(device_id, plant_id, "fertilize")
            month_water = self.care_record_service.get_care_records(
                device_id, plant_id=plant_id, action="water", since=cutoff
            )
            month_fertilize = self.care_record_service.get_care_records(
                device_id, plant_id=plant_id, action="fertilize", since=cutoff
            )
            water_times = [
                self.care_record_service._parse_ts(r.get("timestamp", ""))
                for r in month_water
            ]
            fertilize_times = [
                self.care_record_service._parse_ts(r.get("timestamp", ""))
                for r in month_fertilize
            ]
            water_times = [t for t in water_times if t]
            fertilize_times = [t for t in fertilize_times if t]
        else:
            last_watered = None
            last_fertilized = None
            water_times = []
            fertilize_times = []
            for r in care_records:
                if r.get("plantId") != plant_id:
                    continue
                try:
                    ts_raw = r.get("timestamp", "")
                    ts = datetime.fromisoformat(
                        ts_raw.replace(" ", "T", 1) if " " in ts_raw and "T" not in ts_raw else ts_raw
                    )
                    if ts < cutoff:
                        continue
                except ValueError:
                    continue
                action = r.get("action", "")
                if action == "water":
                    water_times.append(ts)
                    if not last_watered or r.get("timestamp", "") > last_watered:
                        last_watered = r.get("timestamp")
                elif action == "fertilize":
                    fertilize_times.append(ts)
                    if not last_fertilized or r.get("timestamp", "") > last_fertilized:
                        last_fertilized = r.get("timestamp")

        water_every = 0.0
        if len(water_times) >= 2:
            sorted_times = sorted(water_times)
            total_days = (sorted_times[-1] - sorted_times[0]).days or 1
            water_every = round(total_days / (len(sorted_times) - 1), 1)
        elif len(water_times) == 1:
            water_every = round((datetime.now() - water_times[0]).days, 1)

        return {
            "water_every_days": water_every,
            "fertilize_every_days": 0.0,
            "last_watered": last_watered or (max(water_times).isoformat() if water_times else None),
            "last_fertilized": last_fertilized or (max(fertilize_times).isoformat() if fertilize_times else None),
        }

    # ==================== 日程调整评估 ====================

    async def _evaluate_schedule_adjustments(self, device_id: str, plant_impacts: List[Dict], weather: Dict) -> List[Dict[str, Any]]:
        adjustments = []
        if not self.calendar_service or not plant_impacts:
            return adjustments
        try:
            if self.care_task_service:
                tasks = await self.care_task_service.get_due_today_tasks(device_id)
            elif self.calendar_service:
                tasks = await self.calendar_service.get_pending_tasks(device_id)
            else:
                return adjustments
            today_tasks = tasks.get("today", []) + tasks.get("overdue", [])
        except Exception:
            return adjustments

        try:
            humidity = float(weather.get("humidity", 50))
        except (TypeError, ValueError):
            humidity = 50

        impact_by_plant = {p["plantId"]: p for p in plant_impacts if p.get("waterFrequency")}

        for task in today_tasks[:10]:
            plant_id = task.get("plantId", "")
            action = task.get("action", "")
            if action != "water" or plant_id not in impact_by_plant:
                continue
            impact = impact_by_plant[plant_id]
            wf = impact.get("waterFrequency", {})
            if not wf or wf.get("suggestedDays", 0) <= 0:
                continue
            current_days = wf.get("currentDays", 3)
            suggested_days = wf.get("suggestedDays", 5)
            if suggested_days <= current_days:
                continue

            scheduled_at = task.get("scheduledAt", "")
            try:
                orig_time = datetime.fromisoformat(scheduled_at)
                new_time = orig_time + timedelta(days=suggested_days - current_days)
            except ValueError:
                continue

            adjustments.append({
                "eventId": task.get("eventId", task.get("id", "")),
                "title": f"浇水 {impact.get('plantName', '')}",
                "scheduledAt": scheduled_at,
                "suggestion": "postpone",
                "newTime": new_time.strftime("%Y-%m-%dT%H:%M:%S"),
                "reason": wf.get("reason", "天气影响建议推迟") + f"，推迟{suggested_days - current_days}天",
            })

        return adjustments

    # ==================== 影响等级判定 ====================

    def _determine_impact_level(self, weather: Dict, plant_impacts: List[Dict]) -> str:
        try:
            temp = float(weather.get("temp", 25))
        except (TypeError, ValueError):
            temp = 25
        try:
            humidity = float(weather.get("humidity", 50))
        except (TypeError, ValueError):
            humidity = 50
        weather_text = weather.get("text", "")

        if temp >= 38 or temp <= -5 or "暴雨" in weather_text or "大暴雨" in weather_text:
            return "urgent"
        if any(p.get("healthStatus") == "critical" for p in plant_impacts):
            return "urgent"
        if humidity > 75 or humidity < 30 or temp >= 30 or temp <= 10:
            return "moderate"
        if "雾" in weather_text or "霾" in weather_text or "雨" in weather_text:
            return "moderate"
        if plant_impacts:
            return "moderate"
        return "normal"

    def _generate_summary(self, level: str, weather: Dict, impacts: List[Dict]) -> str:
        if level == "normal":
            return "天气适宜，植物养护无需特别调整"
        parts = []
        try:
            humidity = int(float(weather.get("humidity", 50)))
        except (TypeError, ValueError):
            humidity = 50
        weather_text = weather.get("text", "")
        if humidity > 75:
            parts.append(f"湿度{humidity}%过高，建议减少浇水")
        elif humidity < 30:
            parts.append(f"湿度{humidity}%偏低，建议增加浇水")
        if "雾" in weather_text:
            parts.append("雾天空气水分足，暂停施肥")
        if "雨" in weather_text:
            parts.append("降雨天气，自然补充水分")
        if not parts and impacts:
            parts.append(f"{len(impacts)}株植物养护建议调整")
        return "；".join(parts) if parts else "天气变化，请注意调整养护计划"

    def _normal_result(self) -> Dict[str, Any]:
        return {
            "impactLevel": "normal",
            "summary": "天气适宜，植物养护无需特别调整",
            "weatherSnapshot": {},
            "plantImpacts": [],
            "scheduleAdjustments": [],
            "evaluatedAt": datetime.now().isoformat(),
        }

    # ==================== LLM推送消息 ====================

    async def generate_push_message(self, device_id: str, impact_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        if impact_data.get("impactLevel") == "normal":
            return None

        if self._is_push_dismissed(device_id):
            return None

        last_push = self._last_push_time.get(device_id)
        if last_push and datetime.now() - last_push < timedelta(hours=self.PUSH_COOLDOWN_HOURS):
            return None

        plant_care_lines = []
        for p in impact_data.get("plantImpacts", []):
            wf = p.get("waterFrequency")
            freq_str = f"每{wf['currentDays']}天浇水1次" if wf and wf.get("currentDays") > 0 else "浇水频率未知"
            health_str = f"健康{p.get('healthScore', 80)}分"
            if p.get("healthStatus") != "healthy":
                health_str += f"({p.get('healthStatus', '')})"
            plant_care_lines.append(f"- {p.get('plantName', '')}：{health_str}，{freq_str}")

        schedule_lines = []
        for s in impact_data.get("scheduleAdjustments", []):
            schedule_lines.append(f"- {s.get('title', '')} 原定：{s.get('scheduledAt', '')[:16]} → 建议推迟至 {s.get('newTime', '')[:16]}")

        weather = impact_data.get("weatherSnapshot", {})
        weather_desc = f"{weather.get('text', '')}，{weather.get('temp', '')}°C，湿度{weather.get('humidity', '')}%"

        content = None
        source = "template"

        if self.llm_service:
            try:
                prompt = f"""你是植物养护助手"小植"。根据天气变化和用户的实际养护行为数据，给出个性化的养护提醒。

## 当前天气
{weather_desc}

## 用户植物养护数据（含健康度和实际浇水频率）
{chr(10).join(plant_care_lines) if plant_care_lines else '暂无植物数据'}

## 即将到期的养护日程
{chr(10).join(schedule_lines) if schedule_lines else '暂无'}

## 输出要求（严格遵守）
1. 用"你"称呼用户，语气友好简洁
2. 先说天气变化，再针对每株植物给出具体养护建议
3. 必须结合用户的实际浇水频率给出建议（如"你目前每3天浇1次，今天湿度高，建议推迟到5天1次"）
4. 健康分<70的植物用⚠️标注，并给出额外关注建议
5. {"如果有日程调整建议，用📅标注，提示「点下方按钮或回复确认即可调整」；若无日程调整，不要提及按钮，只给出文字建议" if schedule_lines else "当前无日程调整，不要提及按钮或确认操作，只给出文字养护建议"}
6. 不要只说天气信息，必须输出可操作的养护建议
7. ≤200字"""

                from langchain_core.messages import HumanMessage, SystemMessage
                resp = await self.llm_service.llm.ainvoke([
                    SystemMessage(content="你是植物养护助手小植。你的核心任务是：结合天气变化+用户实际养护频率+植物健康状态，输出可操作的个性化养护提醒。不是播报天气，而是指导用户调整养护行为。"),
                    HumanMessage(content=prompt),
                ])
                content = resp.content
                source = "llm"
            except Exception as e:
                print(f"[WeatherImpact] LLM生成失败: {e}，降级模板")

        if not content:
            content = self._template_push_message(impact_data)

        push_msg = {
            "title": "天气变化提醒",
            "level": impact_data.get("impactLevel", "moderate"),
            "weatherDesc": weather_desc,
            "content": content,
            "plantSummaries": [
                {
                    "plantName": p.get("plantName", ""),
                    "healthScore": p.get("healthScore", 80),
                    "healthStatus": p.get("healthStatus", "healthy"),
                    "currentWaterFreq": f"每{p['waterFrequency']['currentDays']}天" if p.get("waterFrequency") and p["waterFrequency"].get("currentDays") > 0 else "未知",
                    "suggestedWaterFreq": f"每{p['waterFrequency']['suggestedDays']}天" if p.get("waterFrequency") and p["waterFrequency"].get("suggestedDays", 0) > 0 else "停止浇水",
                    "advice": "；".join(a.get("label", "") for a in p.get("careActions", [])),
                }
                for p in impact_data.get("plantImpacts", [])
            ],
            "hasScheduleChange": len(impact_data.get("scheduleAdjustments", [])) > 0,
            "scheduleAdjustments": impact_data.get("scheduleAdjustments", []),
            "impactId": f"wimpact_{os.urandom(4).hex()}",
            "source": source,
        }

        self._last_push_time[device_id] = datetime.now()
        return push_msg

    def _template_push_message(self, impact_data: Dict) -> str:
        lines = []
        weather = impact_data.get("weatherSnapshot", {})
        weather_text = weather.get("text", "")
        try:
            humidity = int(float(weather.get("humidity", 50)))
        except (TypeError, ValueError):
            humidity = 50
        try:
            temp = int(float(weather.get("temp", 25)))
        except (TypeError, ValueError):
            temp = 25

        weather_change = []
        if humidity > 75:
            weather_change.append(f"湿度{humidity}%偏高")
        elif humidity < 30:
            weather_change.append(f"湿度{humidity}%偏低")
        if temp >= 30:
            weather_change.append(f"气温{temp}°C偏高")
        elif temp <= 10:
            weather_change.append(f"气温{temp}°C偏低")
        if "雨" in weather_text:
            weather_change.append("有降雨")
        if "雾" in weather_text or "霾" in weather_text:
            weather_change.append("有雾/霾")

        if weather_change:
            lines.append(f"今天{weather_text}，{'，'.join(weather_change)}，以下养护建议供你参考：")
        else:
            lines.append(f"当前{weather_text}，{temp}°C，湿度{humidity}%，植物养护提醒：")

        for p in impact_data.get("plantImpacts", []):
            name = p.get("plantName", "")
            score = p.get("healthScore", 80)
            wf = p.get("waterFrequency")
            actions = p.get("careActions", [])
            health_warn = " ⚠️" if score < 70 else ""

            parts = [f"{name}{health_warn}："]
            if wf and wf.get("currentDays", 0) > 0:
                if wf.get("suggestedDays", 0) > 0 and wf["suggestedDays"] != wf["currentDays"]:
                    parts.append(f"你目前每{wf['currentDays']}天浇1次，建议调整为每{wf['suggestedDays']}天1次")
                elif wf.get("suggestedDays", 0) == 0:
                    parts.append(f"你目前每{wf['currentDays']}天浇1次，建议暂停浇水")
                else:
                    parts.append(f"当前每{wf['currentDays']}天浇1次，频率合适")
            for a in actions:
                parts.append(a.get("label", ""))
            lines.append("，".join(parts) + "。")

        if impact_data.get("scheduleAdjustments"):
            lines.append('📅 部分养护日程建议调整，点下方按钮或回复"确认"即可。')

        return "\n".join(lines)

    # ==================== 推送到对话 ====================

    async def push_to_conversation(self, device_id: str, impact_data: Dict[str, Any]) -> bool:
        push_msg = await self.generate_push_message(device_id, impact_data)
        if not push_msg:
            return False

        if self.memory_service:
            try:
                await self.memory_service.add_conversation(
                    device_id=device_id,
                    role="assistant",
                    content=push_msg.get("content", ""),
                    extra={"weatherImpact": push_msg},
                )
                return True
            except Exception as e:
                print(f"[WeatherImpact] 推送失败: {e}")
        return False

    # ==================== 日程操作 ====================

    async def execute_schedule_adjustment(self, device_id: str, event_id: str, new_time: str) -> bool:
        if not self.calendar_service:
            return False
        try:
            result = await self.calendar_service.update_event(
                device_id, event_id, {"eventTime": new_time, "operationNote": "天气影响自动调整"}
            )
            return result is not None
        except Exception:
            return False

    # ==================== 天气获取 ====================

    async def _get_weather(self, device_id: str) -> Optional[Dict[str, Any]]:
        if not self.weather_service or not self.weather_service.is_configured:
            return None
        if not self.ltm_service:
            return None
        try:
            profile = await self.ltm_service.get_user_profile(device_id)
            city = None
            for line in profile.split("\n"):
                if "位置:" in line or "位置：" in line:
                    raw = line.split(":", 1)[-1].split("：", 1)[-1].strip().lstrip("- ")
                    if raw and raw != "(待了解)" and len(raw) >= 2:
                        city = raw
                        break
            if not city:
                return None
            weather_result = await self.weather_service.get_weather_for_plant(city)
            return weather_result.get("weather")
        except Exception:
            return None
