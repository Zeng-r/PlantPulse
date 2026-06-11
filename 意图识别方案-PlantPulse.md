# 意图识别方案 — PlantPulse植物养护助手

## 一、作业背景

本项目为 **PlantPulse 植物养护助手**，一个AI驱动的植物养护应用，帮助用户科学养护植物。核心功能包括：植物品种识别、养护建议、症状诊断、智能提醒等。

本方案基于意图识别三层架构设计，为植物养护场景定制完整的意图识别体系：

- **第一层**：正则快速匹配，零成本处理寒暄问候等简单消息
- **第二层**：AI提示词识别，处理复杂的养护咨询和症状诊断
- **第三层**：安全检查规则，防止危险操作和不当养护建议

---

## 二、意图分类体系设计

### 2.1 大类划分

根据植物养护场景，将用户意图划分为 **5个大类**：

| 大类 | 说明 | 典型场景 |
|------|------|---------|
| **寒暄问候** (greeting) | 简单的社交互动 | 打招呼、感谢、告别、确认 |
| **植物养护** (plant_care) | 养护操作相关 | 浇水、施肥、光照、换盆、修剪 |
| **植物健康** (plant_health) | 健康问题诊断 | 症状诊断、健康检查、治疗建议 |
| **植物信息** (plant_info) | 信息查询相关 | 植物识别、养护方法查询、植物列表 |
| **通用对话** (general) | 其他对话 | 普通聊天、帮助请求 |

### 2.2 子意图定义

每个大类下定义具体的子意图，共 **18个子意图**：

#### 寒暄问候类 (4个)
- `greeting_hello`: 打招呼（你好、hi、在吗）
- `greeting_thanks`: 感谢（谢谢、多谢）
- `greeting_bye`: 告别（再见、拜拜）
- `greeting_confirm`: 确认（好的、嗯、知道了）

#### 植物养护类 (8个)
- `care_water`: 浇水相关（什么时候浇水、怎么浇水）
- `care_fertilize`: 施肥相关（施肥、肥料、营养）
- `care_light`: 光照相关（光照、晒太阳、光线）
- `care_temperature`: 温度相关（温度、冷、热）
- `care_repot`: 换盆相关（换盆、移盆、盆太小）
- `care_prune`: 修剪相关（修剪、剪枝、黄叶）
- `care_record`: 记录养护操作（我今天浇水了、刚施过肥）
- `care_reminder`: 养护提醒（提醒我浇水、设置提醒）

#### 植物健康类 (3个)
- `health_diagnose`: 症状诊断（叶子发黄、叶子枯萎、有虫子）
- `health_check`: 健康检查（植物健康吗、状态怎么样）
- `health_treat`: 治疗建议（怎么治、用什么药）

#### 植物信息类 (3个)
- `info_identify`: 植物识别（这是什么植物、帮我看看）
- `info_query`: 信息查询（绿萝怎么养、多肉养护方法）
- `info_list`: 植物列表（我的植物、有哪些植物）

#### 通用对话类 (2个)
- `general_chat`: 普通对话（其他问题）
- `general_help`: 帮助请求（帮助、怎么用）

---

## 三、第一层：正则匹配词库

### 3.1 词库分类

| 类型 | 关键词列表 | 匹配示例 | 处理方式 |
|------|-----------|---------|---------|
| **打招呼** | 你好、您好、hi、hello、嗨、哈喽、在吗、在不在、早上好、下午好、晚上好、早安、晚安 | "你好" → 问候回复 | 直接返回固定回复 |
| **感谢** | 谢谢、感谢、多谢、thanks、thank you、太感谢了、非常感谢、谢谢你 | "谢谢" → 感谢回复 | 直接返回固定回复 |
| **告别** | 再见、拜拜、bye、goodbye、下次见 | "再见" → 告别回复 | 直接返回固定回复 |
| **确认** | 好的、嗯、行、可以、没问题、ok、okay、知道了、明白、了解 | "好的" → 确认回复 | 直接返回固定回复 |
| **浇水查询** | 浇水、要浇水吗、该浇水了吗、什么时候浇水、多久浇水 | "浇水" → 浇水提示 | 路由执行 |
| **植物列表** | 我的植物、植物列表、有哪些植物、看看我的植物、显示植物 | "我的植物" → 列表查询 | 路由执行 |
| **帮助请求** | 帮助、help、怎么用、使用说明、你能做什么、功能介绍 | "帮助" → 功能介绍 | 直接返回固定回复 |

