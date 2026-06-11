"""
全局服务容器 - 确保所有路由共享同一个服务实例
解决之前每个路由文件独立 new MemoryService() 导致数据不共享的问题
"""

import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from config import DATA_DIR

from app_services.memory_service import MemoryService
from app_services.llm_service import LLMService
from app_services.plantnet_service import PlantNetService
from app_services.care_advice_service import CareAdviceService
from app_services.intent_service import IntentService
from app_services.dream_service import DreamService
from app_services.daily_stats_service import DailyStatsService
from app_services.knowledge_update_service import KnowledgeUpdateService
from app_services.weather_alert_service import WeatherAlertService
from app_services.care_calendar_service import CareCalendarService
from app_services.safety_llm_service import SafetyLLMService
from app_services.monthly_storage_service import MonthlyStorageService
from app_services.voice_service import VoiceService
from app_services.long_term_memory_service import LongTermMemoryService
from app_services.weather_service import WeatherService
from app_services.calendar_event_service import CalendarEventService
from app_services.health_check_service import HealthCheckService
from app_services.environment_adjustment_service import EnvironmentAdjustmentService
from app_services.weather_care_impact_service import WeatherCareImpactService
from app_services.active_push_service import ActivePushService
from app_services.care_record_service import CareRecordService
from app_services.care_task_service import CareTaskService
from app_services.plant_health_service import PlantHealthService
from app_services.memory_facade import MemoryFacade
from app_services.alert_policy_service import AlertPolicyService
from app_services.db_service import DatabaseService

db_service = DatabaseService()
memory_service = MemoryService(data_dir=DATA_DIR, db_service=db_service)
llm_service = LLMService()
plantnet_service = PlantNetService()
care_advice_service = CareAdviceService()
intent_service = IntentService()
dream_service = DreamService(base_dir=DATA_DIR)
daily_stats_service = DailyStatsService(base_dir=DATA_DIR)
knowledge_update_service = KnowledgeUpdateService(base_dir=DATA_DIR)
weather_alert_service = WeatherAlertService(base_dir=DATA_DIR)
care_calendar_service = CareCalendarService(base_dir=DATA_DIR)
safety_llm_service = SafetyLLMService()
monthly_storage_service = MonthlyStorageService(base_dir=DATA_DIR, db_service=db_service)
voice_service = VoiceService()
ltm_service = LongTermMemoryService(base_dir=DATA_DIR)
weather_service = WeatherService()
calendar_event_service = CalendarEventService(base_dir=DATA_DIR, memory_service=memory_service, db_service=db_service)

care_record_service = CareRecordService(
    db_service=db_service,
    calendar_event_service=calendar_event_service,
)
care_task_service = CareTaskService(
    calendar_event_service=calendar_event_service,
    care_record_service=care_record_service,
)
plant_health_service = PlantHealthService(memory_service=memory_service)
memory_service.set_plant_health_service(plant_health_service)
alert_policy_service = AlertPolicyService(care_record_service=care_record_service)
memory_facade = MemoryFacade(
    plant_health_service=plant_health_service,
    care_task_service=care_task_service,
)
memory_service.set_memory_facade(memory_facade)
health_check_service = HealthCheckService(
    llm_service=llm_service,
    memory_service=memory_service,
    calendar_event_service=calendar_event_service,
)
environment_adjustment_service = EnvironmentAdjustmentService(memory_service=memory_service, weather_service=weather_service, care_advice_service=care_advice_service)

weather_care_impact_service = WeatherCareImpactService(
    base_dir=DATA_DIR, memory_service=memory_service, weather_service=weather_service,
    calendar_service=calendar_event_service, ltm_service=ltm_service, llm_service=llm_service,
    care_record_service=care_record_service, care_task_service=care_task_service,
    plant_health_service=plant_health_service,
)

calendar_event_service.care_task_service = care_task_service

care_record_service.weather_impact = weather_care_impact_service
calendar_event_service.weather_impact = weather_care_impact_service
memory_service.set_weather_care_impact_service(weather_care_impact_service)

memory_service.set_monthly_storage_service(monthly_storage_service)
memory_service.set_ltm_service(ltm_service)
memory_service.set_calendar_event_service(calendar_event_service)
memory_service.set_care_record_service(care_record_service)
monthly_storage_service.set_care_record_service(care_record_service)

active_push_service = ActivePushService(base_dir=DATA_DIR, memory_service=memory_service)

scheduler = None
weather_impact_interval_hours = 2
