from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from contextlib import asynccontextmanager
from datetime import datetime
import uvicorn
from dotenv import load_dotenv
import os
import sys
import io
import asyncio

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(dotenv_path=os.path.join(BASE_DIR, ".env"))

from routers import chat, memory, plant, care, ltm, weather, enhanced, calendar_events, dashboard, health, environment, weather_impact, smart_alerts, album, diagnose, tts
from app_services.service_container import (
    memory_service, db_service,
    dream_service, daily_stats_service, knowledge_update_service,
    weather_alert_service, care_calendar_service, monthly_storage_service,
    ltm_service, weather_service, calendar_event_service,
    weather_care_impact_service,
)


async def _migrate_json_to_sqlite():
    """将 memories.json 中的旧数据迁移到 SQLite"""
    import json as _json
    json_path = os.path.join(BASE_DIR, "data", "memory", "memories.json")
    if not os.path.exists(json_path):
        print("[Migration] 未发现JSON数据文件，跳过迁移")
        return

    # 检查是否已迁移
    try:
        row = db_service._conn.execute(
            "SELECT preferences FROM device_preferences WHERE device_id = '_migration'"
        ).fetchone()
        if row:
            prefs = _json.loads(row[0] or "{}")
            if prefs.get("_migrated"):
                print("[Migration] 数据已迁移，跳过")
                return
    except Exception:
        pass

    print("[Migration] 开始将JSON数据迁移到SQLite...")
    try:
        with open(json_path, 'r', encoding='utf-8') as f:
            memories = _json.load(f)
    except Exception as e:
        print(f"[Migration] 读取JSON失败: {e}")
        return

    total_plants = 0
    total_records = 0
    total_sessions = 0
    total_messages = 0

    for device_id, memory in memories.items():
        db_service.ensure_device(device_id)

        # 迁移植物
        plants = memory.get("plants", [])
        for plant in plants:
            try:
                db_service.add_plant(device_id, plant)
                total_plants += 1
            except Exception as e:
                print(f"[Migration] 植物迁移失败 {plant.get('name')}: {e}")

        # 迁移养护记录
        records = memory.get("careRecords", [])
        for record in records:
            try:
                db_service.add_care_record(device_id, record)
                total_records += 1
            except Exception as e:
                print(f"[Migration] 养护记录迁移失败: {e}")

        # 迁移会话和消息
        sessions = memory.get("sessions", [])
        for session in sessions:
            sid = session.get("id", "")
            if not sid:
                continue
            try:
                db_service.create_session(device_id, {
                    "id": sid,
                    "title": session.get("title", "新对话"),
                })
                total_sessions += 1
                for msg in session.get("messages", []):
                    meta = {}
                    for k in ("image", "plantInfo", "carePlan", "weatherInfo", "extra"):
                        if k in msg:
                            meta[k] = msg[k]
                    db_service.add_message(sid, {
                        "role": msg.get("role", ""),
                        "content": msg.get("content", ""),
                        "metadata": meta,
                        "timestamp": msg.get("timestamp", ""),
                    })
                    total_messages += 1
            except Exception as e:
                print(f"[Migration] 会话迁移失败 {sid}: {e}")

        # 迁移偏好
        try:
            db_service.update_preferences(device_id, {
                "preferences": memory.get("preferences", {}),
                "currentSessionId": memory.get("currentSessionId"),
            })
        except Exception as e:
            print(f"[Migration] 偏好迁移失败: {e}")

    # 标记迁移完成（先插入 devices 再插入 device_preferences，满足外键约束）
    try:
        db_service.ensure_device("_migration")
        db_service._conn.execute("""
            INSERT INTO device_preferences (device_id, preferences) VALUES ('_migration', ?)
            ON CONFLICT(device_id) DO UPDATE SET preferences = ?
        """, (_json.dumps({"_migrated": True, "migrated_at": datetime.now().isoformat()}, ensure_ascii=False),
              _json.dumps({"_migrated": True, "migrated_at": datetime.now().isoformat()}, ensure_ascii=False)))
        db_service._conn.commit()
    except Exception as e:
        print(f"[Migration] 标记写入失败（不影响数据）: {e}")

    print(f"[Migration] 迁移完成: {total_plants} 植物, {total_records} 养护记录, "
          f"{total_sessions} 会话, {total_messages} 消息")


async def _scheduled_calendar_notification_check():
    """定时任务：每5分钟检查日历事件提醒"""
    print("[CalendarNotify] 日历通知检查开始...")
    try:
        device_ids = await memory_service.get_all_device_ids()
        if not device_ids:
            return
        total = 0
        for device_id in device_ids:
            notifications = await calendar_event_service.check_calendar_notifications(device_id)
            total += len(notifications)
        if total > 0:
            print(f"[CalendarNotify] 生成了 {total} 条日历通知")
        else:
            print("[CalendarNotify] 暂无新通知")
    except Exception as e:
        print(f"[CalendarNotify] 日历通知检查失败: {e}")