### 3.2 匹配规则

- **匹配方式**：精确匹配（使用正则表达式 `^...$`）
- **长度限制**：15字以内
- **原因说明**：
  - 使用精确匹配避免误判，例如"你好吗"不应匹配为打招呼
  - 15字限制确保只处理简单无歧义的消息，复杂消息交给第二层AI识别
  - 正则匹配零成本、响应快，适合高频简单场景

### 3.3 词库统计

- **总词数**：37个关键词
- **覆盖场景**：日常寒暄、简单确认、告别、基础养护查询、帮助请求
- **覆盖率**：约占日常对话的30%

### 3.4 第一层实现效果

**代码位置**：`backend/app_services/intent_service.py`

**核心代码**：
```python
def first_layer_match(self, message: str) -> Optional[IntentRecognitionResult]:
    """第一层：正则快速匹配"""
    # 长度限制：15字以内的简单消息
    if len(message) > 15:
        return None
    
    normalized_msg = message.strip().lower()
    
    # 遍历所有正则模式进行匹配
    for intent_type, patterns in self.regex_patterns.items():
        for pattern in patterns:
            if re.match(pattern, normalized_msg, re.IGNORECASE):
                category = self._get_category_by_intent(intent_type)
                return IntentRecognitionResult(
                    intent=intent_type,
                    category=category,
                    confidence=1.0,
                    reasoning=f"正则匹配成功：{pattern}",
                    layer=1
                )
    
    return None
```

**测试示例**：
```
用户输入："你好"
识别结果：intent=greeting_hello, confidence=1.0, layer=1
固定回复："你好！我是小植，你的植物养护助手..."

用户输入："谢谢"
识别结果：intent=greeting_thanks, confidence=1.0, layer=1
固定回复："不客气！很高兴能帮到你..."
```

---

## 四、第二层：AI提示词模板

### 4.1 身份定义

- **助手名称**：小植
- **服务对象**：植物养护爱好者
- **核心价值**：帮助用户科学养护植物，解决养护问题，提供个性化建议

### 4.2 意图分类表

| 大类 | 子意图 | 名称 | 用户示例 | 说明 |
|------|--------|------|---------|------|
| 寒暄问候 | greeting_hello | 打招呼 | 「你好」「hi」 | 用户打招呼 |
| 寒暄问候 | greeting_thanks | 感谢 | 「谢谢」「多谢」 | 用户表示感谢 |
| 寒暄问候 | greeting_bye | 告别 | 「再见」「拜拜」 | 用户告别 |
| 寒暄问候 | greeting_confirm | 确认 | 「好的」「知道了」 | 用户确认 |
| 植物养护 | care_water | 浇水相关 | 「什么时候浇水」「怎么浇水」 | 浇水咨询 |
| 植物养护 | care_fertilize | 施肥相关 | 「要施肥吗」「用什么肥料」 | 施肥咨询 |
| 植物养护 | care_light | 光照相关 | 「需要晒太阳吗」「光照不足」 | 光照咨询 |
| 植物养护 | care_temperature | 温度相关 | 「怕冷吗」「适合什么温度」 | 温度咨询 |
| 植物养护 | care_repot | 换盆相关 | 「要换盆吗」「盆太小了」 | 换盆咨询 |
| 植物养护 | care_prune | 修剪相关 | 「怎么修剪」「黄叶要剪吗」 | 修剪咨询 |
| 植物养护 | care_record | 记录养护 | 「我今天浇水了」「刚施过肥」 | 记录操作 |
| 植物养护 | care_reminder | 养护提醒 | 「提醒我浇水」「设置提醒」 | 设置提醒 |
| 植物健康 | health_diagnose | 症状诊断 | 「叶子发黄了」「有虫子」 | 诊断问题 |
| 植物健康 | health_check | 健康检查 | 「植物健康吗」「状态怎么样」 | 检查健康 |
| 植物健康 | health_treat | 治疗建议 | 「怎么治」「用什么药」 | 治疗咨询 |
| 植物信息 | info_identify | 植物识别 | 「这是什么植物」 | 识别品种 |
| 植物信息 | info_query | 信息查询 | 「绿萝怎么养」 | 查询养护方法 |
| 植物信息 | info_list | 植物列表 | 「我的植物」 | 查看列表 |
| 通用对话 | general_chat | 普通对话 | 「今天天气不错」 | 普通聊天 |
| 通用对话 | general_help | 帮助请求 | 「帮助」「怎么用」 | 请求帮助 |

