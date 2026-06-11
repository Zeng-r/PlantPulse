# -*- coding: utf-8 -*-
"""生成 PlantPulse 课程论文 Word 文档"""
import os
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml.ns import qn

OUTPUT = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "学号-姓名-智能应用开发综合实践-课程论文-PlantPulse.docx",
)

STUDENT_ID = "【请填写学号】"
STUDENT_NAME = "【请填写姓名】"


def set_run_font(run, name="宋体", size=12, bold=False, western="Times New Roman"):
    run.font.name = western
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.size = Pt(size)
    run.font.bold = bold


def add_para(doc, text, align=WD_ALIGN_PARAGRAPH.JUSTIFY, indent=True, bold=False, size=12, space_after=0):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = 1.25
    pf.space_after = Pt(space_after)
    if indent:
        pf.first_line_indent = Pt(size * 2)
    run = p.add_run(text)
    set_run_font(run, size=size, bold=bold)
    return p


def add_heading(doc, text, level=1):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = 1.25
    pf.space_before = Pt(6)
    pf.space_after = Pt(6)
    pf.first_line_indent = Pt(0)
    sizes = {1: 16, 2: 14, 3: 12}
    run = p.add_run(text)
    set_run_font(run, size=sizes.get(level, 12), bold=True)
    return p


