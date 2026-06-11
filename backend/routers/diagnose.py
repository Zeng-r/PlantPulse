from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List, Optional
import json
from datetime import datetime

from models.schemas import DiagnoseRequest
from app_services.service_container import (
    memory_service, health_check_service, llm_service,
    plantnet_service, weather_service, ltm_service,
)

router = APIRouter()


@router.post("/diagnose/{device_id}")
async def diagnose_plant(device_id: str, req: DiagnoseRequest) -> Dict[str, Any]:
    """植物病情诊断（混合策略：图像识别 + 环境数据 + 对话追问）"""
    try:
        # ============ 1. 确定目标植物 ============
        target_plant = None
        need_confirm = False
        plant_name_from_image = None

        if req.plantId:
            plants = await memory_service.get_plants(device_id)
            for p in plants:
                if p.get("id") == req.plantId:
                    target_plant = p
                    break

        if not target_plant and req.symptoms:
            import re
            plant_match = re.search(
                r'(绿萝|龟背竹|蝴蝶兰|多肉|仙人掌|吊兰|发财树|文竹|富贵竹|芦荟|虎皮兰'
                r'|常春藤|君子兰|月季|茉莉|薄荷|兰花|猪笼草|捕蝇草|瓶子草|非洲堇|秋海棠'
                r'|彩叶芋|蔓绿绒|海芋|合果芋|花烛|春羽|粗肋草|喜林芋|苦苣苔)',
                req.symptoms,
            )
            if plant_match:
                target_plant = await memory_service.match_plant_by_name(device_id, plant_match.group(1))

        if not target_plant and req.image:
            try:
                result = await plantnet_service.identify_plant(req.image)
                plant_name_from_image = result.get("name") or result.get("chineseName")
                if plant_name_from_image:
                    target_plant = await memory_service.match_plant_by_name(device_id, plant_name_from_image)
            except Exception as e:
                print(f"[Diagnose] PlantNet识别失败: {e}")

        if not target_plant:
            plants = await memory_service.get_plants(device_id)
            if len(plants) == 1:
                target_plant = plants[0]
            else:
                need_confirm = True

        plant_name = target_plant.get("name", "未知植物") if target_plant else (plant_name_from_image or "未知植物")

        # ============ 2. 收集环境数据 ============
        env_parts = []

        # 2a. 天气数据
        try:
            user_profile = await ltm_service.get_user_profile(device_id)
            user_location = None
            for line in user_profile.split("\n"):
                if "位置:" in line or "位置：" in line:
                    raw = line.split(":", 1)[-1].split("：", 1)[-1].strip().lstrip("- ")
                    if raw and raw != "(待了解)":
                        user_location = raw
                    break

            if user_location and weather_service.is_configured:
                weather_data = await weather_service.get_weather_for_plant(user_location)
                if weather_data and weather_data.get("weather"):
                    w = weather_data["weather"]
                    a = weather_data.get("airQuality") or {}
                    env_parts.append(f"室外天气({user_location}): {w.get('text','')} {w.get('temp','')}°C "
                                     f"湿度{w.get('humidity','')}% {w.get('windDir','')}{w.get('windScale','')}级"
                                     f"{' AQI'+str(a.get('aqi','')) if a.get('aqi') else ''}")
        except Exception as e:
            print(f"[Diagnose] 天气获取失败: {e}")

        # 2b. 室内环境
        try:
            memory = await memory_service.get_memory(device_id)
            indoor_env = memory.get("indoorEnvironment") or {}
            if indoor_env.get("temperature") is not None:
                env_parts.append(f"室内温度: {indoor_env['temperature']}°C")
            if indoor_env.get("humidity") is not None:
                env_parts.append(f"室内湿度: {indoor_env['humidity']}%")
            if indoor_env.get("lightLevel"):
                env_parts.append(f"室内光照: {indoor_env['lightLevel']}")
        except Exception as e:
            print(f"[Diagnose] 室内环境获取失败: {e}")

        # 2c. 植物位置和养护记录
        if target_plant:
            if target_plant.get("location"):
                env_parts.append(f"植物摆放位置: {target_plant['location']}")
            care_records = memory.get("careRecords", [])
            plant_records = [r for r in care_records if r.get("plantId") == target_plant.get("id")]
            if plant_records:
                recent = sorted(plant_records, key=lambda r: r.get("timestamp", ""), reverse=True)[:5]
                record_lines = []
                for r in recent:
                    ts = (r.get("timestamp", "") or "")[:10]
                    action = r.get("action", "未知")
                    notes = r.get("notes", "")
                    action_cn = {"water": "浇水", "fertilize": "施肥", "repot": "换盆", "prune": "修剪"}.get(action, action)
                    record_lines.append(f"{ts} {action_cn}" + (f"({notes})" if notes else ""))
                if record_lines:
                    env_parts.append(f"近期养护记录: {'; '.join(record_lines)}")

        env_data = "\n".join(f"- {p}" for p in env_parts) if env_parts else ""

        # ============ 3. AI 诊断（混合策略） ============
        diagnosis_json = await llm_service.diagnose_symptom(
            plant_name=plant_name,
            symptoms=req.symptoms or "",
            image_base64=req.image,
            env_data=env_data,
            history=None,  # 后续多轮时传入
        )

        try:
            diagnosis = json.loads(diagnosis_json)
        except json.JSONDecodeError:
            diagnosis = {
                "severity": "medium",
                "needFollowup": False,
                "causes": [{"cause": diagnosis_json[:200], "probability": 0.5}],
                "solutions": ["请参考以上分析进行处理"],
                "prevention": "保持定期观察和养护",
            }

        valid_severity = {"mild", "medium", "severe", "urgent"}
        if diagnosis.get("severity") not in valid_severity:
            diagnosis["severity"] = "medium"

        # ============ 4. 处理追问 vs 最终诊断 ============
        need_followup = diagnosis.get("needFollowup", False) and not req.symptoms

        if need_followup:
            # 返回追问前先保存对话（用户图片 + AI 追问）
            try:
                session_id = req.sessionId
                user_content = req.symptoms or "请帮我诊断这株植物的健康状况"
                await memory_service.add_conversation(
                    device_id=device_id, role="user", content=user_content,
                    session_id=session_id, image=req.image,
                )
                assistant_content = f"🔎 初步判断 — {plant_name}\n\n{diagnosis.get('preliminaryFindings', '')}\n\n❓ 需要更多信息：\n" + "\n".join(
                    f"{i+1}. {q}" for i, q in enumerate(diagnosis.get("followupQuestions", []))
                )
                await memory_service.add_conversation(
                    device_id=device_id, role="assistant",
                    content=assistant_content,
                    session_id=session_id,
                    extra={
                        "diagnosis": {
                            "plant": {"name": plant_name, "id": target_plant.get("id") if target_plant else None},
                            "diagnosis": diagnosis,
                            "envData": env_parts,
                            "mode": "followup",
                            "preliminaryFindings": diagnosis.get("preliminaryFindings", ""),
                            "followupQuestions": diagnosis.get("followupQuestions", []),
                            "needConfirm": need_confirm,
                        }
                    },
                )
            except Exception as e:
                print(f"[Diagnose] 保存追问对话失败: {e}")
            return {
                "success": True,
                "plant": target_plant,
                "mode": "followup",
                "preliminaryFindings": diagnosis.get("preliminaryFindings", ""),
                "followupQuestions": diagnosis.get("followupQuestions", []),
                "envData": env_parts,
                "needConfirm": need_confirm,
            }

        # ============ 5. 最终诊断：写入健康档案 ============
        snapshot = None
        if target_plant:
            try:
                snapshot = await health_check_service.analyze_health(
                    device_id, target_plant["id"], req.image or ""
                )
                if snapshot:
                    snapshot["diagnosis"] = diagnosis
                    snapshot["diagnosedAt"] = datetime.now().isoformat()
                    snapshot["severity"] = diagnosis.get("severity", "medium")
                    snapshot["envData"] = env_parts
            except Exception as e:
                print(f"[Diagnose] 写入健康档案失败: {e}")

            if diagnosis.get("severity") in ("severe", "urgent"):
                try:
                    causes_text = "；".join(
                        c.get("cause", "") for c in diagnosis.get("causes", [])[:2]
                    )
                    await memory_service.add_care_record(
                        device_id, target_plant["id"],
                        "diagnose",
                        f"诊断: {causes_text} - 严重度: {diagnosis.get('severity')}",
                    )
                except Exception as e:
                    print(f"[Diagnose] 自动提醒失败: {e}")

        # ============ 6. 保存对话（完整内容） ============
        try:
            user_content = req.symptoms or f"请帮我诊断{plant_name}的健康状况"
            session_id = req.sessionId  # 使用前端传入的会话ID

            # 构建完整的诊断内容
            severity_cn = {"mild": "轻度", "medium": "中度", "severe": "重度", "urgent": "紧急"}
            sev = severity_cn.get(diagnosis.get("severity", "medium"), "中度")

            parts = [f"🩺 病情诊断结果 — {plant_name}"]
            parts.append(f"\n⚠️ 严重程度: {sev}")

            causes = diagnosis.get("causes", [])
            if causes:
                parts.append("\n🔍 可能病因:")
                for i, c in enumerate(causes[:3]):
                    prob = f" ({int(c.get('probability', 0) * 100)}%)" if c.get("probability") else ""
                    parts.append(f"  {['🥇','🥈','🥉'][i] if i < 3 else '▪'} {c.get('cause', '')}{prob}")

            solutions = diagnosis.get("solutions", [])
            if solutions:
                parts.append("\n💊 处理建议:")
                for i, s in enumerate(solutions[:5]):
                    parts.append(f"  {i + 1}. {s}")

            prevention = diagnosis.get("prevention", "")
            if prevention:
                parts.append(f"\n📝 预防措施: {prevention}")

            reasoning = diagnosis.get("analysisReasoning", "")
            if reasoning:
                parts.append(f"\n🧠 综合判断: {reasoning}")

            if env_parts:
                parts.append("\n🌍 环境参考:")
                for ep in env_parts:
                    parts.append(f"  · {ep}")

            assistant_content = "\n".join(parts)

            await memory_service.add_conversation(
                device_id=device_id, role="user", content=user_content,
                session_id=session_id, image=req.image,
            )
            await memory_service.add_conversation(
                device_id=device_id, role="assistant",
                content=assistant_content,
                session_id=session_id,
                extra={
                    "diagnosis": {
                        "plant": {"name": plant_name, "id": target_plant.get("id") if target_plant else None},
                        "diagnosis": diagnosis,
                        "envData": env_parts,
                        "mode": "final",
                        "snapshot": snapshot,
                        "needConfirm": need_confirm,
                    }
                },
            )
        except Exception as e:
            print(f"[Diagnose] 保存对话失败: {e}")

        return {
            "success": True,
            "plant": target_plant,
            "diagnosis": diagnosis,
            "snapshot": snapshot,
            "envData": env_parts,
            "needConfirm": need_confirm,
            "mode": "final",
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))
