from pydantic import BaseModel
from typing import Optional, List, Dict, Any, Literal
from datetime import datetime
from enum import Enum

class ChatRequest(BaseModel):
    deviceId: str
    message: str
    image: Optional[str] = None
    currentPlant: Optional[Dict[str, Any]] = None
    sessionId: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    plantInfo: Optional[Dict[str, Any]] = None
    plants: Optional[List[Dict[str, Any]]] = None
    carePlan: Optional[Dict[str, Any]] = None
    reminders: Optional[List[Dict[str, Any]]] = None
    postProcessLog: Optional[List[str]] = None
    weatherInfo: Optional[Dict[str, Any]] = None

class PlantInfo(BaseModel):
    id: str
    name: str
    species: str
    confidence: float
    careTips: str
    addedAt: datetime
    lastWatered: Optional[datetime] = None
    lastFertilized: Optional[datetime] = None
    healthStatus: str = "healthy"
    image: Optional[str] = None
    images: List[str] = []
    location: str = ""
    updatedAt: Optional[datetime] = None
    healthScore: int = 80
    family: str = ""
    genusC: str = ""
    distribution: str = ""
    lowConfidence: bool = False

class MemoryData(BaseModel):
    deviceId: str
    plants: List[Dict[str, Any]] = []
    conversationHistory: List[Dict[str, str]] = []
    careRecords: List[Dict[str, Any]] = []
    preferences: Dict[str, Any] = {}

class CareRecord(BaseModel):
    plantId: str
    action: str  # water, fertilize, repot, etc.
    timestamp: datetime
    notes: Optional[str] = None

# ==================== 意图识别相关模型 ====================

class IntentCategory(str, Enum):
    """意图大类"""
    GREETING = "greeting"           # 寒暄问候
    PLANT_CARE = "plant_care"       # 植物养护
    PLANT_HEALTH = "plant_health"   # 植物健康
    PLANT_INFO = "plant_info"       # 植物信息
    GENERAL = "general"             # 通用对话

class IntentType(str, Enum):
    """子意图类型"""
    # 寒暄问候类
    GREETING_HELLO = "greeting_hello"           # 打招呼
    GREETING_THANKS = "greeting_thanks"         # 感谢
    GREETING_BYE = "greeting_bye"               # 告别
    GREETING_CONFIRM = "greeting_confirm"       # 确认
    
    # 植物养护类
    CARE_WATER = "care_water"                   # 浇水相关
    CARE_FERTILIZE = "care_fertilize"           # 施肥相关
    CARE_LIGHT = "care_light"                   # 光照相关
    CARE_TEMPERATURE = "care_temperature"       # 温度相关
    CARE_REPOT = "care_repot"                   # 换盆相关
    CARE_PRUNE = "care_prune"                   # 修剪相关
    CARE_RECORD = "care_record"                 # 记录养护操作
    CARE_REMINDER = "care_reminder"             # 养护提醒
    CARE_TRAVEL = "care_travel"                 # 出行/外出期间植物照料

    # 植物健康类
    HEALTH_DIAGNOSE = "health_diagnose"         # 症状诊断
    HEALTH_CHECK = "health_check"               # 健康检查
    HEALTH_TREAT = "health_treat"               # 治疗建议
    
    # 植物信息类
    INFO_IDENTIFY = "info_identify"             # 植物识别
    INFO_QUERY = "info_query"                   # 信息查询
    INFO_LIST = "info_list"                     # 植物列表
    
    # 通用对话
    GENERAL_CHAT = "general_chat"               # 普通对话
    GENERAL_HELP = "general_help"               # 帮助请求

class SafetyLevel(str, Enum):
    """安全等级"""
    SAFE = "safe"           # 安全，可以执行
    WARN = "warn"           # 警告，需要提示用户
    BLOCK = "block"         # 拦截，禁止执行
    URGENT = "urgent"       # 紧急，建议就医（专业咨询）

class IntentRecognitionResult(BaseModel):
    """意图识别结果"""
    intent: IntentType                      # 识别的意图
    category: IntentCategory                # 意图大类
    confidence: float                       # 置信度 0-1
    reasoning: str                          # 推理过程
    extractedData: Optional[Dict[str, Any]] = None  # 提取的数据
    safetyCheck: Optional[Dict[str, Any]] = None   # 安全检查结果
    layer: int                              # 识别层级（1/2/3）

