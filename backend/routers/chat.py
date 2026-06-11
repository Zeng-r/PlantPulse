from fastapi import APIRouter, HTTPException
from models.schemas import ChatRequest, ChatResponse, SafetyLevel, IntentType
from app_services.service_container import (
    memory_service, llm_service, plantnet_service,
    care_advice_service, intent_service,
    safety_llm_service, ltm_service, weather_service, calendar_event_service,
    weather_care_impact_service, care_task_service,
)
from app_services.reminder_schedule_parser import ReminderScheduleParser
from app_services.chat_post_processor import ChatPostProcessor
from app_services.llm_service import LLMServiceError
from typing import Dict, Any
from datetime import datetime, timedelta
from uuid import uuid4

router = APIRouter()
post_processor = ChatPostProcessor()


@router.get("/welcome/{device_id}")
async def get_welcome_message(device_id: str):
    """上线欢迎消息：天气 + 养护建议"""
    try:
        memory = await memory_service.get_memory(device_id)
        user_plants = memory.get("plants", [])
        care_records = memory.get("careRecords", [])

        user_profile = await ltm_service.get_user_profile(device_id)
        user_location = None
        for line in user_profile.split("\n"):
            if "位置:" in line or "位置：" in line:
                raw = line.split(":", 1)[-1].split("：", 1)[-1].strip().lstrip("- ")
                if raw and raw != "(待了解)":
                    user_location = raw
                break

        weather_context = ""
        weather_info = None
        if user_location and weather_service.is_configured:
            weather_data = await weather_service.get_weather_for_plant(user_location)
            if weather_data and weather_data.get("weather"):
                weather_info = {k: v for k, v in weather_data.items() if k != "_time"}
                w = weather_data["weather"]
                a = weather_data.get("airQuality") or {}
                weather_context = f"\n\n## 今日天气（{user_location}）\n"
                weather_context += f"- 天气: {w.get('text', '')}，温度 {w.get('temp', '')}°C，体感 {w.get('feelsLike', '')}°C\n"
                weather_context += f"- 湿度: {w.get('humidity', '')}%，{w.get('windDir', '')} {w.get('windScale', '')}级\n"
                if a:
                    weather_context += f"- 空气质量: AQI={a.get('aqi', '?')}({a.get('category', '')})\n"
                plant_advice = weather_data.get("plantAdvice", [])
                if plant_advice:
                    weather_context += "- 养护提醒: " + "；".join(plant_advice) + "\n"

        plant_summary = ""
        if user_plants:
            plant_summary = "\n## 你的植物\n"
            for p in user_plants[:5]:
                name = p.get("name", "未知")
                species = p.get("species", "")
                location = p.get("location", "")
                plant_summary += f"- {name}"
                if species:
                    plant_summary += f"（{species}）"
                if location:
                    plant_summary += f" [位置: {location}]"
                plant_summary += "\n"

        now = datetime.now()
        today_str = now.strftime("%Y年%m月%d日")
        weekday_str = ["一", "二", "三", "四", "五", "六", "日"][now.weekday()]
        season = "春" if 3 <= now.month <= 5 else "夏" if 6 <= now.month <= 8 else "秋" if 9 <= now.month <= 11 else "冬"

        welcome_prompt = f"""今天是{today_str}，星期{weekday_str}，{season}季。

请作为植物养护助手"小植"，向刚上线的用户发送一条热情的欢迎消息（80-150字）。

格式要求：
1. 第一行：问候语（根据时段：早上好/中午好/下午好/晚上好）
2. 第二行：简要总结今日天气对植物的影响要点
3. 第三行：给出1-2条今日养护建议（结合具体植物和天气）
4. 最后一行：询问今天的养护需求

{weather_context}
{plant_summary}
请根据以上信息生成欢迎消息。如果天气信息缺失，则略过天气部分；如果植物列表为空，则使用通用的养护建议。"""

        ltm_context = await ltm_service.build_memory_context(device_id)
        welcome_text = await llm_service.chat(
            message=welcome_prompt,
            conversation_history=[],
            plant_info=None,
            user_plants=user_plants,
            long_term_memory_context=ltm_context,
            care_records=care_records,
        )

        return {
            "success": True,
            "data": {
                "message": welcome_text,
                "weather": weather_info,
                "city": user_location,
            }
        }
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """处理用户对话 - 集成三层意图识别 + 长期记忆"""
    try:
        # 获取用户记忆
        memory = await memory_service.get_memory(request.deviceId)
        conversation_history = await memory_service.get_session_conversation_history(
            request.deviceId, request.sessionId, limit=20
        )
        user_plants = memory.get("plants", [])
        care_records = memory.get("careRecords", [])
        
        plant_info = None
        response_text = ""
        care_plan = None
        weather_info = None
        
        # 如果有图片,进行植物识别
        if request.image:
            plant_result = await plantnet_service.identify_plant(request.image)
            care_info = plantnet_service.get_care_info(plant_result["name"])
            if care_info:
                plant_result["careTips"] = care_info["careTips"]
            
            MIN_CONFIDENCE = 50.0
            is_low_confidence = plant_result["confidence"] < MIN_CONFIDENCE
            
            chinese_name = plant_result.get("chineseName")
            display_name = chinese_name or plant_result["name"]
            
            # 添加植物到记忆
            plant_data = {
                "name": display_name,
                "species": plant_result.get("scientificName", ""),
                "confidence": plant_result["confidence"],
                "careTips": plant_result.get("careTips", ""),
                "image": request.image,
                "lowConfidence": is_low_confidence
            }
            db_family = plant_result.get("familyFromDB") or plant_result.get("family")
            if db_family:
                plant_data["family"] = db_family
            if plant_result.get("genusC"):
                plant_data["genusC"] = plant_result["genusC"]
            if plant_result.get("distribution"):
                plant_data["distribution"] = plant_result["distribution"]
            
            saved_plant = await memory_service.find_or_add_plant(request.deviceId, plant_data)
            user_plants = await memory_service.get_plants(request.deviceId)
            
            # 第一步：只输出基础信息+引导语，不生成care_plan
            response_text = care_advice_service.build_identify_response(plant_result)
            if is_low_confidence:
                response_text = f"⚠️ 识别置信度较低({plant_result['confidence']:.0f}%)，结果可能不准确。\n\n{response_text}"
            care_plan = None
            
            # 构建plant_info供前端使用
            plant_info = {
                "id": saved_plant.get("id", ""),
                "name": display_name,
                "confidence": plant_result["confidence"],
                "careTips": plant_result.get("careTips", ""),
                "lowConfidence": is_low_confidence,
            }
            if db_family:
                plant_info["family"] = db_family
            if plant_result.get("genusC"):
                plant_info["genusC"] = plant_result["genusC"]
            if plant_result.get("genusFromDB"):
                plant_info["genus"] = plant_result["genusFromDB"]
            if plant_result.get("distribution"):
                plant_info["distribution"] = plant_result["distribution"]
            if plant_result.get("commonNames"):
                plant_info["commonNames"] = plant_result["commonNames"]
            plant_info["nameSource"] = plant_result.get("nameSource", "unknown")
            plant_info["awaitingPlanConfirmation"] = True

            identify_defaults = {"请识别这株植物", "识别植物", "识别这株植物"}
            follow_up = (request.message or "").strip()
            if follow_up and follow_up not in identify_defaults:
                ltm_context = await ltm_service.build_memory_context(request.deviceId)
                follow_up_reply = await llm_service.chat(
                    message=follow_up,
                    conversation_history=conversation_history,
                    plant_info=plant_info,
                    user_plants=user_plants,
                    long_term_memory_context=ltm_context,
                    care_records=care_records,
                )
                response_text += f"\n\n{follow_up_reply}"

            memory = await memory_service.get_memory(request.deviceId)
            await memory_service.update_memory(request.deviceId, {
                **memory,
                "_awaitingPlanConfirmation": True,
                "_pendingPlanPlantId": saved_plant.get("id", ""),
                "_awaitingCalendarConfirm": False,
                "_pendingCarePlan": None,
            })
        else:
            plan_explicit_keywords = [
                "生成计划", "养护计划", "个性化", "定制", "帮我制定",
                "给我计划", "具体方案", "制定计划", "生成养护", "生成吧", "来吧",
            ]
            plan_short_positive = ["好的", "可以", "需要", "要", "是的", "嗯", "行"]
            plan_negative_keywords = ["不要", "不用", "不需要", "不需要了", "算了", "不了"]
            calendar_confirm_keywords = ["是", "需要", "要", "好的", "可以", "行", "ok", "OK", "嗯", "添加", "加到日历"]

            msg_lower = request.message.strip().lower()
            msg_clean = request.message.strip().lower()
            msg_len = len(request.message.strip())
            has_negative = any(kw in msg_lower for kw in plan_negative_keywords)
            pending_plan_from_memory = memory.get("_pendingCarePlan")

            is_calendar_confirm = (
                not has_negative
                and len(msg_clean) <= 8
                and any(kw in msg_clean for kw in calendar_confirm_keywords)
                and (
                    (memory.get("_awaitingCalendarConfirm") and pending_plan_from_memory is not None)
                    or (
                        request.currentPlant is not None
                        and request.currentPlant.get("awaitingCalendarConfirm")
                    )
                )
            )

            is_plan_request = False
            plan_target_plant = None

            if is_calendar_confirm:
                care_plan = (request.currentPlant or {}).get("currentCarePlan") or pending_plan_from_memory
                if care_plan:
                    if not care_plan.get("plantId") and request.currentPlant and request.currentPlant.get("id"):
                        care_plan = {**care_plan, "plantId": request.currentPlant["id"]}
                    elif not care_plan.get("plantId"):
                        pid = memory.get("_pendingPlanPlantId")
                        if pid:
                            care_plan = {**care_plan, "plantId": pid}
                    try:
                        synced = await calendar_event_service.create_events_from_care_plan(
                            request.deviceId, care_plan
                        )
                        response_text = f"✅ 已为 {care_plan.get('plantName', '该植物')} 创建 {len(synced)} 个日历日程！\n\n- 浇水日程：每 {care_plan.get('waterEveryDays', '?')} 天\n- 施肥日程：每 {care_plan.get('fertilizeEveryDays', '?')} 天\n\n可在养护日历面板中查看和管理。"
                        plant_info = {"name": care_plan.get("plantName", ""), "id": care_plan.get("plantId", ""), "awaitingPlanConfirmation": False, "awaitingCalendarConfirm": False}
                    except Exception as e:
                        response_text = f"抱歉，创建日历日程失败：{str(e)}"
                        plant_info = {"name": care_plan.get("plantName", ""), "awaitingPlanConfirmation": False, "awaitingCalendarConfirm": False}
                else:
                    response_text = "抱歉，未找到待添加的养护计划。"
                    plant_info = None
                await memory_service.update_memory(request.deviceId, {
                    **memory, "_pendingCarePlan": None,
                    "_awaitingCalendarConfirm": False,
                    "_awaitingPlanConfirmation": False,
                })
                weather_info = None
                care_plan = None
            else:
                is_plan_request = False
                plan_target_plant = None
                awaiting_plan = bool(
                    memory.get("_awaitingPlanConfirmation")
                    or (request.currentPlant and request.currentPlant.get("awaitingPlanConfirmation"))
                )

                if not has_negative:
                    has_explicit = any(kw in msg_lower for kw in plan_explicit_keywords)
                    has_short_positive = (
                        msg_len <= 6
                        and any(kw in msg_lower for kw in plan_short_positive)
                        and awaiting_plan
                    )
                    is_plan_request = has_explicit or has_short_positive

                if is_plan_request:
                    msg_for_match = request.message.strip()
                    plant_from_msg = None
                    for p in (user_plants or []):
                        pname = p.get("name", "")
                        if pname and pname in msg_for_match:
                            plant_from_msg = p
                            break
                    current_plant_data = request.currentPlant if request.currentPlant else None
                    pending_pid = memory.get("_pendingPlanPlantId")
                    if plant_from_msg:
                        plan_target_plant = plant_from_msg
                    elif current_plant_data and current_plant_data.get("id"):
                        for p in user_plants:
                            if p.get("id") == current_plant_data["id"]:
                                plan_target_plant = p
                                break
                        if not plan_target_plant:
                            plan_target_plant = {**current_plant_data}
                    elif pending_pid:
                        for p in user_plants:
                            if p.get("id") == pending_pid:
                                plan_target_plant = p
                                break
                    elif current_plant_data and current_plant_data.get("name"):
                        plan_target_plant = current_plant_data
                    elif user_plants:
                        plan_target_plant = user_plants[-1]

            if not is_calendar_confirm and is_plan_request and plan_target_plant:
                # 第二步：调用LLM生成个性化养护计划
                user_profile_text = await ltm_service.get_user_profile(request.deviceId)
                
                weather_ctx_for_plan = ""
                user_location = None
                for line in user_profile_text.split("\n"):
                    if "位置:" in line or "位置：" in line:
                        user_location = line.split(":", 1)[-1].split("：", 1)[-1].strip().lstrip("- ")
                        break
                
                if user_location and weather_service.is_configured:
                    weather_data = await weather_service.get_weather_for_plant(user_location)
                    w = weather_data.get("weather") if weather_data else None
                    if w:
                        weather_ctx_for_plan = (
                            f"城市：{user_location}，"
                            f"天气：{w.get('text', '')}，"
                            f"温度：{w.get('temp', '')}°C，"
                            f"湿度：{w.get('humidity', '')}%"
                        )
                
                plan_prompt = care_advice_service.build_personalized_plan_prompt(
                    plant=plan_target_plant,
                    care_records=care_records,
                    user_profile=user_profile_text,
                    weather_context=weather_ctx_for_plan,
                )
                
                llm_plan_response = await llm_service.chat(
                    message=plan_prompt,
                    conversation_history=[],
                    plant_info=None,
                    user_plants=[],
                    long_term_memory_context=None,
                    care_records=None,
                )
                
                care_plan = care_advice_service.parse_llm_plan_response(
                    llm_response=llm_plan_response,
                    plant=plan_target_plant,
                    care_records=care_records,
                )
                
                # 构建展示文本
                plant_name = care_plan["plantName"]
                is_initial = care_plan.get("isInitial", False)
                
                response_parts = [f"📋 **{plant_name}的个性化养护计划**\n"]
                if is_initial:
                    response_parts.append("*(初始建议 — 将根据你的实际养护节奏逐步优化)*\n")
                
                response_parts.append(f"| 项目 | 建议 |")
                response_parts.append(f"|------|------|")
                response_parts.append(f"| 浇水周期 | 每{care_plan['waterEveryDays']}天 |")
                response_parts.append(f"| 施肥周期 | 每{care_plan['fertilizeEveryDays']}天 |")
                response_parts.append(f"| 光照 | {care_plan['light']} |")
                response_parts.append(f"| 温度 | {care_plan['temperature']} |")
                if care_plan.get("humidity"):
                    response_parts.append(f"| 湿度 | {care_plan['humidity']} |")
                response_parts.append(f"| 换盆 | {care_plan['repotCycle']} |")
                
                next_water = care_plan.get("nextWaterAt", "")
                next_fertilize = care_plan.get("nextFertilizeAt", "")
                if next_water:
                    try:
                        nw = datetime.fromisoformat(next_water)
                        response_parts.append(f"| 下次浇水 | {nw.strftime('%m月%d日')} |")
                    except ValueError:
                        pass
                if next_fertilize:
                    try:
                        nf = datetime.fromisoformat(next_fertilize)
                        response_parts.append(f"| 下次施肥 | {nf.strftime('%m月%d日')} |")
                    except ValueError:
                        pass
                
                response_parts.append("")
                
                if care_plan.get("seasonalNote"):
                    response_parts.append(f"🌸 **当季提醒：** {care_plan['seasonalNote']}")
                
                if care_plan.get("habitTip"):
                    response_parts.append(f"📊 **习惯分析：** {care_plan['habitTip']}")
                
                if care_plan.get("adjustmentReason"):
                    response_parts.append(f"🔧 **调整说明：** {care_plan['adjustmentReason']}")
                
                response_parts.append("")
                response_parts.append("---\n📅 **是否需要将此养护计划添加到日历中以跟踪进程？**\n（回复「是」或「需要」即可自动创建日程）")
                
                response_text = "\n".join(response_parts)
                plant_info = {
                    "id": care_plan.get("plantId", ""),
                    "name": plant_name,
                    "confidence": plan_target_plant.get("confidence", 0),
                    "awaitingPlanConfirmation": False,
                    "awaitingCalendarConfirm": True,
                    "currentCarePlan": care_plan,
                }
                memory = await memory_service.get_memory(request.deviceId)
                await memory_service.update_memory(request.deviceId, {
                    **memory,
                    "_pendingCarePlan": care_plan,
                    "_awaitingCalendarConfirm": True,
                    "_awaitingPlanConfirmation": False,
                    "_pendingPlanPlantId": care_plan.get("plantId", ""),
                })

            elif not is_calendar_confirm:
                weather_context = ""
                weather_info = None
                if post_processor.detect_weather_intent(request.message) and weather_service.is_configured:
                    user_profile = await ltm_service.get_user_profile(request.deviceId)
                    user_location = None
                    for line in user_profile.split("\n"):
                        if "位置:" in line or "位置：" in line:
                            user_location = line.split(":", 1)[-1].split("：", 1)[-1].strip().lstrip("- ")
                            break
                    msg_location = post_processor.extract_location(request.message)
                    query_location = msg_location or user_location
                    if query_location:
                        weather_data = await weather_service.get_weather_for_plant(query_location)
                        if weather_data and (weather_data.get("weather") or weather_data.get("airQuality")):
                            weather_info = {k: v for k, v in weather_data.items() if k != "_time"}
                            w = (weather_data.get("weather") or {}).copy()
                            w.pop("_time", None)
                            a = weather_data.get("airQuality") or {}
                            weather_context = f"\n\n## 实时天气数据（{query_location}）\n"
                            if w:
                                weather_context += f"- 天气: {w.get('text', '')}，温度 {w.get('temp', '')}°C，体感 {w.get('feelsLike', '')}°C\n"
                                weather_context += f"- 湿度: {w.get('humidity', '')}%，{w.get('windDir', '')} {w.get('windScale', '')}级\n"
                            if a:
                                weather_context += f"- 空气质量: AQI={a.get('aqi', '?')}({a.get('category', '')})\n"
                                if a.get("pm2p5"):
                                    weather_context += f"- PM2.5: {a['pm2p5']}\n"
                            plant_advice = weather_data.get("plantAdvice", [])
                            if plant_advice:
                                weather_context += "- 植物养护建议: " + "；".join(plant_advice) + "\n"
                            weather_context += "\n请根据以上实时天气数据回答用户的问题，不要说无法获取天气信息。\n"
                    else:
                        weather_context = "\n注意：用户询问天气但未提供位置信息，请提示用户先告知所在城市。\n"
                intent_result, safety_result = await intent_service.recognize(
                    message=request.message,
                    plant_info=request.currentPlant,
                    user_plants=user_plants
                )

                # 关键词硬拦截：出行/外出类消息强制识别为care_travel，不被AI误判为诊断
                travel_keywords = ["出差", "旅游", "出门", "外出", "不在家", "离家", "旅行", "出远门", "离家几天"]
                symptom_keywords = ["发黄", "枯萎", "有虫", "长斑", "烂根", "掉叶", "卷叶", "发黑", "白粉", "黑斑", "虫子", "蚜虫", "红蜘蛛"]
                if any(kw in request.message for kw in travel_keywords) and not any(kw in request.message for kw in symptom_keywords):
                    intent_result.intent = IntentType.CARE_TRAVEL

                if safety_result.level == SafetyLevel.BLOCK:
                    response_text = f"{safety_result.message}\n\n{safety_result.suggestion}"
                elif safety_result.level == SafetyLevel.URGENT:
                    response_text = f"{safety_result.message}\n\n{safety_result.suggestion}"
                else:
                    user_profile_text = await ltm_service.get_user_profile(request.deviceId)
                    plant_name_for_safety = None
                    if request.currentPlant:
                        plant_name_for_safety = request.currentPlant.get("name")
                    care_keywords = ["浇水", "施肥", "换盆", "修剪", "移到", "搬到", "放在", "晒", "遮", "保暖", "通风"]
                    need_llm_check = any(kw in request.message for kw in care_keywords)
                    enhanced_safety = await safety_llm_service.enhanced_safety_check(
                        message=request.message,
                        basic_safety_result=safety_result,
                        plant_name=plant_name_for_safety,
                        user_profile=user_profile_text,
                        user_plants=user_plants,
                        use_llm=need_llm_check,
                    )

                    # 根据意图类型决定消息格式：非健康诊断意图 → 强制养护建议模式
                    health_intents = {IntentType.HEALTH_DIAGNOSE, IntentType.HEALTH_CHECK, IntentType.HEALTH_TREAT}
                    guided_message = request.message
                    if intent_result.intent not in health_intents:
                        guided_message = (
                            '【格式指令：请用日常对话/养护建议的方式回答，不要使用诊断格式。'
                            '禁止使用「严重程度」「可能病因」「诊断结果」等标签。'
                            '直接给出实用建议即可。】\n'
                            + request.message
                        )

                    if enhanced_safety.level == SafetyLevel.BLOCK:
                        response_text = f"{enhanced_safety.message}\n\n{enhanced_safety.suggestion}"
                    elif intent_result.layer == 1:
                        fixed_response = intent_service.get_fixed_response(intent_result.intent)
                        if fixed_response:
                            response_text = fixed_response
                        else:
                            ltm_context = await ltm_service.build_memory_context(request.deviceId)
                            if weather_context:
                                ltm_context += weather_context
                            response_text = await llm_service.chat(
                                message=guided_message,
                                conversation_history=conversation_history,
                                plant_info=request.currentPlant,
                                user_plants=user_plants,
                                long_term_memory_context=ltm_context,
                                care_records=care_records
                            )
                    else:
                        if enhanced_safety.level == SafetyLevel.WARN:
                            response_text = f"{enhanced_safety.message}\n\n"
                        elif safety_result.level == SafetyLevel.WARN:
                            response_text = f"{safety_result.message}\n\n"
                        else:
                            response_text = ""
                        ltm_context = await ltm_service.build_memory_context(request.deviceId)
                        if weather_context:
                            ltm_context += weather_context
                        llm_response = await llm_service.chat(
                            message=guided_message,
                            conversation_history=conversation_history,
                            plant_info=request.currentPlant,
                            user_plants=user_plants,
                            long_term_memory_context=ltm_context,
                            care_records=care_records
                        )
                        response_text += llm_response
                await ltm_service.extract_and_store_from_intent(
                    device_id=request.deviceId,
                    intent_type=intent_result.intent.value,
                    extracted_data=intent_result.extractedData,
                    user_message=request.message,
                )
        
        # 保存对话记录 - 已移至函数末尾，确保包含所有后处理内容
        # ==================== 对话后处理：提取意图并执行动作 ====================
        post_process_log = []
        
        # 1. 提取位置信息 → 保存到长期记忆 + 获取天气
        location = post_processor.extract_location(request.message)
        if location:
            await ltm_service.update_user_profile(request.deviceId, "基本信息", f"位置: {location}")
            await ltm_service.add_to_memory_index(request.deviceId, "用户偏好", f"位置: {location}")
            await ltm_service.write_daily_log(request.deviceId, f"**用户位置更新**: {location}")
            post_process_log.append(f"已记录您的位置: {location}")
            
            # 自动获取天气信息
            if weather_service.is_configured:
                weather_data = await weather_service.get_weather_for_plant(location)
                if weather_data and (weather_data.get("weather") or weather_data.get("airQuality")):
                    weather_info = {k: v for k, v in weather_data.items() if k != "_time"}
                    w = (weather_data.get("weather") or {}).copy()
                    w.pop("_time", None)
                    a = weather_data.get("airQuality") or {}
                    weather_summary = f"当前{location}天气: {w.get('text', '')} {w.get('temp', '')}°C 湿度{w.get('humidity', '')}%"
                    if a.get("aqi"):
                        weather_summary += f" AQI={a['aqi']}({a.get('category', '')})"
                    post_process_log.append(weather_summary)
                    
                    # 将天气建议追加到回复
                    plant_advice = weather_data.get("plantAdvice", [])
                    if plant_advice and not request.image:  # 图片识别时不追加
                        advice_text = "\n\n**天气养护提示：**\n" + "\n".join(f"- {a}" for a in plant_advice)
                        response_text += advice_text
        
        # 2. 先从用户消息中提取养护操作 → 记录养护记录（在创建提醒之前）
        just_recorded_actions = set()
        care_action = post_processor.extract_care_action(request.message)
        if care_action:
            plant_name, action = care_action
            target_plant = None
            for p in user_plants:
                if plant_name and plant_name in p.get("name", ""):
                    target_plant = p
                    break
            if not target_plant and user_plants:
                target_plant = user_plants[-1]
            if target_plant:
                await memory_service.add_care_record(request.deviceId, target_plant["id"], action)
                just_recorded_actions.add((target_plant.get("id", ""), action))
                post_process_log.append(f"已记录{target_plant['name']}{action}操作")
                completed_count = await calendar_event_service.auto_complete_due_occurrences(
                    request.deviceId, target_plant["id"], action
                )
                if completed_count > 0:
                    post_process_log.append(
                        f"已自动完成{target_plant['name']}{action}日历任务({completed_count}项)"
                    )
        
        # 3. 从 LLM 回复中识别提醒意图 → 创建日历事件（排除刚记录过的动作）
        reminder_details = post_processor.extract_reminder_details(
            response_text, request.message, user_plants
        )
        for detail in reminder_details:
            plant_id = detail.get("plantId", "")
            action = detail.get("action", "")
            if (plant_id, action) in just_recorded_actions:
                continue

            calendar_events = await calendar_event_service.get_events(
                request.deviceId, plant_id=plant_id, action=action
            )
            if calendar_events:
                continue

            plant_name = detail.get("plantName", "")
            action_map = {"water": "浇水", "fertilize": "施肥", "repot": "换盆"}
            scheduled_at = detail.get("scheduledAt") or (
                datetime.now() + timedelta(hours=ReminderScheduleParser.DEFAULT_DELAY_HOURS)
            ).strftime("%Y-%m-%dT%H:%M:%S")
            event_data = {
                "title": f"{action_map.get(action, action)} {plant_name}",
                "eventTime": scheduled_at,
                "repeatType": detail.get("repeatType", "none"),
                "repeatInterval": detail.get("repeatInterval", 1),
                "plantId": plant_id,
                "plantName": plant_name,
                "action": action,
                "priority": "medium",
                "notes": detail.get("message", ""),
            }
            await calendar_event_service.create_event(request.deviceId, event_data)
            action_label = action_map.get(action, "")
            post_process_log.append(f"已创建{plant_name}{action_label}日历提醒({scheduled_at[:16]})")

            if ReminderScheduleParser.is_short_term(scheduled_at):
                mins = max(1, int((datetime.fromisoformat(scheduled_at) - datetime.now()).total_seconds() / 60))
                push_msg = f"{mins}分钟后记得给{plant_name}{action_label}"
                await memory_service.append_active_push(request.deviceId, {
                    "type": "care_reminder",
                    "message": push_msg,
                    "timestamp": datetime.now().isoformat(),
                    "read": False,
                    "plantId": plant_id,
                    "scheduledAt": scheduled_at,
                })
                post_process_log.append(f"已添加即时提醒推送: {push_msg}")
        
        # 4. 提取用户偏好 → 保存到长期记忆
        preference = post_processor.extract_user_preference(request.message)
        if preference:
            key, value = preference
            await ltm_service.update_user_profile(request.deviceId, "养护偏好", f"{key}: {value}")
            post_process_log.append(f"已记录偏好: {key}={value}")
        
        # 5. 提取养护环境 → 更新用户档案
        env_info = post_processor.extract_care_environment(request.message)
        if env_info:
            key, value = env_info
            await ltm_service.update_user_profile(request.deviceId, "基本信息", f"{key}: {value}")
            post_process_log.append(f"已记录环境: {key}={value}")
        
        # 6. 检测用户纠正 → 保存反馈记忆（增强版：提取纠正内容）
        correction_content = post_processor.extract_correction_content(request.message, response_text)
        if correction_content:
            plant_name_for_feedback = post_processor.extract_plant_name(request.message)
            await ltm_service.add_feedback_memory(
                device_id=request.deviceId,
                rule=correction_content["rule"],
                why=correction_content["why"],
                how_to_apply=correction_content["how_to_apply"],
                source="user_correction",
                plant_name=plant_name_for_feedback,
            )
            post_process_log.append("已记录您的纠正到长期记忆")
        
        # 7. 检测用户确认 → 默认认可机制
        if post_processor.detect_user_confirmation(request.message) and len(request.message) < 20:
            await ltm_service.add_to_memory_index(
                request.deviceId, "养护经验",
                f"用户确认: {request.message[:80]}"
            )

        # 8. 检测用户采纳建议
        if post_processor.detect_follow_advice(request.message, response_text):
            post_process_log.append("检测到您采纳了建议")
        
        # 8.5. 检测对话中的日程调整意图 → 直接执行日程操作
        schedule_intent = post_processor.detect_schedule_adjustment_intent(request.message)
        if schedule_intent:
            try:
                impact_cache = weather_care_impact_service._load_cache(request.deviceId)
                pending_adjustments = impact_cache.get("scheduleAdjustments", [])

                if schedule_intent["action"] == "confirm" and pending_adjustments:
                    for adj in pending_adjustments:
                        event_id = adj.get("eventId", "")
                        new_time = adj.get("newTime", "")
                        if event_id and new_time:
                            ok = await weather_care_impact_service.execute_schedule_adjustment(
                                request.deviceId, event_id, new_time
                            )
                            if ok:
                                post_process_log.append(f"已确认调整: {adj.get('title', '')} → {new_time[:16]}")
                    impact_cache["scheduleAdjustments"] = []
                    weather_care_impact_service._save_cache(request.deviceId, impact_cache)
                    response_text += "\n\n✅ 已为您调整养护日程，可以放心按新计划来啦！"

                elif schedule_intent["action"] == "postpone" and pending_adjustments:
                    target = schedule_intent.get("target")
                    for adj in pending_adjustments:
                        if target and target not in adj.get("title", ""):
                            continue
                        event_id = adj.get("eventId", "")
                        new_time = adj.get("newTime", "")
                        if event_id and new_time:
                            ok = await weather_care_impact_service.execute_schedule_adjustment(
                                request.deviceId, event_id, new_time
                            )
                            if ok:
                                post_process_log.append(f"已推迟: {adj.get('title', '')} → {new_time[:16]}")
                    impact_cache["scheduleAdjustments"] = []
                    weather_care_impact_service._save_cache(request.deviceId, impact_cache)
                    response_text += "\n\n✅ 已为您推迟养护日程，记得到时候按时照看哦！"

                elif schedule_intent["action"] == "dismiss":
                    if pending_adjustments:
                        impact_cache["scheduleAdjustments"] = []
                        weather_care_impact_service._save_cache(request.deviceId, impact_cache)
                        post_process_log.append("用户选择保持原计划，已忽略调整建议")
                        response_text += "\n\n👌 好的，按原计划进行，注意天气变化哦！"

                elif schedule_intent["action"] == "skip":
                    target = schedule_intent.get("target") or "water"
                    today_tasks = await care_task_service.get_due_today_tasks(request.deviceId)
                    for task in today_tasks.get("today", []) + today_tasks.get("overdue", []):
                        if task.get("action") == target:
                            event_id = task.get("id", task.get("eventId", ""))
                            if event_id:
                                await calendar_event_service.delete_event(request.deviceId, event_id)
                                post_process_log.append(f"已跳过: {task.get('title', '')}")
                    if pending_adjustments:
                        impact_cache["scheduleAdjustments"] = []
                        weather_care_impact_service._save_cache(request.deviceId, impact_cache)
                    response_text += "\n\n👌 好的，这次跳过了，下次再提醒你！"

            except Exception as e:
                post_process_log.append(f"日程调整意图处理失败: {e}")
        
        # 11. 写入每日日志
        await ltm_service.write_daily_log(
            request.deviceId,
            f"**用户**: {request.message[:100]}\n**助手**: {response_text[:200]}"
        )
        
        # 12. 保存对话记录（包含完整的元数据：图片/植物信息/养护计划/天气）
        await memory_service.add_conversation(
            device_id=request.deviceId, role="user", content=request.message,
            session_id=request.sessionId, image=request.image
        )
        await memory_service.add_conversation(
            device_id=request.deviceId, role="assistant", content=response_text,
            session_id=request.sessionId, plant_info=plant_info,
            care_plan=care_plan, weather_info=weather_info
        )
        
        # 获取更新后的植物列表
        updated_plants = await memory_service.get_plants(request.deviceId)
        
        # 获取更新后的提醒（从日历系统获取）
        pending_reminders = await care_task_service.get_pending_reminders(request.deviceId)
        
        return ChatResponse(
            response=response_text,
            plantInfo=plant_info,
            plants=updated_plants,
            carePlan=care_plan,
            reminders=pending_reminders,
            postProcessLog=post_process_log if post_process_log else None,
            weatherInfo=weather_info
        )
    
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except LLMServiceError as e:
        print(f"LLM error: {e}")
        raise HTTPException(status_code=503, detail=f"AI服务暂时不可用。{str(e)}")
    except Exception as e:
        import traceback
        print(f"Chat error: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
