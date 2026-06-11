"""
安全检查增强服务 - LLM辅助隐含风险识别
参考PPT幻灯片10：代码层+大模型互补安全检查
- 代码层：长期记忆 + 知识库搜索 + 确定性规则
- 大模型：推理分析 + 隐含风险识别 + 灵活判断

功能：
1. 在关键词规则检查通过后，使用LLM进行深度安全分析
2. 识别隐含风险（如季节不当的操作、特定植物的不适操作）
3. 结合用户记忆和植物知识库进行上下文感知的安全检查
4. 返回增强的安全检查结果
"""

from typing import Dict, Any, Optional, List
from datetime import datetime
from models.schemas import SafetyLevel, SafetyCheckResult


class SafetyLLMService:
    """LLM辅助安全检查增强服务"""

    SEASONAL_RISKS = {
        "winter_water": {
            "months": [11, 12, 1, 2],
            "keywords": ["浇水", "多浇水"],
            "risk": "冬季低温期浇水过多容易导致冻伤和烂根",
            "suggestion": "冬季应减少浇水频率，选择中午温暖时浇水",
        },
        "summer_fertilize": {
            "months": [7, 8],
            "keywords": ["施肥", "多施肥"],
            "risk": "盛夏高温期施肥可能烧伤根系",
            "suggestion": "盛夏应减少或停止施肥，避免高温施肥",
        },
        "spring_repot_late": {
            "months": [6, 7, 8],
            "keywords": ["换盆", "移盆"],
            "risk": "夏季换盆对植物冲击较大，恢复期长",
            "suggestion": "换盆最好在春季3-5月进行，夏季换盆需特别注意遮阴和保湿",
        },
        "autumn_prune": {
            "months": [10, 11],
            "keywords": ["修剪", "剪枝", "重剪"],
            "risk": "秋末修剪可能促发新芽，冬季来临前无法木质化",
            "suggestion": "秋季修剪宜轻不宜重，避免刺激新芽萌发",
        },
    }

    PLANT_SPECIFIC_RISKS = {
        "多肉": {
            "overwater": {
                "keywords": ["每天浇水", "多浇水", "保持湿润"],
                "risk": "多肉植物耐旱怕涝，过度浇水极易烂根",
                "suggestion": "多肉植物7-10天浇一次水，宁干勿湿",
            },
            "winter_water": {
                "keywords": ["浇水", "冬季浇水"],
                "months": [11, 12, 1, 2],
                "risk": "多肉冬季休眠期浇水容易导致烂根",
                "suggestion": "冬季多肉基本休眠，一月浇水一次即可甚至断水",
            },
        },
        "绿萝": {
            "cold_draft": {
                "keywords": ["放窗边", "放门口", "通风"],
                "months": [11, 12, 1, 2],
                "risk": "绿萝怕冷风吹，冬季放在风口容易冻伤",
                "suggestion": "冬季绿萝应远离风口和冷窗，保持10°C以上",
            },
        },
        "仙客来": {
            "high_temp": {
                "keywords": ["放室外", "暴晒", "太阳直射"],
                "months": [6, 7, 8],
                "risk": "仙客来怕热，夏季高温容易休眠甚至死亡",
                "suggestion": "仙客来夏季需放在阴凉通风处，避免高温",
            },
        },
    }

    def __init__(self):
        self.llm_service = None

    def check_seasonal_risks(
        self,
        message: str,
        plant_name: Optional[str] = None,
    ) -> Optional[SafetyCheckResult]:
        """
        检查季节性风险
        基于当前月份和用户操作判断是否存在季节性风险
        """
        current_month = datetime.now().month

        for risk_id, risk_data in self.SEASONAL_RISKS.items():
            if current_month not in risk_data["months"]:
                continue

            for keyword in risk_data["keywords"]:
                if keyword in message:
                    return SafetyCheckResult(
                        level=SafetyLevel.WARN,
                        keywords=[keyword],
                        message=f"⚠️ 季节性风险: {risk_data['risk']}",
                        suggestion=risk_data["suggestion"],
                    )

        return None

    def check_plant_specific_risks(
        self,
        message: str,
        plant_name: str,
    ) -> Optional[SafetyCheckResult]:
        """
        检查植物特有风险
        结合植物品种和用户操作判断
        """
        current_month = datetime.now().month

        for known_plant, risks in self.PLANT_SPECIFIC_RISKS.items():
            if known_plant not in plant_name and plant_name not in known_plant:
                continue

            for risk_id, risk_data in risks.items():
                if "months" in risk_data and current_month not in risk_data["months"]:
                    continue

                for keyword in risk_data["keywords"]:
                    if keyword in message:
                        return SafetyCheckResult(
                            level=SafetyLevel.WARN,
                            keywords=[keyword],
                            message=f"⚠️ {known_plant}特有风险: {risk_data['risk']}",
                            suggestion=risk_data["suggestion"],
                        )

        return None

    def check_contextual_risks(
        self,
        message: str,
        user_profile: str = "",
        plant_knowledge: str = "",
    ) -> Optional[SafetyCheckResult]:
        """
        基于上下文的风险检查
        结合用户画像和知识库判断
        """
        if "新手" in user_profile:
            complex_keywords = ["分株", "扦插", "嫁接", "播种", "组织培养"]
            for kw in complex_keywords:
                if kw in message:
                    return SafetyCheckResult(
                        level=SafetyLevel.WARN,
                        keywords=[kw],
                        message=f"⚠️ {kw}是较高级的养护操作",
                        suggestion=f"作为新手，建议先从简单养护做起。如需{kw}，建议查阅详细教程或咨询专业园艺师。",
                    )

        if "粗放" in user_profile or "不怎么管" in user_profile:
            demanding_keywords = ["每天", "定时", "精确", "严格"]
            care_keywords = ["浇水", "施肥", "光照"]
            has_demanding = any(kw in message for kw in demanding_keywords)
            has_care = any(kw in message for kw in care_keywords)
            if has_demanding and has_care:
                return SafetyCheckResult(
                    level=SafetyLevel.WARN,
                    keywords=["demanding_care"],
                    message="⚠️ 您之前表示养护风格偏粗放，精细化养护可能难以坚持",
                    suggestion="建议选择耐养护的植物品种，或设置智能提醒帮助坚持养护计划。",
                )

        return None

    async def check_with_llm(
        self,
        message: str,
        plant_name: Optional[str] = None,
        user_plants: Optional[List[Dict[str, Any]]] = None,
    ) -> Optional[SafetyCheckResult]:
        """
        使用LLM进行深度安全分析
        识别隐含风险（关键词规则无法覆盖的风险）
        """
        if self.llm_service is None:
            from app_services.llm_service import LLMService
            self.llm_service = LLMService()

        plant_context = ""
        if plant_name:
            plant_context = f"用户正在询问关于{plant_name}的养护。"
        if user_plants:
            plant_names = [p.get("name", "") for p in user_plants]
            plant_context += f"用户拥有的植物: {', '.join(plant_names[:5])}"

        prompt = f"""你是一个植物养护安全检查助手。请分析以下用户消息是否存在隐含的养护风险。

{plant_context}

用户消息: {message}

请判断是否存在以下类型的风险:
1. 不当的养护组合（如同时浇水+施肥）
2. 违反植物习性的操作
3. 环境与操作不匹配
4. 连续操作的累积风险

请返回JSON:
{{
  "has_risk": true/false,
  "risk_level": "safe" | "warn" | "block",
  "risk_description": "风险描述（如有）",
  "suggestion": "建议（如有）"
}}

如果无明显风险，返回 has_risk: false。只返回JSON。"""

        try:
            response = await self.llm_service.chat(
                message=prompt,
                conversation_history=[],
                plant_info=None,
                user_plants=user_plants or [],
            )

            import json
            json_str = response
            if "```json" in json_str:
                start = json_str.find("```json") + 7
                end = json_str.find("```", start)
                json_str = json_str[start:end].strip()
            elif "```" in json_str:
                start = json_str.find("```") + 3
                end = json_str.find("```", start)
                json_str = json_str[start:end].strip()

            start = json_str.find("{")
            end = json_str.rfind("}") + 1
            if start >= 0 and end > start:
                json_str = json_str[start:end]

            result = json.loads(json_str)

            if not result.get("has_risk", False):
                return None

            level_map = {
                "safe": SafetyLevel.SAFE,
                "warn": SafetyLevel.WARN,
                "block": SafetyLevel.BLOCK,
            }
            level = level_map.get(result.get("risk_level"), SafetyLevel.WARN)

            return SafetyCheckResult(
                level=level,
                keywords=["llm_detected"],
                message=f"⚠️ 隐含风险: {result.get('risk_description', '检测到潜在风险')}",
                suggestion=result.get("suggestion"),
            )

        except Exception:
            return None

    async def enhanced_safety_check(
        self,
        message: str,
        basic_safety_result: SafetyCheckResult,
        plant_name: Optional[str] = None,
        user_profile: str = "",
        plant_knowledge: str = "",
        user_plants: Optional[List[Dict[str, Any]]] = None,
        use_llm: bool = True,
    ) -> SafetyCheckResult:
        """
        增强的安全检查
        在基础关键词检查之后，进行季节性、植物特有、上下文和LLM检查

        优先级: BLOCK > URGENT > (LLM BLOCK) > WARN > SAFE
        """
        if basic_safety_result.level in (SafetyLevel.BLOCK, SafetyLevel.URGENT):
            return basic_safety_result

        seasonal_result = self.check_seasonal_risks(message, plant_name)
        if seasonal_result and seasonal_result.level == SafetyLevel.BLOCK:
            return seasonal_result

        plant_result = None
        if plant_name:
            plant_result = self.check_plant_specific_risks(message, plant_name)
            if plant_result and plant_result.level == SafetyLevel.BLOCK:
                return plant_result

        context_result = self.check_contextual_risks(message, user_profile, plant_knowledge)

        if use_llm and len(message) > 5:
            try:
                llm_result = await self.check_with_llm(message, plant_name, user_plants)
            except Exception:
                llm_result = None
            if llm_result and llm_result.level == SafetyLevel.BLOCK:
                return llm_result
        else:
            llm_result = None

        all_warns = [
            r for r in [basic_safety_result, seasonal_result, plant_result, context_result, llm_result]
            if r and r.level == SafetyLevel.WARN
        ]

        if all_warns:
            combined_keywords = []
            combined_messages = []
            for r in all_warns:
                combined_keywords.extend(r.keywords)
                combined_messages.append(r.message)

            best_suggestion = None
            for r in all_warns:
                if r.suggestion:
                    best_suggestion = r.suggestion
                    break

            return SafetyCheckResult(
                level=SafetyLevel.WARN,
                keywords=combined_keywords,
                message=" | ".join(combined_messages[:2]),
                suggestion=best_suggestion,
            )

        return basic_safety_result
