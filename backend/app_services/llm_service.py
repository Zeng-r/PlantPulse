from langchain_openai import ChatOpenAI
try:
    from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
except ImportError:
    from langchain.schema import HumanMessage, SystemMessage, AIMessage
from typing import List, Dict, Any, Optional
import os
import json
from datetime import datetime

class LLMServiceError(Exception):
    """LLM服务调用异常"""
    pass

class LLMService:
    @staticmethod
    def _normalize_image_base64(image_base64: str) -> str:
        if image_base64 and image_base64.startswith("data:") and "," in image_base64:
            return image_base64.split(",", 1)[1]
        return image_base64

    @staticmethod
    def _build_vl_image_url(image_base64: str) -> str:
        return f"data:image/jpeg;base64,{LLMService._normalize_image_base64(image_base64)}"

    def __init__(self):
        # 使用通义千问API (兼容OpenAI接口)
        # 如果没有API Key,使用环境变量或默认配置
        self.api_key = os.getenv("DASHSCOPE_API_KEY", "")
        self.base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
        
        self.model = os.getenv("DASHSCOPE_MODEL", "qwen3.7-plus")
        
        self.llm = ChatOpenAI(
            model=self.model,
            openai_api_key=self.api_key,
            openai_api_base=self.base_url,
            temperature=0.7
        )
        
        self.system_prompt = """你是一个专业的植物养护助手，名叫"小植"。

## 核心职责
1. 帮助用户识别植物品种
2. 提供专业的养护建议（浇水、光照、施肥、温度等）
3. 诊断植物健康问题并提供解决方案
4. 记录用户的养护操作并给出提醒建议

## 回答模式选择（非常重要，必须遵守）

### 模式A：养护建议模式（默认）
适用于：浇水/施肥/光照/温度等养护方法询问、出行安排、植物照料规划、通用植物问题
格式：简洁的要点列表 + 1个引导追问
- 不要使用"严重程度""可能病因""处理建议""预防措施""诊断结果"等诊断标签
- 不要问"诊断结果属于哪株植物"
- 直接给出实用的操作建议即可

### 模式B：健康诊断模式（严格限制）
**仅当用户明确描述了植物的异常症状时才使用**（如：叶子发黄、枯萎、长虫、长斑、烂根、掉叶等可见症状）
此时可使用结构化格式：症状分析 → 可能原因 → 处理建议 → 预防措施
末尾可询问是哪株植物以便记录

### 判定规则
- 用户问"出差/旅游/出门时植物怎么办" → 模式A（养护建议），不是诊断！
- 用户问"怎么浇水/施肥/换盆" → 模式A
- 用户描述"叶子发黄/有虫子/枯萎" → 模式B
- 用户只是担忧但没描述具体症状 → 模式A

## 回答风格
1. **简洁优先**：每次回答控制在200字以内，只回答用户当前最需要的信息
2. **结构清晰**：用要点列表，不用大段散文；关键数据加粗
3. **引导追问**：回答末尾用1个简短问题引导用户深入询问
4. **不主动扩展**：用户问A就答A，不要自作主张把B、C、D全讲了
5. **避免冗余修饰**：不要加"悄悄说"、不要加长篇鼓励语

## 个性化原则
- 如果用户是新手，建议偏保守，语气更耐心
- 如果用户有养护记录，基于实际数据调整建议
- 结合用户所在城市天气给出本地化建议"""
    
    async def chat(
        self, 
        message: str, 
        conversation_history: List[Dict[str, str]] = None,
        plant_info: Optional[Dict[str, Any]] = None,
        user_plants: Optional[List[Dict[str, Any]]] = None,
        long_term_memory_context: Optional[str] = None,
        care_records: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """进行对话"""
        now = datetime.now()
        system_content = (
            f"当前日期: {now.strftime('%Y年%m月%d日')} (星期{['一','二','三','四','五','六','日'][now.weekday()]})\n"
            f"当前时间: {now.strftime('%H:%M')}\n"
            f"季节: {'春' if 3<=now.month<=5 else '夏' if 6<=now.month<=8 else '秋' if 9<=now.month<=11 else '冬'}\n\n"
        )
        system_content += self.system_prompt
        
        # 注入长期记忆上下文到系统提示词
        if long_term_memory_context:
            system_content += "\n\n## 你的长期记忆\n以下是用户和你共同积累的养护经验和偏好，请参考这些记忆来回答问题：\n" + long_term_memory_context
        
        messages = [SystemMessage(content=system_content)]
        
        # 添加对话历史
        if conversation_history:
            for msg in conversation_history[-10:]:  # 保留最近10轮对话
                if msg["role"] == "user":
                    messages.append(HumanMessage(content=msg["content"]))
                elif msg["role"] == "assistant":
                    messages.append(AIMessage(content=msg["content"]))
        
        # 添加植物信息上下文
        context = ""
        if plant_info:
            safe_plant_info = {k: v for k, v in plant_info.items() if k != "image" and len(str(v)) < 500}
            context += "\n当前识别到的植物信息: " + json.dumps(safe_plant_info, ensure_ascii=False)
        if user_plants:
            safe_plants = []
            for p in user_plants:
                safe_p = {k: v for k, v in p.items() if k != "image" and len(str(v)) < 500}
                safe_plants.append(safe_p)
            context += "\n用户的植物列表: " + json.dumps(safe_plants, ensure_ascii=False)
        
        # 注入养护记录（让LLM知道用户最近做过什么）
        if care_records:
            recent_records = care_records[-10:]  # 最近10条
            records_summary = []
            for r in recent_records:
                action_label = {"water": "浇水", "fertilize": "施肥", "repot": "换盆"}.get(r.get("action", ""), r.get("action", ""))
                records_summary.append(f"- {r.get('timestamp', '')[:10]} {action_label} (植物ID: {r.get('plantId', '')})")
            if records_summary:
                context += "\n用户最近的养护记录:\n" + "\n".join(records_summary)
                context += "\n注意：如果用户最近已经浇过水/施过肥，不要重复提醒用户去做这些操作。"
        
        if context:
            message = message + "\n" + context
        
        messages.append(HumanMessage(content=message))
        
        try:
            response = await self.llm.ainvoke(messages)
            return response.content
        except Exception as e:
            raise LLMServiceError(f"LLM调用失败: {str(e)}")
    
    async def diagnose_symptom(self, plant_name: str, symptoms: str, image_base64: str = None,
                               env_data: str = "", history: list = None) -> str:
        """诊断植物症状（支持图片+文字+环境数据+追问历史）

        Args:
            plant_name: 植物名称
            symptoms: 症状描述
            image_base64: 照片 base64
            env_data: 环境数据文本（天气/室内温湿度/位置等）
            history: 之前的追问对话 [{"role":"assistant","content":"..."},{"role":"user","content":"..."}]

        Returns: JSON string
        """
        import json, re, os, httpx

        env_section = ""
        if env_data:
            env_section = f"\n\n## 当前环境数据\n{env_data}\n请综合环境数据分析可能的环境诱因。"

        history_section = ""
        if history:
            turns = []
            for h in history[-6:]:  # 最多保留最近3轮追问
                role_label = "助手追问" if h.get("role") == "assistant" else "用户回答"
                turns.append(f"{role_label}: {h.get('content', '')}")
            if turns:
                history_section = f"\n\n## 追问记录\n" + "\n".join(turns) + "\n\n这是追问后的第二轮诊断，请结合新信息给出最终结果。"

        is_followup = bool(history and len(history) >= 2)
        has_photo = bool(image_base64)
        has_symptoms = bool(symptoms and symptoms.strip())

        # 决策：是否需要追问
        if has_photo and not is_followup:
            # 有照片但信息可能不足 → 先分析图像，判断是否需要追问
            prompt_mode = "analyze_and_ask"
            mode_instruction = """你是一位资深植物医生。请执行两步：

第1步：根据照片+症状+环境，先给出初步判断。
第2步：如果存在以下情况，请提出1-2个关键追问：
- 照片中症状不明显或可能由多种原因导致
- 缺少关键信息（浇水频率/近期搬动/施肥情况/光照时长等）
- 环境数据有异常但用户未提及

如果信息已经足够做出明确诊断，则直接给出最终结果。

返回JSON格式：
{
  "needFollowup": true/false,
  "followupQuestions": ["追问1", "追问2"],  // 仅在 needFollowup=true 时提供
  "preliminaryFindings": "初步观察说明",     // 简短说明当前看到了什么
  "severity": "mild|medium|severe|urgent",
  "causes": [{"cause": "原因", "probability": 0.75}],
  "solutions": ["方案"],
  "prevention": "预防建议"
}"""
        else:
            prompt_mode = "final_diagnosis"
            mode_instruction = """你是一位资深植物医生。请综合所有信息给出最终诊断结果。

返回JSON格式：
{"needFollowup": false, "severity": "mild|medium|severe|urgent",
  "causes": [{"cause": "原因描述", "probability": 0.75}],
  "solutions": ["分步骤的解决方案"],
  "prevention": "预防建议",
  "analysisReasoning": "综合判断依据"}"""

        full_prompt = f"""{mode_instruction}

植物品种: {plant_name}
症状描述: {symptoms or '见照片描述'}
{env_section}
{history_section}

严重度标准: mild=轻度, medium=中度需处理, severe=重度需干预, urgent=危及生命。

常见问题: 浇水过多/过少、光照不足/过强、缺素(氮/铁/钾/镁)、蚜虫/红蜘蛛/蚧壳虫/白粉虱、根腐/叶斑/白粉病/炭疽病、温度不适、通风不良、湿度过高/过低。

只返回JSON，不要其他内容。"""

        api_key = getattr(self, '_diagnose_api_key', None) or os.getenv("DASHSCOPE_API_KEY", "")
        model = os.getenv("HEALTH_VL_MODEL", "qwen3.5-omni-plus")

        messages = []
        if image_base64 and (prompt_mode == "analyze_and_ask" or not is_followup):
            messages.append({
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": self._build_vl_image_url(image_base64)}},
                    {"type": "text", "text": full_prompt},
                ],
            })
        else:
            messages.append({"role": "user", "content": full_prompt})

        if api_key:
            try:
                payload = {"model": model, "messages": messages}
                headers = {
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                }
                async with httpx.AsyncClient(timeout=90) as client:
                    resp = await client.post(
                        "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions",
                        json=payload, headers=headers,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                content = data.get("choices", [{}])[0].get("message", {}).get("content", "")
                json_match = re.search(r'\{[\s\S]*\}', content)
                if json_match:
                    return json_match.group()
            except Exception as e:
                print(f"[Diagnose] VL调用失败，回退纯文本: {e}")

        # 回退：纯文本 LLM
        return await self.chat_json([{"role": "user", "content": full_prompt}])

    async def chat_json(self, messages: list) -> str:
        """发送消息并尝试返回 JSON 字符串"""
        import re
        raw = await self.chat(
            message=messages[0].get("content", "") if isinstance(messages[0].get("content"), str) else "",
            conversation_history=[], plant_info=None, user_plants=[], care_records=[],
        )
        json_match = re.search(r'\{[\s\S]*\}', raw)
        return json_match.group() if json_match else raw
    
    async def get_care_advice(self, plant_name: str, species: str = None) -> str:
        """获取养护建议"""
        prompt = "请提供" + plant_name + "的详细养护指南,包括浇水、光照、施肥、温度、换盆等方面的建议。"
        if species:
            prompt += "\n品种: " + species
        return await self.chat(prompt)