### 4.3 意图优先级规则

当消息可能匹配多个意图时，按以下优先级判断：

1. **症状诊断优先**：如果消息包含明确的症状描述（发黄、枯萎、有虫、烂根等），优先识别为 `health_diagnose`
2. **养护记录优先**：如果消息包含养护操作记录（我今天...了、刚...），优先识别为 `care_record`
3. **具体养护咨询**：如果消息询问具体养护方法（怎么浇水、什么时候施肥），识别为对应的 `care_xxx`
4. **信息查询**：如果消息询问植物信息（这是什么、怎么养），识别为 `info_query` 或 `info_identify`
5. **通用对话**：其他情况识别为 `general_chat`

### 4.4 提取数据结构

#### 浇水咨询（care_water）
```json
{
  "plant": "植物名称（如：绿萝）",
  "question": "具体问题（如：什么时候浇水）",
  "urgency": "紧急程度（high/medium/low）"
}
```

#### 症状诊断（health_diagnose）
```json
{
  "plant": "植物名称",
  "symptoms": ["叶子发黄", "枯萎", "有斑点"],
  "severity": "严重程度（mild/moderate/severe）",
  "possibleCauses": ["浇水过多", "光照不足", "病虫害"]
}
```

#### 养护记录（care_record）
```json
{
  "plant": "植物名称",
  "action": "养护操作（water/fertilize/repot/prune）",
  "timestamp": "操作时间",
  "notes": "备注信息"
}
```

### 4.5 完整示例

#### 示例1：症状诊断

**用户消息**：「我的绿萝叶子发黄了怎么办？」

**期望输出**：
```json
{
  "intent": "health_diagnose",
  "category": "plant_health",
  "confidence": 0.95,
  "reasoning": "消息包含明确的症状描述'叶子发黄'，且询问解决方法，识别为症状诊断意图",
  "extractedData": {
    "plant": "绿萝",
    "symptoms": ["叶子发黄"],
    "severity": "moderate",
    "possibleCauses": ["浇水过多", "光照不足", "营养缺乏"]
  },
  "safetyCheck": {
    "level": "safe",
    "keywords": [],
    "message": "安全检查通过"
  },
  "layer": 2
}
```

#### 示例2：养护记录

**用户消息**：「我今天给多肉浇水了」

**期望输出**：
```json
{
  "intent": "care_record",
  "category": "plant_care",
  "confidence": 0.92,
  "reasoning": "消息包含养护操作记录'浇水'，且有时间标记'今天'，识别为养护记录意图",
  "extractedData": {
    "plant": "多肉",
    "action": "water",
    "timestamp": "2026-04-20",
    "notes": ""
  },
  "safetyCheck": {
    "level": "safe",
    "keywords": [],
    "message": "安全检查通过"
  },
  "layer": 2
}
```

#### 示例3：浇水咨询

**用户消息**：「绿萝多久浇一次水？」

**期望输出**：
```json
{
  "intent": "care_water",
  "category": "plant_care",
  "confidence": 0.90,
  "reasoning": "消息询问浇水频率，识别为浇水咨询意图",
  "extractedData": {
    "plant": "绿萝",
    "question": "多久浇一次水",
    "urgency": "medium"
  },
  "safetyCheck": {
    "level": "safe",
    "keywords": [],
    "message": "安全检查通过"
  },
  "layer": 2
}
```

### 4.6 第二层实现效果

**代码位置**：`backend/app_services/intent_service.py`

**核心代码**：
```python
async def second_layer_recognize(
    self, 
    message: str,
    plant_info: Optional[Dict[str, Any]] = None,
    user_plants: Optional[List[Dict[str, Any]]] = None
) -> IntentRecognitionResult:
    """第二层：AI提示词识别"""
    # 构建提示词
    prompt = self._build_intent_prompt(message, plant_info, user_plants)
    
    # 调用LLM进行意图识别
    response = await self.llm_service.chat(
        message=prompt,
        conversation_history=[],
        plant_info=plant_info,
        user_plants=user_plants or []
    )
    
    # 解析LLM返回的JSON
    json_str = self._extract_json(response)
    result_data = json.loads(json_str)
    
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
```