class SafetyCheckResult(BaseModel):
    """安全检查结果"""
    level: SafetyLevel                      # 安全等级
    keywords: List[str] = []                # 触发的关键词
    message: str                            # 提示消息
    suggestion: Optional[str] = None        # 建议操作

# ==================== 养护提醒相关模型 ====================

# ==================== 增强功能相关模型 ====================

class VoiceConfigResponse(BaseModel):
    """语音交互配置响应"""
    stt: Dict[str, Any] = {}
    tts: Dict[str, Any] = {}
    supportedFeatures: Dict[str, Any] = {}

class CareCalendarDay(BaseModel):
    """养护日历单日数据"""
    records: List[Dict[str, Any]] = []
    scheduled: List[Dict[str, Any]] = []
    summary: str = ""

class WeatherAlertItem(BaseModel):
    """天气预警项"""
    type: str
    level: str
    title: str
    message: str
    plantAdvice: str

class DreamResult(BaseModel):
    """Dream压缩结果"""
    memoryCompress: Dict[str, Any] = {}
    logArchive: Dict[str, Any] = {}
    feedbackCleanup: Dict[str, Any] = {}

class MonthlyStatsResponse(BaseModel):
    """月度统计响应"""
    year: int
    month: int
    totalRecords: int = 0
    byAction: Dict[str, int] = {}
    byPlant: Dict[str, int] = {}

# ==================== 养护日历日程模型 ====================

class CalendarRepeatType(str, Enum):
    NONE = "none"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"

class CalendarReminderOffset(str, Enum):
    M0 = "0min"
    M5 = "5min"
    M15 = "15min"
    M30 = "30min"
    H1 = "1hour"
    D1 = "1day"

class CalendarEventPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

class CalendarEventRequest(BaseModel):
    deviceId: str
    title: str
    eventTime: str
    repeatType: CalendarRepeatType = CalendarRepeatType.NONE
    repeatInterval: int = 1
    repeatEndDate: Optional[str] = None
    reminderOffsets: List[CalendarReminderOffset] = []
    plantId: Optional[str] = None
    plantName: Optional[str] = None
    action: Optional[str] = None
    priority: CalendarEventPriority = CalendarEventPriority.MEDIUM
    notes: Optional[str] = None
    sourceCarePlan: Optional[Dict[str, Any]] = None

class CalendarEventUpdateRequest(BaseModel):
    title: Optional[str] = None
    eventTime: Optional[str] = None
    repeatType: Optional[CalendarRepeatType] = None
    repeatInterval: Optional[int] = None
    repeatEndDate: Optional[str] = None
    reminderOffsets: Optional[List[CalendarReminderOffset]] = None
    priority: Optional[CalendarEventPriority] = None
    notes: Optional[str] = None
    operationNote: Optional[str] = None

class CalendarEventResponse(BaseModel):
    id: str
    deviceId: str
    title: str
    eventTime: str
    repeatType: CalendarRepeatType
    repeatInterval: int
    repeatEndDate: Optional[str] = None
    reminderOffsets: List[CalendarReminderOffset]
    plantId: Optional[str] = None
    plantName: Optional[str] = None
    action: Optional[str] = None
    priority: CalendarEventPriority
    notes: Optional[str] = None
    sourceCarePlanId: Optional[str] = None
    completedOccurrences: List[str] = []
    createdAt: str
    updatedAt: str

class CalendarConflictInfo(BaseModel):
    hasConflict: bool
    conflictingEvents: List[Dict[str, Any]] = []
    message: Optional[str] = None

class CalendarOperationLog(BaseModel):
    id: str
    eventId: str
    operation: str
    timestamp: str
    detail: str
    operator: str = "system"


# ==================== 植物健康监测模型 ====================

class HealthStatus(str, Enum):
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"

class HealthSnapshot(BaseModel):
    id: str
    plantId: str
    date: str
    healthScore: int
    healthStatus: HealthStatus
    issues: List[str] = []
    suggestions: List[str] = []
    trend: Optional[str] = None
    createdAt: str

class HealthCheckRequest(BaseModel):
    image: str

class HealthTrendResponse(BaseModel):
    plantId: str
    snapshots: List[Dict[str, Any]] = []
    trendDirection: Optional[str] = None
    avgScore: Optional[float] = None


# ==================== 室内环境模型 ====================

