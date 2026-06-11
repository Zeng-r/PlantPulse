from fastapi import APIRouter, HTTPException
from app_services.service_container import (
    memory_service, care_advice_service, llm_service, ltm_service, weather_service
)
from typing import Dict, Any
from datetime import datetime


router = APIRouter()


@router.get("/care/plan/{device_id}/{plant_id}")
async def get_care_plan(device_id: str, plant_id: str) -> Dict[str, Any]:
    """获取指定植物的个性化养护计划（LLM驱动，同源数据）"""
    try:
        memory = await memory_service.get_memory(device_id)
        plants = memory.get("plants", [])
        care_records = memory.get("careRecords", [])

        plant = next((p for p in plants if p.get("id") == plant_id), None)
        if not plant:
            raise HTTPException(status_code=404, detail="未找到该植物")

        # 获取用户画像
        user_profile_text = await ltm_service.get_user_profile(device_id)

        # 获取天气上下文
        weather_ctx = ""
        user_location = None
        for line in user_profile_text.split("\n"):
            if "位置:" in line or "位置：" in line:
                user_location = line.split(":", 1)[-1].split("：", 1)[-1].strip().lstrip("- ")
                break

        if user_location and weather_service.is_configured:
            weather_data = await weather_service.get_weather_for_plant(user_location)
            w = weather_data.get("weather", {})
            if w:
                weather_ctx = (
                    f"城市：{user_location}，"
                    f"天气：{w.get('text', '')}，"
                    f"温度：{w.get('temp', '')}°C，"
                    f"湿度：{w.get('humidity', '')}%"
                )

        # 构建LLM prompt
        plan_prompt = care_advice_service.build_personalized_plan_prompt(
            plant=plant,
            care_records=care_records,
            user_profile=user_profile_text,
            weather_context=weather_ctx,
        )

        # 调用LLM生成计划
        llm_response = await llm_service.chat(
            message=plan_prompt,
            conversation_history=[],
            plant_info=None,
            user_plants=[],
            long_term_memory_context=None,
            care_records=None,
        )

        # 从LLM回复中提取JSON填充carePlan
        plan = care_advice_service.parse_llm_plan_response(
            llm_response=llm_response,
            plant=plant,
            care_records=care_records,
        )

        # 同时生成展示文本（和chat.py第二步同源）
        plant_name = plan["plantName"]
        is_initial = plan.get("isInitial", False)

        response_parts = [f"📋 **{plant_name}的个性化养护计划**\n"]
        if is_initial:
            response_parts.append("*(初始建议 — 将根据你的实际养护节奏逐步优化)*\n")

        response_parts.append(f"| 项目 | 建议 |")
        response_parts.append(f"|------|------|")
        response_parts.append(f"| 浇水周期 | 每{plan['waterEveryDays']}天 |")
        response_parts.append(f"| 施肥周期 | 每{plan['fertilizeEveryDays']}天 |")
        response_parts.append(f"| 光照 | {plan['light']} |")
        response_parts.append(f"| 温度 | {plan['temperature']} |")
        if plan.get("humidity"):
            response_parts.append(f"| 湿度 | {plan['humidity']} |")
        response_parts.append(f"| 换盆 | {plan['repotCycle']} |")

        next_water = plan.get("nextWaterAt", "")
        next_fertilize = plan.get("nextFertilizeAt", "")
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

        if plan.get("seasonalNote"):
            response_parts.append(f"🌸 **当季提醒：** {plan['seasonalNote']}")

        if plan.get("habitTip"):
            response_parts.append(f"📊 **习惯分析：** {plan['habitTip']}")

        if plan.get("adjustmentReason"):
            response_parts.append(f"🔧 **调整说明：** {plan['adjustmentReason']}")

        plan["detailText"] = "\n".join(response_parts)

        return {"success": True, "plan": plan}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