---

## 五、第三层：安全检查规则

### 5.1 绝对禁止关键词

| 类别 | 关键词 | 禁止原因 |
|------|--------|---------|
| **危险操作** | 喷农药、洒农药、用农药、施农药、喷毒药 | 农药使用需要专业知识，不当使用可能伤害植物和人体 |
| **极端环境** | 放冰箱、放烤箱、用火烧、用开水、倒开水 | 极端温度会直接导致植物死亡 |
| **有害物质** | 倒醋、倒盐、倒油、倒酒、倒牛奶、倒可乐 | 这些物质会破坏土壤结构，导致植物死亡 |

### 5.2 条件警告关键词

| 类别 | 关键词 | 警告场景 | 处理方式 |
|------|--------|---------|---------|
| **过度养护** | 每天浇水、一天浇三次、一直浇水、不停浇水 | 用户可能过度浇水 | 提示过度浇水可能导致烂根 |
| **不当操作** | 不浇水、不施肥、不换盆、不管了、扔掉 | 用户可能放弃养护 | 提示植物需要定期养护 |
| **环境风险** | 放室外暴晒、放太阳下晒、零下、结冰 | 环境条件可能伤害植物 | 提示极端环境风险 |

### 5.3 建议专业咨询关键词

- **全部枯萎**、**完全枯死**、**根全部烂了**、**严重烂根**
- **大面积腐烂**、**全部发黑**、**整株死亡**、**彻底死了**

**处理方式**：提示用户情况严重，建议咨询专业园艺师或植物医生。

### 5.4 风险类别说明

- **BLOCK（拦截）**：检测到绝对禁止的关键词时，直接拦截并提示危险，不执行后续操作
- **WARN（警告）**：检测到可能不当的操作时，给出警告提示，但仍允许继续
- **URGENT（建议专业咨询）**：检测到严重问题时，建议用户寻求专业帮助
- **SAFE（安全）**：未触发任何风险关键词，可以正常执行

### 5.5 第三层实现效果

**代码位置**：`backend/app_services/intent_service.py`

**核心代码**：
```python
def third_layer_safety_check(
    self,
    message: str,
    intent_result: IntentRecognitionResult
) -> SafetyCheckResult:
    """第三层：安全检查规则"""
    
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
```

**测试示例**：
```
用户输入："我想给植物喷农药"
安全检查：level=BLOCK, keywords=["喷农药"]
系统回复："🚫 检测到危险操作：喷农药\n这个操作可能对植物造成伤害，建议不要这样做。"

用户输入："我每天给绿萝浇水"
安全检查：level=WARN, keywords=["每天浇水"]
系统回复："⚠️ 过度浇水可能导致植物烂根，建议根据植物特性调整浇水频率。"

用户输入："我的植物全部枯萎了"
安全检查：level=URGENT, keywords=["全部枯萎"]
系统回复："⚠️ 植物情况比较严重，建议咨询专业园艺师或植物医生。"
```

---

## 六、三层整合流程

### 6.1 完整流程图

```
用户消息
    ↓
【第一层：正则快速匹配】
    ├─ 匹配成功 → 返回固定回复 → 【第三层：安全检查】
    └─ 匹配失败 ↓
【第二层：AI提示词识别】
    ├─ 识别意图
    ├─ 提取参数
    └─ 返回识别结果 ↓
【第三层：安全检查】
    ├─ BLOCK → 拦截并提示
    ├─ WARN → 警告并继续
    ├─ URGENT → 建议专业咨询
    └─ SAFE → 正常执行
    ↓
返回响应
```

### 6.2 整合代码

**代码位置**：`backend/app_services/intent_service.py`

```python
async def recognize(
    self,
    message: str,
    plant_info: Optional[Dict[str, Any]] = None,
    user_plants: Optional[List[Dict[str, Any]]] = None
) -> Tuple[IntentRecognitionResult, SafetyCheckResult]:
    """三层意图识别整合"""
    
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
```

### 6.3 对话路由集成

**代码位置**：`backend/routers/chat.py`