async def _scheduled_weather_alert_check():
    """定时任务：每3小时检查天气预警"""
    print("[WeatherAlert] 天气预警检查开始...")
    try:
        device_ids = await memory_service.get_all_device_ids()
        if not device_ids:
            print("[WeatherAlert] 无活跃设备")
            return

        results = await weather_alert_service.check_all_devices(
            device_ids=device_ids,
            ltm_service=ltm_service,
            memory_service=memory_service,
            weather_service=weather_service,
        )
        total = sum(len(v) for v in results.values())
        if total > 0:
            print(f"[WeatherAlert] 生成了 {total} 条天气预警")
        else:
            print("[WeatherAlert] 暂无天气预警")
    except Exception as e:
        print(f"[WeatherAlert] 检查失败: {e}")


async def _scheduled_daily_stats():
    """定时任务：每天凌晨2点生成统计摘要"""
    print("[DailyStats] 每日统计生成开始...")
    try:
        device_ids = await memory_service.get_all_device_ids()
        if not device_ids:
            print("[DailyStats] 无活跃设备")
            return

        memories = {}
        for device_id in device_ids:
            memories[device_id] = await memory_service.get_memory(device_id)

        results = await daily_stats_service.run_daily_stats_all_devices(
            device_ids=device_ids,
            memories=memories,
            memory_service=memory_service,
        )
        total = len([r for r in results.values() if "error" not in r])
        print(f"[DailyStats] 生成了 {total} 个设备的统计摘要")
    except Exception as e:
        print(f"[DailyStats] 生成失败: {e}")


async def _scheduled_knowledge_update():
    """定时任务：每天凌晨3点更新知识库"""
    print("[KnowledgeUpdate] 知识库更新开始...")
    try:
        device_ids = await memory_service.get_all_device_ids()
        if not device_ids:
            print("[KnowledgeUpdate] 无活跃设备")
            return

        from app_services.service_container import care_advice_service
        results = await knowledge_update_service.run_knowledge_update_all_devices(
            device_ids=device_ids,
            ltm_service=ltm_service,
            memory_service=memory_service,
            care_advice_service=care_advice_service,
        )
        total_rules = sum(r.get("new_rules_count", 0) for r in results.values() if isinstance(r, dict))
        print(f"[KnowledgeUpdate] 提取了 {total_rules} 条新知识规则")
    except Exception as e:
        print(f"[KnowledgeUpdate] 更新失败: {e}")


async def _scheduled_dream_cycle():
    """定时任务：每天凌晨4点执行Dream压缩"""
    print("[Dream] Dream记忆压缩周期开始...")
    try:
        device_ids = await memory_service.get_all_device_ids()
        if not device_ids:
            print("[Dream] 无活跃设备")
            return

        results = await dream_service.run_dream_all_devices(device_ids)
        compressed = sum(
            1 for r in results.values()
            if isinstance(r, dict) and r.get("memory_compress", {}).get("status") == "compressed"
        )
        archived = sum(
            1 for r in results.values()
            if isinstance(r, dict) and r.get("log_archive", {}).get("status") == "archived"
        )
        print(f"[Dream] 压缩了 {compressed} 个索引, 归档了 {archived} 个日志")
    except Exception as e:
        print(f"[Dream] Dream周期失败: {e}")


async def _scheduled_monthly_migration():
    """定时任务：每天凌晨1点检查并迁移按月分文件"""
    print("[MonthlyStorage] 按月存储检查开始...")
    try:
        device_ids = await memory_service.get_all_device_ids()
        for device_id in device_ids:
            storage_info = await monthly_storage_service.get_storage_info(device_id)
            if storage_info["total_files"] == 0:
                memory = await memory_service.get_memory(device_id)
                care_records = memory.get("careRecords", [])
                if care_records:
                    result = await monthly_storage_service.migrate_from_single_file(
                        device_id, care_records
                    )
                    print(f"[MonthlyStorage] 迁移设备 {device_id}: {result['total_records']} 条记录")
    except Exception as e:
        print(f"[MonthlyStorage] 迁移失败: {e}")


async def _scheduled_active_push_check():
    """定时任务：每6小时检查主动推送（未养护提醒、浇水频率异常）"""
    print("[ActivePush] 主动推送检查开始...")
    try:
        from app_services.service_container import active_push_service
        await active_push_service.check_and_push_all_devices()
        print("[ActivePush] 主动推送检查完成")
    except Exception as e:
        print(f"[ActivePush] 检查失败: {e}")