class EnvironmentSource(str, Enum):
    MANUAL = "manual"
    IOT_SENSOR = "iot_sensor"
    ESTIMATED = "estimated"

class IndoorEnvironment(BaseModel):
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    lightLevel: Optional[str] = None
    source: EnvironmentSource = EnvironmentSource.MANUAL
    updatedAt: str

class EnvironmentUpdateRequest(BaseModel):
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    lightLevel: Optional[str] = None
    source: EnvironmentSource = EnvironmentSource.MANUAL

class CareAdjustment(BaseModel):
    waterAdjustment: float = 1.0
    fertilizeAdjustment: float = 1.0
    suggestions: List[str] = []
    reason: Optional[str] = None


# ==================== 天气智能主动反馈模型 ====================

class WeatherImpactLevel(str, Enum):
    NORMAL = "normal"
    MODERATE = "moderate"
    URGENT = "urgent"

class PlantCareFrequency(BaseModel):
    currentDays: float
    suggestedDays: float
    reason: str

class FertilizeAdvice(BaseModel):
    action: str = "normal"
    reason: str = ""
    resumeAfter: Optional[str] = None

class PlantImpactItem(BaseModel):
    plantId: str
    plantName: str
    healthScore: int = 80
    healthStatus: str = "healthy"
    waterFrequency: Optional[PlantCareFrequency] = None
    fertilizeAdvice: Optional[FertilizeAdvice] = None
    careActions: List[Dict[str, Any]] = []

class ScheduleAdjustmentItem(BaseModel):
    eventId: str
    title: str
    scheduledAt: str
    suggestion: str = "postpone"
    newTime: Optional[str] = None
    reason: str = ""

class WeatherImpactResponse(BaseModel):
    impactLevel: WeatherImpactLevel = WeatherImpactLevel.NORMAL
    summary: str = ""
    weatherSnapshot: Dict[str, Any] = {}
    plantImpacts: List[PlantImpactItem] = []
    scheduleAdjustments: List[ScheduleAdjustmentItem] = []
    pushMessage: Optional[Dict[str, Any]] = None

class ScheduleAdjustRequest(BaseModel):
    eventId: str
    newTime: str

class ScheduleDismissRequest(BaseModel):
    eventId: str


# ==================== 智能相册模型 ====================

class AlbumEntryUploadRequest(BaseModel):
    """上传照片请求"""
    image: str
    notes: Optional[str] = ""
    heightCm: Optional[float] = None
    leafCount: Optional[int] = None


class AlbumEntryUpdateRequest(BaseModel):
    """更新相册条目（仅生长数据和备注）"""
    notes: Optional[str] = None
    heightCm: Optional[float] = None
    leafCount: Optional[int] = None


class AlbumCompareRequest(BaseModel):
    """照片对比请求"""
    entryId1: str
    entryId2: str
    useAI: bool = False


class AlbumEntryResponse(BaseModel):
    """相册条目响应"""
    id: str
    photo: str
    timestamp: str
    healthScore: Optional[int] = None
    healthStatus: Optional[str] = None
    healthIssues: List[str] = []
    healthSuggestions: List[str] = []
    heightCm: Optional[float] = None
    leafCount: Optional[int] = None
    autoTags: List[str] = []
    notes: str = ""


class AlbumCompareResponse(BaseModel):
    """照片对比响应"""
    entry1: Dict[str, Any]
    entry2: Dict[str, Any]
    diff: Dict[str, Any] = {}


# ==================== 病情诊断模型 ====================

class DiagnoseRequest(BaseModel):
    """诊断请求"""
    image: Optional[str] = None
    symptoms: str = ""
    plantId: Optional[str] = None
    sessionId: Optional[str] = None


class DiagnoseCause(BaseModel):
    """病因项"""
    cause: str
    probability: float = 0.0


class DiagnoseResult(BaseModel):
    """诊断结果"""
    severity: str = "medium"        # mild / medium / severe / urgent
    causes: List[Dict[str, Any]] = []
    solutions: List[str] = []
    prevention: str = ""


class DiagnoseResponse(BaseModel):
    """诊断响应"""
    success: bool
    plant: Optional[Dict[str, Any]] = None
    diagnosis: Optional[Dict[str, Any]] = None
    snapshot: Optional[Dict[str, Any]] = None
    needConfirm: bool = False
