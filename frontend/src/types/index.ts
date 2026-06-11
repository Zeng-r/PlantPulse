// ========== 基础类型 ==========

export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
}

// ========== 植物相关 ==========

export interface PlantInfo {
  id: string
  name: string
  image?: string
  species?: string
  family?: string
  genus?: string
  location?: string
  waterEveryDays?: number
  fertilizeEveryDays?: number
  carePlan?: CarePlan
  healthScore?: number
  archived?: boolean
  createdAt?: string
}

export interface CarePlan {
  plantId?: string
  plantName?: string
  waterEveryDays: number
  fertilizeEveryDays: number
  nextWaterAt: string
  nextFertilizeAt: string
  light: string
  temperature: string
  habitTip?: string
}

export interface CareRecord {
  plantId: string
  plantName?: string
  action: 'water' | 'fertilize' | 'repot' | 'prune'
  timestamp: string
  notes?: string
}

// ========== 日历相关 ==========

export type RepeatType = 'none' | 'daily' | 'weekly' | 'monthly' | 'yearly'
export type EventPriority = 'high' | 'medium' | 'low'
export type CalendarAction = 'water' | 'fertilize' | 'repot'
export type ReminderOffset = '0min' | '5min' | '15min' | '30min' | '1hour' | '1day'

export interface CalendarEvent {
  id: string
  deviceId: string
  title: string
  eventTime: string
  repeatType: RepeatType
  repeatInterval: number
  repeatEndDate?: string
  reminderOffsets: ReminderOffset[]
  plantId?: string
  plantName?: string
  action?: CalendarAction
  priority: EventPriority
  notes?: string
  durationMin?: number
  sourceCarePlanId?: string
  completedOccurrences?: string[]
  // 展开后的运行时字段
  _occurrenceTime?: string
  _isOccurrence?: boolean
  _completed?: boolean
  _isPast?: boolean
}

export interface CalendarDay {
  date: string | null
  dayNum: number
  recordCount: number
  eventCount: number
  isToday: boolean
  events?: CalendarEvent[]
}

export interface CalendarData {
  year: number
  month: number
  days: Record<string, { records: CareRecord[] }>
  overview: {
    total_records: number
    active_days: number
  }
}

export interface WeekDay {
  date: string
  dayNum: number
  month: number
  isToday: boolean
  events: CalendarEvent[]
}

// ========== 天气相关 ==========

export interface WeatherNow {
  city?: string
  weather: {
    text: string
    temp: number
    feelsLike: number
    humidity: number
    windDir: string
    windScale: string
  }
  airQuality?: {
    aqi: number
    category: string
    pm2p5?: number
  }
}

export interface WeatherImpact {
  impactLevel: 'normal' | 'moderate' | 'urgent'
  summary: string
  plantImpacts?: PlantImpact[]
  scheduleAdjustments?: ScheduleAdjustment[]
}

export interface PlantImpact {
  plantName: string
  healthScore: number
  currentWaterFreq: string
  suggestedWaterFreq: string
  advice: string
}

export interface ScheduleAdjustment {
  eventId: string
  newTime: string
  title?: string
}

// ========== 聊天相关 ==========

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  timestamp?: string
  image?: string
  plantInfo?: PlantIdentificationResult
  carePlan?: CarePlan
  weatherInfo?: WeatherMessageInfo
  weatherImpact?: WeatherImpactMessage
  _syncedToCalendar?: boolean
  _syncingToCalendar?: boolean
  _generatingPlan?: boolean
}

export interface PlantIdentificationResult {
  name: string
  confidence: number
  family?: string
  genusC?: string
  nameSource?: string
  distribution?: string
  careTips?: string
  awaitingPlanConfirmation?: boolean
}

export interface WeatherMessageInfo {
  city?: string
  weather: WeatherNow['weather']
  airQuality?: WeatherNow['airQuality']
  plantAdvice?: string[]
}

export interface WeatherImpactMessage {
  level: 'moderate' | 'urgent'
  title: string
  content: string
  plantImpacts?: PlantImpact[]
  hasScheduleChange?: boolean
  _pending?: boolean
}

export interface Session {
  id: string
  title: string
  createdAt: string
  updatedAt?: string
}

// ========== 提醒相关 ==========

export interface Reminder {
  id: string
  type: string
  message: string
  plantId?: string
  plantName?: string
  createdAt: string
  done?: boolean
  dismissed?: boolean
}

// ========== 控制台相关 ==========

export interface DashboardData {
  stats?: DashboardStats
  overdueTasks: DashboardTask[]
  upcomingTasks: DashboardTask[]
  todaySummary?: string
}

export interface DashboardStats {
  totalPlants: number
  totalActions: number
  waterCount: number
  fertilizeCount: number
}

export interface DashboardTask {
  id: string
  eventId?: string
  title?: string
  message: string
  plantId?: string
  plantName?: string
  action?: string
  scheduledAt?: string
  priority?: EventPriority
}