async def _scheduled_weather_care_impact():
    """定时任务：每2小时评估天气对养护的影响并推送"""
    print("[WeatherImpact] 天气养护影响评估开始...")
    try:
        device_ids = await memory_service.get_all_device_ids()
        if not device_ids:
            return
        for device_id in device_ids:
            impact = await weather_care_impact_service.evaluate_impact(device_id, force_refresh=True)
            if impact.get("impactLevel") != "normal":
                pushed = await weather_care_impact_service.push_to_conversation(device_id, impact)
                if pushed:
                    print(f"[WeatherImpact] 设备 {device_id} 天气影响已推送")
        print("[WeatherImpact] 天气养护影响评估完成")
    except Exception as e:
        print(f"[WeatherImpact] 评估失败: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    print("[PlantPulse] 植物养护助手后端服务启动中...")

    plantnet_key = os.getenv("PLANTNET_API_KEY", "")
    dashscope_key = os.getenv("DASHSCOPE_API_KEY", "")

    print("[API] API配置状态:")
    print(f"   PlantNet API: {'[OK] 已配置' if plantnet_key else '[X] 未配置(使用演示模式)'}")
    print(f"   通义千问 API: {'[OK] 已配置' if dashscope_key else '[X] 未配置(使用演示模式)'}")

    qweather_key = os.getenv("QWEATHER_API_KEY", "")
    qweather_host = os.getenv("QWEATHER_API_HOST", "")
    print(f"   和风天气 API: {'[OK] 已配置' if qweather_key else '[X] 未配置'}")
    if qweather_host:
        print(f"   和风天气 Host: {qweather_host}")

    await memory_service.init_memory_storage()

    # 迁移 JSON 数据到 SQLite
    await _migrate_json_to_sqlite()

    scheduler = None
    try:
        from apscheduler.schedulers.asyncio import AsyncIOScheduler
        scheduler = AsyncIOScheduler()

        # 每5分钟：日历事件通知检查
        scheduler.add_job(
            _scheduled_calendar_notification_check,
            "interval", minutes=5,
            id="calendar_notification_check", replace_existing=True,
            next_run_time=datetime.now(),
        )

        # 每3小时：天气预警检查
        scheduler.add_job(
            _scheduled_weather_alert_check,
            "interval", hours=3,
            id="weather_alert_check", replace_existing=True,
            next_run_time=datetime.now(),
        )

        # 每天凌晨2:00：每日统计
        scheduler.add_job(
            _scheduled_daily_stats,
            "cron", hour=2, minute=0,
            id="daily_stats", replace_existing=True,
        )

        # 每天凌晨3:00：知识库更新
        scheduler.add_job(
            _scheduled_knowledge_update,
            "cron", hour=3, minute=0,
            id="knowledge_update", replace_existing=True,
        )

        # 每天凌晨4:00：Dream压缩
        scheduler.add_job(
            _scheduled_dream_cycle,
            "cron", hour=4, minute=0,
            id="dream_cycle", replace_existing=True,
        )

        # 每天凌晨1:00：按月存储迁移
        scheduler.add_job(
            _scheduled_monthly_migration,
            "cron", hour=1, minute=0,
            id="monthly_migration", replace_existing=True,
        )

        # 每2小时：天气养护影响评估与推送
        scheduler.add_job(
            _scheduled_weather_care_impact,
            "interval", hours=2,
            id="weather_care_impact", replace_existing=True,
            next_run_time=datetime.now(),
        )

        # 每6小时：主动推送检查（未养护提醒、浇水频率异常）
        scheduler.add_job(
            _scheduled_active_push_check,
            "interval", hours=6,
            id="active_push_check", replace_existing=True,
            next_run_time=datetime.now(),
        )

        scheduler.start()

        from app_services.service_container import scheduler as _sc_ref
        import app_services.service_container as _sc_mod
        _sc_mod.scheduler = scheduler

        print("[Scheduler] 定时任务已启动:")
        print("  - 日历通知检查: 每5分钟")
        print("  - 天气预警检查: 每3小时")
        print("  - 每日统计生成: 每天02:00")
        print("  - 知识库更新:   每天03:00")
        print("  - Dream压缩:    每天04:00")
        print("  - 按月存储迁移: 每天01:00")
        print("  - 天气养护影响: 每2小时")
        print("  - 主动推送检查: 每6小时")
    except Exception as e:
        print(f"[Scheduler] 定时任务启动失败: {e}")

    print("[OK] 服务启动完成!")
    yield

    if scheduler:
        try:
            scheduler.shutdown(wait=False)
            print("[Scheduler] 定时任务已停止")
        except Exception:
            pass

app = FastAPI(
    title="植物养护助手 API",
    description="AI驱动的植物养护助手后端服务",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router, prefix="/api", tags=["chat"])
app.include_router(memory.router, prefix="/api", tags=["memory"])
app.include_router(plant.router, prefix="/api", tags=["plant"])
app.include_router(care.router, prefix="/api", tags=["care"])
app.include_router(ltm.router, prefix="/api", tags=["ltm"])
app.include_router(weather.router, prefix="/api", tags=["weather"])
app.include_router(enhanced.router, prefix="/api/enhanced", tags=["enhanced"])
app.include_router(calendar_events.router, prefix="/api", tags=["calendar"])
app.include_router(dashboard.router, prefix="/api", tags=["dashboard"])
app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(environment.router, prefix="/api", tags=["environment"])
app.include_router(weather_impact.router, prefix="/api", tags=["weather-impact"])
app.include_router(smart_alerts.router, prefix="/api", tags=["smart-alerts"])
app.include_router(album.router, prefix="/api", tags=["album"])
app.include_router(diagnose.router, prefix="/api", tags=["diagnose"])
app.include_router(tts.router, prefix="/api", tags=["tts"])


@app.get("/")
async def root():
    return {
        "message": "欢迎使用植物养护助手 API",
        "version": "1.0.0",
        "docs": "/docs"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