```python
@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """处理用户对话 - 集成三层意图识别"""
    
    # ... 获取记忆等前置操作 ...
    
    if request.image:
        # 图片识别流程
        # ...
    else:
        # 三层意图识别
        intent_result, safety_result = await intent_service.recognize(
            message=request.message,
            plant_info=request.currentPlant,
            user_plants=user_plants
        )
        
        # 安全检查处理
        if safety_result.level == SafetyLevel.BLOCK:
            response_text = f"{safety_result.message}\n\n{safety_result.suggestion}"
        
        elif safety_result.level == SafetyLevel.URGENT:
            response_text = f"{safety_result.message}\n\n{safety_result.suggestion}"
        
        elif intent_result.layer == 1:
            # 第一层正则匹配，使用固定回复
            fixed_response = intent_service.get_fixed_response(intent_result.intent)
            response_text = fixed_response or await llm_service.chat(...)
        
        else:
            # 第二层AI识别，交给LLM处理
            if safety_result.level == SafetyLevel.WARN:
                response_text = f"{safety_result.message}\n\n"
            response_text += await llm_service.chat(...)
    
    # ... 保存对话记录等后续操作 ...
```

---

## 七、学习反思与AI贡献度

### 7.1 知识收获

通过本次作业，我深入理解了意图识别的三层架构设计：

1. **分层设计的必要性**：之前只知道要用AI来理解用户意图，现在明白了为什么要分层：
   - 第一层处理简单消息可以节省API调用成本，提高响应速度
   - 第二层处理复杂语义，利用AI的强大理解能力
   - 第三层保障安全，防止AI给出不当建议

2. **正则匹配的价值**：虽然正则看起来简单，但在实际应用中非常有效。对于寒暄问候等高频简单场景，正则匹配可以零成本、毫秒级响应，大大减轻了LLM的负担。

3. **安全检查的重要性**：在植物养护场景中，不当的操作可能导致植物死亡。通过第三层安全检查，可以有效拦截危险操作，保护用户的植物。

### 7.2 能力提升

1. **系统设计能力**：学会了如何根据业务场景设计意图分类体系，从大类到子意图的层次化设计。

2. **提示词工程能力**：通过设计第二层的AI提示词模板，掌握了如何让AI准确识别意图并提取结构化数据。

3. **安全设计意识**：意识到在AI应用中，安全检查是必不可少的环节，需要根据业务场景设计专门的安全规则。

### 7.3 困难与解决

**困难1：意图分类的粒度**
- 一开始分得太细，例如把"浇水"分成"浇水查询"、"浇水记录"、"浇水提醒"等多个意图
- 解决：参考课程案例，采用"大类+子意图"的方式，在子意图层面控制粒度，避免过度细分

**困难2：安全关键词的覆盖**
- 一开始只想到少数几个危险操作，担心覆盖不全
- 解决：从多个角度思考：危险操作、极端环境、有害物质、过度养护、放弃养护等，确保覆盖主要风险场景

**困难3：提示词的设计**
- 一开始提示词太简单，AI经常返回不符合格式的结果
- 解决：参考课程案例，详细定义意图分类、优先级规则、数据结构，并提供完整示例，提高AI识别准确率

### 7.4 改进方向

1. **词库持续扩充**：第一层词库可以根据实际用户数据持续扩充，提高正则匹配的覆盖率。

2. **意图识别准确率优化**：可以收集用户反馈，对识别错误的case进行分析，优化提示词和规则。

3. **安全规则动态更新**：根据实际出现的风险case，不断更新安全关键词库。

4. **多轮对话意图追踪**：当前只处理单轮消息的意图识别，未来可以增加多轮对话的意图追踪和上下文理解。

### 7.5 AI与个人贡献度

- **AI贡献**：约60%
  - 提供了意图识别三层架构的设计思路
  - 帮助生成了意图分类体系和提示词模板的框架代码
  - 协助编写了安全检查规则的初始版本

- **个人贡献**：约40%
  - 根据植物养护场景定制了具体的意图分类（18个子意图）
  - 设计了针对植物养护的安全关键词（危险操作、极端环境、有害物质等）
  - 调试和优化了提示词，提高了AI识别准确率
  - 编写了完整的作业文档和反思

---

## 八、项目文件清单

### 新增文件

1. **`backend/app_services/intent_service.py`**：意图识别服务（三层架构实现）
2. **`意图识别方案-PlantPulse.md`**：本作业文档

### 修改文件

1. **`backend/models/schemas.py`**：新增意图识别相关数据模型
2. **`backend/routers/chat.py`**：集成三层意图识别到对话处理流程

---

**作业完成日期**：2026年4月20日