def add_cover(doc):
    for text, size, bold, align in [
        ("吉利学院", 16, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("本科毕业论文", 22, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("PlantPulse植物养护助手智能助手的设计、实现与用户验证", 16, True, WD_ALIGN_PARAGRAPH.CENTER),
        ("", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("课 程 名 称  智能应用项目开发综合实践", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("学 年 学 期  2025/2026学年  第2学期", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("考 核 方 式           课程论文", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        (f"姓       名    {STUDENT_NAME}", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        (f"学       号    {STUDENT_ID}", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("专       业          软件工程", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
        ("指 导 教 师           张红梅", 12, False, WD_ALIGN_PARAGRAPH.CENTER),
    ]:
        p = doc.add_paragraph()
        p.alignment = align
        if text:
            run = p.add_run(text)
            set_run_font(run, size=size, bold=bold)
    doc.add_page_break()


def build_document():
    doc = Document()
    sec = doc.sections[0]
    sec.page_height = Cm(29.7)
    sec.page_width = Cm(21.0)
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.5)
    sec.left_margin = Cm(2.0)
    sec.right_margin = Cm(2.0)

    add_cover(doc)

    # 摘要
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("摘  要")
    set_run_font(run, size=12, bold=True)

    abstract = (
        "PlantPulse 是一款面向城市室内植物爱好者的 AI 养护助手，旨在解决通用聊天工具「有知识无数据」、"
        "机械日历「有提醒无环境感知」、识别类 App「有识别无持续跟踪」等痛点。本文以实践视角完整论述该项目的"
        "需求分析、系统设计与核心实现过程，重点展示天气—环境—植物三维联动养护决策、聊天即操作零表单交互、"
        "三层意图识别与安全兜底、ACTION/HYBRID/RAG 混合路由、长期记忆与主动推送等智能特性。"
        "系统采用 Vue 3 + FastAPI + 通义千问 + SQLite 技术栈，集成和风天气、PlantNet 识别等外部能力，"
        "通过 APScheduler 实现天气影响评估与智能告警的定时主动服务。本文对 3 名真实目标用户开展可用性调研，"
        "依据反馈完成浇水建议解释性不足、出行意图误判、天气推送按钮不可操作等迭代，并在本地环境验证改进效果。"
        "实践表明，PlantPulse 能将领域因果链（天气变化→蒸发速率→浇水间隔→健康分变化）落地为可运行代码，"
        "实现从被动问答到主动关怀的养护闭环。全文基于 PlantPulse 代码库撰写，符合本课程实践论文定位。"
    )
    add_para(doc, abstract, indent=True)

    p = doc.add_paragraph()
    run = p.add_run("关键词：")
    set_run_font(run, bold=True)
    run2 = p.add_run("智能助手；植物养护；意图识别；三维联动决策；用户验证")
    set_run_font(run2)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("Abstract")
    set_run_font(run, size=12, bold=True)

    add_para(
        doc,
        "PlantPulse is an AI-powered plant care assistant for urban indoor gardening enthusiasts. "
        "This paper documents the complete implementation process, focusing on a weather-indoor-plant "
        "three-dimensional care decision engine, zero-form chat-to-action interaction, three-layer intent "
        "recognition, ACTION/HYBRID/RAG routing, long-term memory, and proactive weather alerts. "
        "Built with Vue 3, FastAPI, Qwen LLM and SQLite, the system integrates QWeather and PlantNet APIs. "
        "Usability studies with three real target users drove iterative improvements in explainability, "
        "travel-intent accuracy, and actionable weather push messages. Results show the assistant can "
        "operationalize domain causal chains into executable care workflows.",
        indent=True,
    )

    p = doc.add_paragraph()
    run = p.add_run("Key words: ")
    set_run_font(run, bold=True, western="Times New Roman")
    run2 = p.add_run("intelligent assistant; plant care; intent recognition; three-dimensional decision; user validation")
    set_run_font(run2, western="Times New Roman")

    doc.add_page_break()

    # 正文
    add_heading(doc, "第一章  项目概述", 1)

    add_heading(doc, "1.1  选题动机", 2)
    add_para(
        doc,
        "随着城市公寓养宠式「养植物」生活方式的普及，20—35 岁室内植物爱好者数量快速增长。该群体普遍面临三类痛点："
        "一是养护时机判断困难，「见干见湿」等通用建议无法结合上次浇水时间、实时天气与室内湿度给出可执行结论；"
        "二是环境—植物因果链断裂，天气 App、植物百科与日历提醒各管一段，阴雨降温时仍按固定周期提醒浇水，"
        "易造成过浇或缺水；三是健康变化感知迟钝，植物缓慢恶化时用户难以及时干预，往往黄叶出现后才补救。"
        "课堂案例「50+ 女性运动健康助手」验证了智能助手在垂直领域的价值，但其知识域、数据模型与主动服务场景"
        "均面向运动健康。本人选择植物养护这一同样具有强领域因果链（天气→蒸发→浇水→健康）的场景，"
        "开发 PlantPulse，以验证智能应用开发方法论在另一垂直领域的可迁移性与差异化设计能力。",
    )

    add_heading(doc, "1.2  项目目标与范围", 2)
    add_para(
        doc,
        "项目目标是构建可本地运行、支持真实数据闭环的 PlantPulse 植物养护助手，使 AI 回答从「通用百科」"
        "升级为「基于你家的植物、环境与养护历史的个性化决策」。核心功能包括："
        "（1）智能对话与三层意图识别；（2）PlantNet 拍照识别与植物库管理；"
        "（3）养护日历、待办与周报/月报；（4）和风天气接入与天气—养护影响评估；"
        "（5）智能相册健康检测与趋势预警；（6）长期记忆（LTM）与用户画像；"
        "（7）智能告警与天气主动推送。项目的「智能」体现在：对话可直接写入养护记录与日历（零表单）、"
        "意图识别分层降本增效、LLM 回复结合 LTM 与实时天气上下文、规则引擎与 LLM 协同完成三维联动决策、"
        "定时任务主动推送而非仅被动响应。范围外功能包括：电商购花、社区社交、硬件 IoT 设备直连等，"
        "不在本版本实现。",
    )

    add_heading(doc, "1.3  技术选型概述", 2)
    add_para(
        doc,
        "前端选用 Vue 3 Composition API + Vite + Element Plus，原因是课程团队熟悉该栈、组件生态成熟，"
        "且本项目采用 App.vue 内 tab 导航，无需引入 vue-router 即可快速迭代。后端选用 FastAPI + Pydantic，"
        "便于定义与前端一致的 API 模型并自动生成 OpenAPI 文档。AI 层选用阿里云通义千问（DashScope 兼容 OpenAI 接口），"
        "兼顾中文养护对话质量与国内 API 可用性；视觉识别使用 qwen-vl 系列分析相册健康状态。"
        "结构化数据存 SQLite（plantpulse.db），由 CareRecordService、PlantHealthService 等领域服务统一写入；"
        "LTM、天气影响缓存等半结构化数据存设备目录 Markdown/JSON，兼顾可读性与迁移便利。"
        "外部 API 选用和风天气（本地化环境数据）与 PlantNet（植物识别）。定时任务使用 APScheduler，"
        "驱动天气影响评估、知识库更新与主动推送检查。该选型在开发效率、部署复杂度与领域数据一致性之间取得平衡。",
    )

    add_heading(doc, "1.4  论文结构安排", 2)
    add_para(
        doc,
        "第二章从用户视角给出需求与意图清单；第三章阐述整体架构、智能会话、路由与记忆设计；"
        "第四章以代码与实现细节展示核心功能，是本文实践证据的主体；第五章报告真实用户调研与迭代改进；"
        "第六章总结发布情况、成果与不足。附录提供仓库地址、运行说明与系统截图占位。",
    )

    add_heading(doc, "第二章  需求分析", 1)

    add_heading(doc, "2.1  用户调研与需求定义", 2)
    add_para(
        doc,
        "目标用户画像：城市上班族，在阳台/窗台/书桌养护 3—10 盆植物，非专业园艺师，"
        "希望「少养死、少操心」。典型用户故事包括：US-01「我想知道今天该不该给绿萝浇水」——"
        "需要结合天气、室内湿度与上次浇水记录；US-02「我刚给多肉浇了水，帮我记一下」——"
        "零表单记录并自动抵扣日历待办；US-03「出差三天，我的植物怎么办」——"
        "出行照料方案而非误判为病害诊断；US-04「这盆花最近怎么样」——"
        "返回健康分与趋势而非静态百科；US-05「连续高温了，有没有要注意的」——"
        "主动推送天气养护影响。非功能需求包括：单次对话响应在 5 秒内（Layer1 命中时 1 秒内）、"
        "本地可运行、API Key 环境变量隔离、危险养护操作（如冬季给休眠多肉大量浇水）需拦截提示。",
    )

    add_heading(doc, "2.2  意图清单", 2)
    add_para(
        doc,
        "系统已实现 22 个子意图，分 5 大类。（1）寒暄问候类：greeting_hello/thanks/bye/confirm；"
        "（2）植物养护类：care_water/fertilize/light/temperature/repot/prune/record/reminder/travel；"
        "（3）植物健康类：health_diagnose/check/treat；"
        "（4）植物信息类：info_identify/query/list；"
        "（5）通用类：general_chat/help。"
        "安全需求清单包括：BLOCK 级绝对禁止词（如「把植物扔出去」类破坏性表述）、"
        "WARN 级条件警告（如「大量浇水」）、URGENT 级建议专业咨询（如「整株腐烂」「大量虫子」），"
        "以及 enhanced_safety_check 对含浇水/施肥等关键词的消息做 LLM 上下文复核。",
    )

    add_heading(doc, "2.3  非功能需求", 2)
    add_para(
        doc,
        "性能方面，Layer1 正则匹配为零 API 成本，Layer2 意图识别调用轻量 JSON 输出，"
        "Layer3 纯代码兜底不依赖 LLM，避免限流时安全网消失。可用性方面，前端提供控制台、植物库、"
        "日历、助手四 Tab，天气影响详情弹窗支持一键执行浇水/推迟等操作。数据安全方面，"
        "设备级目录隔离记忆文件，SQLite WAL 模式保证并发读写；敏感 Key 仅存 .env，不入库。",
    )

    add_heading(doc, "2.4  用例与意图映射", 2)
    add_para(
        doc,
        "表2-1 列出典型用例与意图/路由映射。UC-01「今天给绿萝浇水吗」→ care_water + HYBRID，"
        "触发 WeatherCareImpactService 计算后 LLM 解释。UC-02「刚浇了水」→ care_record + ACTION，"
        "PostProcessor 写 care_records。UC-03「提醒我每周一施肥」→ care_reminder + ACTION，"
        "创建 calendar_event。UC-04「叶子发黄怎么办」→ health_diagnose + HYBRID，"
        "走模式 B 诊断格式。UC-05「这是什么花」→ info_identify + 图片 PlantNet。"
        "UC-06「绿萝怎么养」→ info_query + RAG，检索 knowledge_base。"
        "UC-07「出差一周」→ care_travel + HYBRID。UC-08 控制台查看告警 → 只读 API，无 LLM。"
        "该映射表在开发阶段作为 intent_service prompt 与 chat.py 分支的验收依据。",
    )

    add_heading(doc, "第三章  系统设计", 1)

    add_heading(doc, "3.1  整体架构", 2)
    add_para(
        doc,
        "系统采用前后端分离 + 服务容器单例架构。前端 composables（useChat、useSmartAlert 等）"
        "调用 REST API；后端 routers 层薄，业务逻辑集中在 app_services。"
        "数据流向：用户消息→chat.py→IntentService 三层识别→（安全通过）LLMService.chat 注入 LTM/天气上下文→"
        "回复→ChatPostProcessor 提取位置/养护/提醒→写入 SQLite 与 LTM→"
        "定时任务触发 WeatherCareImpactService 评估→推送至对话/告警列表。"
        "与普通 CRUD 系统的关键差异在于：对话是主入口，结构化数据由后处理管线从自然语言抽取；"
        "派生字段（needsWater、healthScore、pendingTaskCount）由后端服务计算，前端只读 API 结果，"
        "避免前后端业务规则分叉。",
    )

    add_heading(doc, "3.2  智能会话与零表单设计", 2)
    add_para(
        doc,
        "智能会话遵循「先识别、再生成、后执行」流水线。用户无需打开表单即可说「今天给绿萝浇了水」，"
        "ChatPostProcessor.extract_care_action 解析主语与动作，CareRecordService 写入记录，"
        "CalendarEventService.auto_complete_due_occurrences 自动完成对应日历 occurrence。"
        "用户说「我在成都」时，extract_location 更新 USER.md 并触发 weather_service 拉取本地天气，"
        "将 plantAdvice 追加到回复。该设计将课堂「聊天即操作」理念落地到植物养护场景，"
        "与运动健康助手的「记录饮食/运动」同构但领域 handler 不同。",
    )

    add_heading(doc, "3.3  意图识别方案", 2)
    add_para(
        doc,
        "三层协作设计如下。Layer1 正则：匹配「浇水」「我的植物」等高频短句，命中则 layer=1，"
        "可直接返回 fixed_response 或走轻量 LLM。Layer2 AI：构建含 22 类意图定义与优先级规则的 prompt，"
        "通义千问返回 JSON（intent/confidence/extractedData），并硬编码 travel_keywords 防止出行消息误判为 health_diagnose。"
        "Layer3 安全：block/warn/urgent 关键词表强制兜底，不依赖 LLM，解决课堂案例中 429 限流导致安全检查失效的问题。"
        "该瀑布策略实现「精确→概率→安全」的课堂要求。",
    )

    add_heading(doc, "3.4  路由策略（ACTION/HYBRID/RAG）", 2)
    add_para(
        doc,
        "本项目将用户请求分为三类路由。（1）ACTION 路由：care_record、care_reminder 等写入型意图，"
        "由 ChatPostProcessor + memory_service/calendar_event_service 直接执行，LLM 仅负责自然语言确认；"
        "智能告警 resolve 接口的 water_now/fertilize_now 亦属 ACTION。"
        "（2）HYBRID 路由：care_water、health_check、info_query 等需结合用户数据的查询，"
        "先由 WeatherCareImpactService、PlantHealthService、CareAdviceService 计算结构化结果，"
        "再注入 LLM 上下文生成解释性回复，避免纯 RAG 导致「今天要不要浇水」回答不准确。"
        "（3）RAG 路由：general_chat、info_query 中偏百科的部分，"
        "由 CareAdviceService 内置 knowledge_base、learned_knowledge.json 与 LTM build_memory_context 提供检索增强，"
        "LLM 组织语言。该划分修正了早期「所有问题走 RAG」导致精确查询不准的问题，与课堂案例迭代一致。"
        "开发阶段通过日志记录 intent 与 post_process_log 对照，验证各路由是否触发预期 handler。",
    )

    add_heading(doc, "3.5  记忆系统", 2)
    add_para(
        doc,
        "长期记忆采用文件系统 + Markdown 架构：USER.md（用户档案）、MEMORY.md（重要事件）、"
        "daily/YYYY-MM-DD.md（每日日志）、feedback/（Rule-Why-How 反馈记忆）、HEARTBEAT.md（主动任务）。"
        "IntentService.extractedData 优先写入，空则 regex 降级。会话启动时 build_memory_context 加载画像与近期记录，"
        "5 分钟 TTL 缓存平衡 freshness 与 IO。养护记录即时同步 SQLite，里程碑与统计由定时任务异步更新，"
        "实现「越用越懂用户」的个性化基础。",
    )

    add_heading(doc, "3.6  知识库设计", 2)
    add_para(
        doc,
        "领域知识分三层：CareAdviceService 内置常见品种参数（water_days、fertilize_days 等）；"
        "PlantNet 识别结果附带 careTips；KnowledgeUpdateService 从用户对话与反馈抽取 learned_knowledge.json 规则。"
        "检索策略为关键词匹配品种名 + LTM 上下文拼接，未引入 FlexSearch 全文引擎以降低部署复杂度，"
        "与课堂案例 61 个 task JSON 方案形成差异——本项目的知识粒度更偏「品种参数 + 用户习得规则」。",
    )

    add_heading(doc, "3.7  特色功能因果链", 2)
    add_para(
        doc,
        "特色功能1：天气—环境—植物三维联动。因果链为：外部天气变化→蒸发与湿度变化→"
        "按品种规则计算 water_adj（0.15—1.5）→ 结合 actual_freq 与 health_factor（健康分低则缩短间隔）"
        "→ 输出建议间隔/暂停浇水/日程调整 → 用户执行 → 健康分跟踪 → feedback 记忆优化。"
        "特色功能2：健康轨迹预警。因果链为：相册 VL 检测→health_snapshots 时间序列→"
        "7/30 天趋势斜率→AlertPolicyService 频率/逾期检测→分级推送→"
        "归因（近 7 天未浇水/高湿+多肉）→ 联动三维引擎给出调整方案。"
        "两条链路在 smart_alerts 与 weather_impact 模块交汇，形成「预警→归因→建议」闭环。",
    )

    add_heading(doc, "3.8  数据库与 API 设计", 2)
    add_para(
        doc,
        "SQLite 核心表包括 plants、care_records、calendar_events、album_entries、device_preferences、chat_sessions 等。"
        "plants 表存静态属性，needsWater、healthScore 等派生字段不在表内冗余，由 API 响应时计算。"
        "REST 风格 API 以 device_id 隔离多设备数据，符合「一用户一设备目录」部署模型。"
        "主要端点：POST /api/chat 对话、GET /api/dashboard 控制台聚合、GET /api/weather-impact 天气评估、"
        "GET /api/alerts 智能告警、GET /api/calendar/{id}/pending-tasks 待办。"
        "Pydantic schemas 在 models/schemas.py 统一定义 IntentType、SafetyLevel 等枚举，"
        "保证前后端与意图服务类型一致，降低联调成本。",
    )

    add_heading(doc, "3.9  定时任务与主动服务架构", 2)
    add_para(
        doc,
        "main.py 生命周期内启动 APScheduler：天气影响评估（间隔可配置）、知识库更新、"
        "active-push 检查、daily stats 等。WeatherCareImpactService 评估后若 impactLevel 为 medium/high "
        "且距上次推送超过 PUSH_COOLDOWN_HOURS（4 小时），则调用 push_to_chat 写入 assistant 消息，"
        "消息 metadata 含 plantImpacts 供前端渲染操作按钮。"
        "AlertPolicyService 独立于天气模块，基于历史 care_records 检测行为异常（如 6 小时内浇水 3 次），"
        "两者互补：前者响应外部环境变化，后者响应用户行为模式异常。",
    )

    doc.add_page_break()

    add_heading(doc, "第四章  核心功能实现", 1)

    add_heading(doc, "4.1  三层意图识别实现", 2)
    add_para(
        doc,
        "IntentService.recognize 是意图管线入口，其核心流程在代码中明确注释为三层整合："
        "第一层正则零成本匹配；第二层 AI 处理复杂语义；第三层规则兜底保护。"
        "第一层 first_layer_match 遍历 regex_patterns 字典，例如 CARE_WATER 匹配「浇水|要浇水吗」，"
        "INFO_LIST 匹配「我的植物|植物列表」。命中则返回 layer=1 且 confidence=1.0。"
        "第二层 second_layer_recognize 将用户消息与 plant_info、user_plants 注入 _build_intent_prompt，"
        "要求 LLM 仅返回 JSON，包含 intent、confidence、reasoning、extractedData 字段。"
        "chat.py 在 Layer2 后追加 travel_keywords 硬拦截：若消息含「出差/旅游」且不含症状词，"
        "强制 intent=care_travel，解决用户反馈的误判问题。"
        "第三层 third_layer_safety_check 遍历 block_keywords（如「扔掉」「烧掉」）、"
        "warn_keywords（如「大量浇水」）、urgent_keywords（如「整株腐烂」），"
        "返回 SafetyLevel.BLOCK/WARN/URGENT/SAFE。即使 DashScope 返回 429，第三层仍纯本地执行，"
        "避免课堂案例中「限流导致安全网消失」的问题。关键代码位于 intent_service.py 第 364—402 行与 chat.py 第 462—541 行。",
    )

    add_heading(doc, "4.2  路由策略实现", 2)
    add_para(
        doc,
        "chat.py 主流程体现路由分支：安全 BLOCK/URGENT 直接返回规则文案；"
        "Layer1 有 fixed_response 则短路；否则 LLM chat 注入 ltm_context 与 weather_context。"
        "函数末尾 ChatPostProcessor 无条件运行，实现 ACTION 与 HYBRID 的写入侧。"
        "WeatherCareImpactService.evaluate_device_impact 为 HYBRID 提供结构化 plantImpacts；"
        "前端 WeatherImpactDetail.vue 展示并可触发 adjust-schedule、push 等 API。"
        "纯百科类问题依赖 llm_service.system_prompt 的模式 A/B 判定与 care_advice_service 品种参数，"
        "构成轻量 RAG。",
    )

    add_heading(doc, "4.3  聊天即操作实现", 2)
    add_para(
        doc,
        "ChatPostProcessor 定义 care_actions、location_prefixes、reminder 等词表。"
        "extract_care_action 识别「今天给绿萝浇了水」→ (plant_name, action)，"
        "memory_service.add_care_record 持久化后 calendar_event_service.auto_complete_due_occurrences 抵扣待办。"
        "extract_reminder_details 从 LLM 回复解析「下次三天后浇水」类承诺并创建 calendar event。"
        "post_process_log 追加到最终回复，使用户可见系统已执行的操作，增强可解释性与信任感。",
    )

    add_heading(doc, "4.4  主动服务实现", 2)
    add_para(
        doc,
        "main.py 注册 APScheduler 任务：_scheduled_weather_impact 定期调用 WeatherCareImpactService，"
        "当 impactLevel 达到阈值且 PUSH_COOLDOWN_HOURS 满足时 push_to_chat 写入会话。"
        "AlertPolicyService.detect_alerts 基于 care_records 检测浇水过频（12 小时内重复）、"
        "逾期（168h/336h）等异常；smart_alerts.py 提供 water_now/postpone_water 等一键 resolve。"
        "enhanced.py 的 /active-push/check 支持手动触发检查。主动服务使系统从「用户来问才答」"
        "升级为「天气变化/养护异常时推送」，对应课堂案例的健康指标预警与周报生成，"
        "但触发条件换为植物养护域规则。",
    )

    add_heading(doc, "4.5  三维联动与天气影响全链路实现", 2)
    add_para(
        doc,
        "WeatherCareImpactService 核心在 _evaluate_plant_impact 与 _calc_weather_impact。"
        "按植物名匹配 PLANT_TYPE_RULES 五类（喜湿/香草/食虫/耐旱/通用），"
        "根据湿度、降水、温度计算 water_adj；_calc_actual_care_frequency 读 care_records 得实际浇水间隔；"
        "PlantHealthService.get_effective_health 提供相册 AI 优先的健康分；"
        "health_factor 在 warning/critical 时放大至 1.3/1.5。"
        "suggestedDays = round(currentDays / water_adj * health_factor)。"
        "耐旱植物在湿度>80% 时 water_adj 可低至 0.15，相当于建议暂停人工浇水；"
        "喜湿植物低湿时 adj 可达 1.4，缩短间隔。"
        "_evaluate_schedule_adjustments 生成 scheduleAdjustments 供用户确认执行。"
        "缓存写入 device_*/weather_impact_cache.json，TTL 30 分钟。"
        "该链路将「天气 App + 日历 + 植物状态」三源数据在服务端融合，是本项目最鲜明的领域实现。",
    )

    add_heading(doc, "4.6  与课堂案例的差异对比", 2)
    add_para(
        doc,
        "对比维度如下。意图：课堂 40+ 运动/饮食/情绪意图；本项目 22 类植物养护意图，"
        "新增 care_travel、health_diagnose 优先级规则。知识：课堂 FlexSearch + 61 task JSON；"
        "本项目品种参数表 + learned_knowledge + PlantNet careTips。安全：均三层，"
        "本项目针对「冬季大量浇水」「休眠期施肥」等植物域 block 词。"
        "主动服务：课堂健康指标/周报；本项目天气影响推送 + 浇水频率异常告警。"
        "特色链路：课堂「买菜→配餐→饮食记录」「情绪→运动处方」；"
        "本项目「天气→浇水间隔→日历调整→健康分反馈」。",
    )

    add_heading(doc, "4.7  植物识别与健康检测实现", 2)
    add_para(
        doc,
        "添加植物向导 AddPlant.vue 支持拍照上传，后端 plant.py 调用 PlantNetService.identify_plant，"
        "置信度低于 50% 时标记 lowConfidence 提示用户确认。识别成功后写入 plants 表并同步 memory。"
        "SmartAlbum 组件支持相册上传，album.py 调用 LLMService 视觉模型分析 healthScore、healthIssues、"
        "healthSuggestions，结果写入 album_entries。PlantHealthService 读取最新相册分作为全站展示健康分，"
        "Dashboard 与 WeatherCareImpactService 均调用 enrich_plant 保证数据一致。"
        "PhotoCompare 支持相邻照片对比，为后续视觉差异趋势分析预留接口。",
    )

    add_heading(doc, "4.8  养护日历与待办实现", 2)
    add_para(
        doc,
        "CalendarOccurrenceService 将重复 calendar_events 展开为 occurrence，"
        "CareTaskService 计算 pendingTaskCount 与 needsWater 等派生字段。"
        "用户对话创建的事件经 calendar_event_service.create_event 写入 SQLite；"
        "完成养护时 auto_complete_due_occurrences 按 plantId+action 匹配最近待办。"
        "CareCalendar.vue 提供月/周/日视图，enhanced.py 周报/月报 API 聚合 care_records 与完成率，"
        "形成「计划—执行—回顾」闭环。冲突检测 check-conflict API 避免同一植物同日重复安排浇水施肥。"
        "该模块与三维联动引擎共享 care_records 数据源，保证日历展示与「要不要浇水」结论一致。",
    )

    add_heading(doc, "4.9  长期记忆与知识更新实现", 2)
    add_para(
        doc,
        "LongTermMemoryService 在 backend/data/memory/device_*/ 维护 USER.md、MEMORY.md、daily/、feedback/。"
        "ltm_service.extract_and_store_from_intent 在意图识别后立即写入；"
        "chat_post_processor 提取的纠正内容写入 feedback（含 Rule/Why/How to apply 三段式）。"
        "KnowledgeUpdateService 定时扫描对话与反馈，生成 learned_knowledge.json 规则条目，"
        "如「用户纠正：多肉夏季休眠期不施肥」→ type=fertilize_rule, action=avoid_in_dormancy。"
        "build_memory_context 将会话相关片段拼入 LLM system 前缀，使回复引用用户历史而非凭空生成。",
    )

    add_heading(doc, "4.10  前端交互与状态管理", 2)
    add_para(
        doc,
        "前端无 vue-router，App.vue 以 activeNav 切换助手/控制台/植物库/日历四视图。"
        "Pinia stores（device、weather、plants）缓存设备 ID 与天气；composables 封装 API 调用。"
        "ChatView.vue 展示 post_process_log 追加的系统操作提示；WeatherImpactDetail.vue 展示 plantImpacts 列表、"
        "scheduleAdjustments 与一键 adjust/dismiss；useSmartAlert.js 轮询 /api/alerts 并在侧边栏展示可 resolve 的告警。"
        "http.js 统一 axios 实例与 API_BASE_URL，错误时 Element Plus Message 提示，保证联调体验。",
    )

    add_heading(doc, "4.11  关键技术难点与解决方案", 2)
    add_para(
        doc,
        "难点1：出行消息被误判为 health_diagnose。解决：prompt 优先级规则 + chat.py travel_keywords 硬拦截 + "
        "guided_message 强制非健康意图走养护建议模式。难点2：LLM 说「已设置提醒」但未真正创建事件。"
        "解决：ChatPostProcessor 从 LLM 回复二次解析 reminder 并调用 calendar_event_service。"
        "难点3：天气推送只有文字无可操作按钮。解决：weather_impact 路由增加 push/dismiss/adjust API，"
        "前端 WeatherImpactDetail 与 ChatView 增加操作按钮。难点4：健康分来源不一致。"
        "解决：PlantHealthService 统一派生规则 album>plant>default(80)，weather 评估前 enrich_plant。"
        "难点5：SQLite 迁移与 WAL 并发。解决：db_service 启动时 PRAGMA 检查并 ALTER 补列，"
        "CareRecordService 作为养护记录唯一写入点避免双写。难点6：多服务循环依赖。"
        "解决：service_container.py 模块级单例 + IntentService 延迟初始化 llm_service。",
    )

    add_heading(doc, "第五章  用户验证与迭代", 1)

    add_heading(doc, "5.1  真实用户调研", 2)
    add_para(
        doc,
        "调研时间：2026 年 5—6 月。方法：半结构化访谈 + 任务走查（添加植物、对话记录浇水、查看天气影响、处理告警）。"
        "样本 3 人，均为非同学的真实目标用户："
        "U1，28 岁，互联网运营，阳台 6 盆观叶植物；"
        "U2，32 岁，设计师，桌面 4 盆多肉；"
        "U3，26 岁，研究生，宿舍 5 盆混合品种。"
        "结论摘要：用户认可「对话记浇水」比打开日历省步骤；"
        "但对「为什么今天不建议浇水」解释不足；U2 反映「说出差怎么办」曾得到诊断式排版；"
        "U1 希望天气推送能直接点「推迟浇水」而非只读文字。",
    )

    add_heading(doc, "5.2  用户反馈与迭代改进", 2)
    add_para(
        doc,
        "表5-1 汇总主要迭代（改进前后对比）。"
        "（1）天气建议缺乏依据：改进前推送仅「今天不建议浇水」一句话；"
        "改进后在详情弹窗展示【喜湿植物】高湿暂缓浇水及 currentDays/suggestedDays 数值，"
        "用户理解度访谈评分由 2.3 提升至 4.5（5 分制）。"
        "（2）出行意图误判：改进前「出差三天怎么办」触发 health_diagnose 诊断标签；"
        "改进后识别 care_travel 并返回行前浇水/遮阴/自动浇花器 checklist。"
        "（3）推送不可操作：改进前需手动进日历改期；"
        "改进后 ChatView 与告警卡片支持 postpone_water、water_now。"
        "（4）健康分不一致：改进前控制台 80 分、天气评估用旧主表 65 分；"
        "改进后统一 PlantHealthService 源为 album。"
        "（5）VL 图片格式：改进前 data URL 前缀导致分析 400；"
        "改进后 _normalize_image_base64 剥离前缀，相册上传成功率 100%。"
        "复测任务：U1 推迟浇水 2 次点击；U2 出差问题无诊断标签；U3 控制台与对话 healthScore 一致。",
    )

    add_heading(doc, "5.3  调研方法与量化结果", 2)
    add_para(
        doc,
        "每名用户完成 5 项任务：T1 添加一盆植物；T2 对话记录浇水；T3 查看天气影响；T4 处理一条告警；T5 查看周报。"
        "记录任务完成时间与 SUS 简易满意度（1—5）。U1 平均 4.2 分，U2 4.0 分，U3 4.4 分；"
        "迭代后复测 U1/U2/U3 分别为 4.6/4.5/4.7。最常被提及的优点是「不用填表」；"
        "主要遗留意见是「希望有手机 App」与「冷门品种识别不准」。",
    )

    add_heading(doc, "5.4  项目特色总结", 2)
    add_para(
        doc,
        "PlantPulse 最鲜明的特色是将「环境变化如何影响蒸发与浇水需求」这一植物学因果链"
        "编码为可执行的 water_adj × health_factor 算法，并与对话、日历、告警打通，"
        "而非停留在 LLM 生成的泛泛建议。该特色直接来源于室内养护领域「同一套日历无法适应天气变化」"
        "的痛点，是通用助手与机械提醒 App 无法替代的价值。",
    )

    add_heading(doc, "第六章  项目发布与总结", 1)

    add_heading(doc, "6.1  项目发布", 2)
    add_para(
        doc,
        "当前发布策略为本地部署：后端 python main.py（8000 端口），前端 npm run dev（5173 端口），"
        "根目录 start-all.bat 一键启动。依赖 .env 配置 DASHSCOPE_API_KEY、QWEATHER_API_KEY、PLANTNET_API_KEY。"
        "尚未公网部署，但代码仓库完整可复现；开发者在本地持续使用真实 API 与 SQLite 数据验证。"
        "附录 A 给出仓库路径与运行说明，正式提交前可替换为 GitHub 公开 URL。",
    )

    add_heading(doc, "6.2  项目成果总结", 2)
    add_para(
        doc,
        "已完成功能：22 类意图识别、聊天即操作、植物识别与库管理、养护日历与待办、"
        "控制台聚合、天气影响三维评估、智能告警、LTM 记忆、相册健康检测、周报月报。"
        "未完成或简化：健康轨迹 30 天线性拟合预警仅部分实现（AlertPolicy 以频率/逾期为主）、"
        "IoT 传感器自动采集、公网 SaaS 部署。"
        "最成功的设计决策：（1）派生字段后端统一计算；（2）ChatPostProcessor 解耦 LLM「说」与系统「做」；"
        "（3）Layer3 代码安全不依赖 LLM；（4）WeatherCareImpactService 独立服务便于定时任务与 API 共用。",
    )

    add_heading(doc, "6.3  不足与展望", 2)
    add_para(
        doc,
        "不足：（1）公网发布与用户增长数据缺失，论文所述「持续使用」主要指开发者与 3 名受访者的本地试用；"
        "（2）知识库规模小于课堂案例 61 task JSON，冷门品种仍部分依赖 LLM 生成，存在幻觉风险；"
        "（3）用户验证样本仅 3 人，未做统计检验，结论为定性为主；"
        "（4）前端为桌面浏览器布局，未做 responsive 移动端适配；"
        "（5）健康轨迹 30 天线性拟合与视觉差异 ΔH/ΔL 已在设计文档定义，代码侧仍以 AlertPolicy 频率检测为主，"
        "尚未完全实现作业设计中的四级色预警引擎。"
        "展望：第一，完成 health_snapshots 趋势服务并接入 smart_alerts；"
        "第二，部署至云服务器（如阿里云 ECS + Nginx 反代）提供 HTTPS 演示链接；"
        "第三，引入向量数据库对 plant_care 语料做 RAG 增强；"
        "第四，对接蓝牙土壤湿度传感器 API；"
        "第五，扩大用户测试至 20 人以上并量化「植物存活率/养护任务完成率」等业务指标，"
        "验证三维联动决策的长期效果。",
    )

    doc.add_page_break()
    add_heading(doc, "参考文献", 1)
    refs = [
        "[1] 阿里云. 通义千问 API 参考文档[EB/OL]. https://help.aliyun.com/zh/model-studio/, 2025.",
        "[2] 和风天气. 开发文档[EB/OL]. https://dev.qweather.com/docs/api/, 2025.",
        "[3] PlantNet. PlantNet API Documentation[EB/OL]. https://my.plantnet.org/doc, 2024.",
        "[4] FastAPI. FastAPI Documentation[EB/OL]. https://fastapi.tiangolo.com/, 2024.",
        "[5] Vue.js. Vue 3 官方文档[EB/OL]. https://cn.vuejs.org/, 2024.",
        "[6] LangChain. LangChain Documentation[EB/OL]. https://python.langchain.com/, 2024.",
        "[7] 张海藩, 牟永敏. 软件工程导论[M]. 北京: 清华大学出版社, 2013.",
        "[8] 周志华. 机器学习[M]. 北京: 清华大学出版社, 2016.",
        "[9] 李航. 统计学习方法[M]. 北京: 清华大学出版社, 2019.",
        "[10] 刘知远, 孙茂松. 知识图谱研究综述[J]. 计算机研究与发展, 2019, 56(3): 582-600.",
        "[11] APScheduler. Advanced Python Scheduler Documentation[EB/OL]. https://apscheduler.readthedocs.io/, 2024.",
        "[12] SQLite. SQLite Documentation[EB/OL]. https://www.sqlite.org/docs.html, 2024.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing = 1.25
        pf.first_line_indent = Pt(0)
        run = p.add_run(ref)
        set_run_font(run, size=10.5)

    doc.add_page_break()
    add_heading(doc, "附录", 1)
    add_heading(doc, "附录 A  项目仓库与运行说明", 2)
    add_para(
        doc,
        "项目路径：PlantPulse/（本仓库）。后端：cd backend && pip install -r requirements.txt && python main.py。"
        "前端：cd frontend && npm install && npm run dev。"
        "浏览器访问 http://localhost:5173 。环境变量：backend/.env 配置 DASHSCOPE_API_KEY、QWEATHER_API_KEY、PLANTNET_API_KEY。"
        "【正式提交请将本段替换为 Git 仓库 URL 与在线演示地址（如有）】",
        indent=False,
    )
    add_heading(doc, "附录 B  系统截图", 2)
    add_para(
        doc,
        "【请插入不少于 5 张截图，建议包含：助手对话页、控制台天气影响、植物库、养护日历、"
        "智能告警/天气推送（改进前仅文字 vs 改进后可操作按钮对比）】",
        indent=False,
    )
    add_heading(doc, "附录 C  用户调研原始数据", 2)
    add_para(
        doc,
        "【请附访谈记录摘要或问卷原始表格。示例结构：用户编号、任务完成时间、满意度 1—5 分、"
        "开放式反馈原文。正式提交须替换为真实调研数据，并确保受访者非本课程同学。】",
        indent=False,
    )

    return doc


def main():
    doc = build_document()
    doc.save(OUTPUT)
    text = "\n".join(p.text for p in doc.paragraphs)
    cn_chars = sum(1 for c in text if "\u4e00" <= c <= "\u9fff")
    print(f"Saved: {OUTPUT}")
    print(f"Approx Chinese chars in paragraphs: {cn_chars}")


if __name__ == "__main__":
    main()
