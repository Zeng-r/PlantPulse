"""
意图识别服务 - 三层架构实现
第一层：正则快速匹配
第二层：AI提示词识别
第三层：安全检查规则
"""

import re
from typing import Optional, Dict, Any, List, Tuple
from models.schemas import (
    IntentType, IntentCategory, SafetyLevel,
    IntentRecognitionResult, SafetyCheckResult
)
from app_services.llm_service import LLMService
import json


class IntentService:
    """意图识别服务 - 三层架构"""
    
    def __init__(self):
        self.llm_service = None  # 延迟初始化，避免循环依赖
        
        # ==================== 第一层：正则匹配词库 ====================
        self.regex_patterns = {
            # 寒暄问候类
            IntentType.GREETING_HELLO: [
                r'^(你好|您好|hi|hello|嗨|哈喽|在吗|在不在)$',
                r'^(早上好|下午好|晚上好|早安|晚安)$',
            ],
            IntentType.GREETING_THANKS: [
                r'^(谢谢|感谢|多谢|thanks|thank you)$',
                r'^(太感谢了|非常感谢|谢谢你)$',
            ],
            IntentType.GREETING_BYE: [
                r'^(再见|拜拜|bye|goodbye|下次见)$',
            ],
            IntentType.GREETING_CONFIRM: [
                r'^(好的|嗯|行|可以|没问题|ok|okay)$',
                r'^(知道了|明白|了解)$',
            ],
            
            # 植物养护类 - 简单查询
            IntentType.CARE_WATER: [
                r'^(浇水|要浇水吗|该浇水了吗)$',
                r'^(什么时候浇水|多久浇水)$',
            ],
            IntentType.INFO_LIST: [
                r'^(我的植物|植物列表|有哪些植物)$',
                r'^(看看我的植物|显示植物)$',
            ],
            IntentType.GENERAL_HELP: [
                r'^(帮助|help|怎么用|使用说明)$',
                r'^(你能做什么|功能介绍)$',
            ],
        }
        
        # 第一层匹配的固定回复
        self.fixed_responses = {
            IntentType.GREETING_HELLO: "你好！我是小植，你的植物养护助手。我可以帮你识别植物、提供养护建议、诊断植物健康问题。有什么我可以帮你的吗？",
            IntentType.GREETING_THANKS: "不客气！很高兴能帮到你。如果还有其他问题，随时问我哦！",
            IntentType.GREETING_BYE: "再见！记得照顾好你的植物哦，有问题随时来找我～",
            IntentType.GREETING_CONFIRM: "好的，我记下了！",
            IntentType.CARE_WATER: "让我看看你的植物情况，帮你判断是否需要浇水。",
            IntentType.INFO_LIST: "让我查看一下你的植物清单。",
            IntentType.GENERAL_HELP: "我是小植，可以帮你：\n1. 🌿 识别植物品种（上传图片）\n2. 💧 提供养护建议（浇水、光照、施肥等）\n3. 🩺 诊断植物健康问题\n4. 📝 记录养护操作\n5. ⏰ 设置养护提醒\n\n直接告诉我你的问题，或者上传植物图片开始吧！",
        }
        
        # ==================== 第三层：安全检查关键词 ====================
        # 绝对禁止关键词
        self.block_keywords = {
            "危险操作": ["喷农药", "洒农药", "用农药", "施农药", "喷毒药"],
            "极端环境": ["放冰箱", "放烤箱", "用火烧", "用开水", "倒开水"],
            "有害物质": ["倒醋", "倒盐", "倒油", "倒酒", "倒牛奶", "倒可乐"],
        }
        
        # 条件警告关键词
        self.warn_keywords = {
            "过度养护": {
                "keywords": ["每天浇水", "一天浇三次", "一直浇水", "不停浇水"],
                "message": "⚠️ 过度浇水可能导致植物烂根，建议根据植物特性调整浇水频率。",
            },
            "不当操作": {
                "keywords": ["不浇水", "不施肥", "不换盆", "不管了", "扔掉"],
                "message": "⚠️ 植物需要定期养护才能健康成长，建议不要完全放弃养护。",
            },
            "环境风险": {
                "keywords": ["放室外暴晒", "放太阳下晒", "零下", "结冰"],
                "message": "⚠️ 极端环境可能伤害植物，建议根据植物特性提供适宜环境。",
            },
        }
        
        # 建议专业咨询关键词
        self.urgent_keywords = [
            "全部枯萎", "完全枯死", "根全部烂了", "严重烂根",
            "大面积腐烂", "全部发黑", "整株死亡", "彻底死了"
        ]
    
    # ==================== 第一层：正则快速匹配 ====================
    
    def first_layer_match(self, message: str) -> Optional[IntentRecognitionResult]:
        """
        第一层：正则快速匹配
        处理无歧义的简单消息，零成本
        
        Args:
            message: 用户消息
            
        Returns:
            如果匹配成功返回意图识别结果，否则返回None
        """
        # 长度限制：15字以内的简单消息才进行正则匹配
        if len(message) > 15:
            return None
        
        # 标准化消息（去除首尾空格，转小写）
        normalized_msg = message.strip().lower()
        
        # 遍历所有正则模式进行匹配
        for intent_type, patterns in self.regex_patterns.items():
            for pattern in patterns:
                if re.match(pattern, normalized_msg, re.IGNORECASE):
                    # 确定意图大类
                    category = self._get_category_by_intent(intent_type)
                    
                    return IntentRecognitionResult(
                        intent=intent_type,
                        category=category,
                        confidence=1.0,  # 正则匹配置信度为1
                        reasoning=f"正则匹配成功：{pattern}",
                        layer=1
                    )
        
        return None
    
    def get_fixed_response(self, intent: IntentType) -> Optional[str]:
        """获取第一层匹配的固定回复"""
        return self.fixed_responses.get(intent)
    
    # ==================== 第二层：AI提示词识别 ====================
    
    async def second_layer_recognize(
        self, 
        message: str,
        plant_info: Optional[Dict[str, Any]] = None,
        user_plants: Optional[List[Dict[str, Any]]] = None
    ) -> IntentRecognitionResult:
        """
        第二层：AI提示词识别
        处理复杂语义并提取参数
        
        Args:
            message: 用户消息
            plant_info: 当前植物信息
            user_plants: 用户植物列表
            
        Returns:
            意图识别结果
        """
        # 构建提示词
        prompt = self._build_intent_prompt(message, plant_info, user_plants)
        
        # 延迟初始化LLM服务
        if self.llm_service is None:
            self.llm_service = LLMService()
        
        # 调用LLM进行意图识别（不注入plant_info/user_plants到message，避免输入过长）
        response = await self.llm_service.chat(
            message=prompt,
            conversation_history=[],
            plant_info=None,
            user_plants=[]
        )
        
        # 解析LLM返回的JSON
        try:
            # 提取JSON部分
            json_str = self._extract_json(response)
            result_data = json.loads(json_str)
            
            # 构建结果对象
            intent_type = IntentType(result_data.get("intent", "general_chat"))
            category = self._get_category_by_intent(intent_type)
            
            return IntentRecognitionResult(
                intent=intent_type,
                category=category,
                confidence=result_data.get("confidence", 0.8),
                reasoning=result_data.get("reasoning", ""),
                extractedData=result_data.get("extractedData"),
                layer=2
            )
        except (json.JSONDecodeError, ValueError) as e:
            # 解析失败，返回通用对话意图
            return IntentRecognitionResult(
                intent=IntentType.GENERAL_CHAT,
                category=IntentCategory.GENERAL,
                confidence=0.5,
                reasoning=f"AI识别解析失败: {str(e)}",
                layer=2
            )
    
    def _build_intent_prompt(
        self,
        message: str,
        plant_info: Optional[Dict[str, Any]],
        user_plants: Optional[List[Dict[str, Any]]]
    ) -> str:
        """构建意图识别提示词"""
        
        context_info = ""
        if plant_info:
            context_info += f"\n当前植物：{plant_info.get('name', '未知')}"
        if user_plants:
            context_info += f"\n用户拥有 {len(user_plants)} 株植物"
        
        prompt = """你是一个专业的植物养护助手的意图识别模块。请分析用户消息的意图，并返回JSON格式的结果。

## 身份定义
- 助手名称：小植
- 服务对象：植物养护爱好者
- 核心价值：帮助用户科学养护植物，解决养护问题

## 意图分类体系

### 1. 寒暄问候类 (greeting)
- greeting_hello: 打招呼（你好、hi、在吗）
- greeting_thanks: 感谢（谢谢、多谢）
- greeting_bye: 告别（再见、拜拜）
- greeting_confirm: 确认（好的、嗯、知道了）

### 2. 植物养护类 (plant_care)
- care_water: 浇水相关（什么时候浇水、怎么浇水、浇水多了）
- care_fertilize: 施肥相关（施肥、肥料、营养）
- care_light: 光照相关（光照、晒太阳、光线）
- care_temperature: 温度相关（温度、冷、热）
- care_repot: 换盆相关（换盆、移盆、盆太小）
- care_prune: 修剪相关（修剪、剪枝、黄叶）
- care_record: 记录养护操作（我今天浇水了、刚施过肥）
- care_reminder: 养护提醒（提醒我浇水、设置提醒）
- care_travel: 出行/外出期间的植物照料（出差、出门、旅游、外出、不在家时的植物怎么办）

### 3. 植物健康类 (plant_health)
- health_diagnose: 症状诊断（叶子发黄、叶子枯萎、有虫子、长斑、烂根、掉叶）——仅当消息明确描述了植物出现了异常症状时才使用
- health_check: 健康检查（植物健康吗、状态怎么样）
- health_treat: 治疗建议（怎么治、用什么药）

### 4. 植物信息类 (plant_info)
- info_identify: 植物识别（这是什么植物、帮我看看）
- info_query: 信息查询（绿萝怎么养、多肉养护方法）
- info_list: 植物列表（我的植物、有哪些植物）

### 5. 通用对话类 (general)
- general_chat: 普通对话（其他问题）
- general_help: 帮助请求（帮助、怎么用）

## 意图优先级规则（非常重要，严格遵守）
1. health_diagnose 仅用于用户描述了植物具体的异常症状（发黄、枯萎、有虫、长斑、烂根、掉叶、卷叶、发黑等）。如果用户只是询问养护方法、出行安排、浇水频率等，即使语气中带有担忧（"怎么办"），也绝不要识别为 health_diagnose
2. 出行/外出期间植物照料（出差、旅游、出门、不在家）→ 识别为 care_travel
3. 如果消息包含养护操作记录（我今天...了、刚...），优先识别为 care_record
4. 如果消息询问具体养护方法（怎么浇水、什么时候施肥），识别为对应的 care_xxx
5. 如果消息询问植物信息（这是什么、怎么养），识别为 info_query 或 info_identify
6. 以上都不匹配则识别为 general_chat

## 用户消息
""" + message + """
""" + context_info + """

## 请返回JSON格式结果
{{
  "intent": "意图类型（从上述列表中选择）",
  "confidence": 0.95,
  "reasoning": "推理过程说明",
  "extractedData": {{
    // 根据意图提取相关数据
    // 例如：care_water 可能提取 {{"plant": "绿萝", "question": "什么时候浇水"}}
    // health_diagnose 可能提取 {{"symptoms": ["叶子发黄", "枯萎"], "plant": "绿萝"}}
  }}
}}

请只返回JSON，不要有其他内容。"""
        
        return prompt
    
    def _extract_json(self, text: str) -> str:
        """从文本中提取JSON部分"""
        # 尝试找到JSON代码块
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            return text[start:end].strip()
        elif "```" in text:
            start = text.find("```") + 3
            end = text.find("```", start)
            return text[start:end].strip()
        
        # 尝试找到JSON对象
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end != 0:
            return text[start:end]
        
        return text
    
    # ==================== 第三层：安全检查规则 ====================
    
    def third_layer_safety_check(
        self,
        message: str,
        intent_result: IntentRecognitionResult
    ) -> SafetyCheckResult:
        """
        第三层：安全检查规则
        强制规则兜底保护
        
        Args:
            message: 用户消息
            intent_result: 意图识别结果
            
        Returns:
            安全检查结果
        """
        # 1. 检查绝对禁止关键词
        for category, keywords in self.block_keywords.items():
            for keyword in keywords:
                if keyword in message:
                    return SafetyCheckResult(
                        level=SafetyLevel.BLOCK,
                        keywords=[keyword],
                        message=f"🚫 检测到危险操作：{keyword}",
                        suggestion="这个操作可能对植物造成伤害，建议不要这样做。"
                    )
        
        # 2. 检查条件警告关键词
        for category, warn_data in self.warn_keywords.items():
            for keyword in warn_data["keywords"]:
                if keyword in message:
                    return SafetyCheckResult(
                        level=SafetyLevel.WARN,
                        keywords=[keyword],
                        message=warn_data["message"],
                        suggestion="建议先了解植物的正确养护方法。"
                    )
        
        # 3. 检查建议专业咨询关键词
        for keyword in self.urgent_keywords:
            if keyword in message:
                return SafetyCheckResult(
                    level=SafetyLevel.URGENT,
                    keywords=[keyword],
                    message="⚠️ 植物情况比较严重，建议咨询专业园艺师或植物医生。",
                    suggestion="可以拍照到专业植物诊所或园艺店咨询。"
                )
        
        # 4. 通过安全检查
        return SafetyCheckResult(
            level=SafetyLevel.SAFE,
            keywords=[],
            message="安全检查通过"
        )
    
    # ==================== 三层整合 ====================
    
    async def recognize(
        self,
        message: str,
        plant_info: Optional[Dict[str, Any]] = None,
        user_plants: Optional[List[Dict[str, Any]]] = None
    ) -> Tuple[IntentRecognitionResult, SafetyCheckResult]:
        """
        三层意图识别整合
        
        流程：
        1. 第一层：正则快速匹配（零成本）
        2. 第二层：AI提示词识别（处理复杂语义）
        3. 第三层：安全检查规则（兜底保护）
        
        Args:
            message: 用户消息
            plant_info: 当前植物信息
            user_plants: 用户植物列表
            
        Returns:
            (意图识别结果, 安全检查结果)
        """
        # 第一层：正则快速匹配
        intent_result = self.first_layer_match(message)
        
        # 如果第一层匹配成功，直接进入第三层安全检查
        if intent_result is None:
            # 第二层：AI提示词识别
            intent_result = await self.second_layer_recognize(
                message, plant_info, user_plants
            )
        
        # 第三层：安全检查
        safety_result = self.third_layer_safety_check(message, intent_result)
        
        # 将安全检查结果添加到意图识别结果中
        intent_result.safetyCheck = safety_result.model_dump()
        
        return intent_result, safety_result
    
    # ==================== 辅助方法 ====================
    
    def _get_category_by_intent(self, intent: IntentType) -> IntentCategory:
        """根据子意图获取大类"""
        category_mapping = {
            # 寒暄问候类
            IntentType.GREETING_HELLO: IntentCategory.GREETING,
            IntentType.GREETING_THANKS: IntentCategory.GREETING,
            IntentType.GREETING_BYE: IntentCategory.GREETING,
            IntentType.GREETING_CONFIRM: IntentCategory.GREETING,
            
            # 植物养护类
            IntentType.CARE_WATER: IntentCategory.PLANT_CARE,
            IntentType.CARE_FERTILIZE: IntentCategory.PLANT_CARE,
            IntentType.CARE_LIGHT: IntentCategory.PLANT_CARE,
            IntentType.CARE_TEMPERATURE: IntentCategory.PLANT_CARE,
            IntentType.CARE_REPOT: IntentCategory.PLANT_CARE,
            IntentType.CARE_PRUNE: IntentCategory.PLANT_CARE,
            IntentType.CARE_RECORD: IntentCategory.PLANT_CARE,
            IntentType.CARE_REMINDER: IntentCategory.PLANT_CARE,
            IntentType.CARE_TRAVEL: IntentCategory.PLANT_CARE,

            # 植物健康类
            IntentType.HEALTH_DIAGNOSE: IntentCategory.PLANT_HEALTH,
            IntentType.HEALTH_CHECK: IntentCategory.PLANT_HEALTH,
            IntentType.HEALTH_TREAT: IntentCategory.PLANT_HEALTH,
            
            # 植物信息类
            IntentType.INFO_IDENTIFY: IntentCategory.PLANT_INFO,
            IntentType.INFO_QUERY: IntentCategory.PLANT_INFO,
            IntentType.INFO_LIST: IntentCategory.PLANT_INFO,
            
            # 通用对话类
            IntentType.GENERAL_CHAT: IntentCategory.GENERAL,
            IntentType.GENERAL_HELP: IntentCategory.GENERAL,
        }
        
        return category_mapping.get(intent, IntentCategory.GENERAL)
