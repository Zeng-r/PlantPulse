# PlantPulse — 植物养护助手

AI 驱动的智能植物养护应用，支持聊天交互、植物库管理、养护日历、天气监控与智能提醒。

## 技术栈

| 层 | 技术 |
|---|------|
| 前端 | Vue 3 (Composition API) + Vite + Element Plus + Axios |
| 后端 | FastAPI + LangChain + Pydantic |
| LLM | 通义千问 (阿里云 DashScope) |
| 外部 API | PlantNet (植物识别)、和风天气 (QWeather) |
| 定时任务 | APScheduler |
| 数据存储 | SQLite (`plantpulse.db`) + 设备目录 JSON（LTM、天气缓存等） |

## 项目结构

```
PlantPulse/
├── frontend/                     # Vue 3 前端
│   ├── src/
│   │   ├── main.js               # 入口：注册 ElementPlus + 图标
│   │   ├── App.vue               # 根组件：布局、导航、顶层状态
│   │   ├── config.js             # API_BASE_URL = localhost:8000
│   │   ├── style.css             # 全局 CSS 变量
│   │   ├── components/           # UI 组件
│   │   │   ├── PlantSidebar.vue  # 左侧边栏（植物列表、会话、提醒、LTM、智能告警）
│   │   │   ├── Dashboard.vue     # 控制台（天气、环境、统计、任务）
│   │   │   ├── PlantLibrary.vue  # 植物库（网格视图、详情、搜索）
│   │   │   ├── AddPlant.vue      # 添加植物向导（多步骤，支持拍照识别）
│   │   │   ├── CareCalendar.vue  # 养护日历（月/周/日视图、周报/月报）
│   │   │   └── WeatherImpactDetail.vue # 天气影响详情弹窗
│   │   ├── stores/               # Pinia（weather、device、plants）
│   │   └── composables/          # 组合式 API
│   │       ├── useCalendar.js    # 日历逻辑
│   │       ├── useChat.js        # 聊天逻辑
│   │       ├── useMemory.js      # 记忆 CRUD
│   │       ├── useReminders.js   # 待办（calendar pending-tasks API）
│   │       ├── useDashboard.js   # 控制台数据
│   │       ├── usePlantLibrary.js
│   │       ├── useLtm.js
│   │       ├── useSmartAlert.js  # 后端 AlertPolicy API
│   │       ├── useDevice.js
│   │       └── useUtils.js
│   └── package.json              # 依赖：Vue 3、Element Plus、Axios
│
├── backend/                      # FastAPI 后端
│   ├── main.py                   # 入口：生命周期、定时任务、路由注册
│   ├── config.py                 # 目录路径、模式版本
│   ├── models/schemas.py         # 所有 Pydantic 模型
│   ├── routers/                  # API 路由（每个文件一个路由模块）
│   │   ├── chat.py               # /api/chat、/api/welcome
│   │   ├── memory.py             # /api/memory CRUD
│   │   ├── calendar_events.py    # /api/calendar 事件 CRUD
│   │   ├── enhanced.py           # /api/enhanced 日历/报告/知识库
│   │   ├── dashboard.py          # /api/dashboard
│   │   ├── weather.py            # /api/weather
│   │   ├── plant.py              # /api/plant/identify
│   │   ├── care.py               # 养护建议
│   │   ├── ltm.py                # 长期记忆
│   │   ├── health.py             # 健康检查
│   │   ├── environment.py        # 室内环境
│   │   ├── weather_impact.py     # 天气影响评估
│   │   └── smart_alerts.py       # 智能告警
│   └── app_services/             # 业务服务层（单例模式）
│       ├── service_container.py  # 全局服务实例
│       ├── db_service.py         # SQLite
│       ├── memory_service.py     # 记忆聚合
│       ├── memory_facade.py      # schema v3
│       ├── care_record_service.py / care_task_service.py / plant_health_service.py
│       ├── calendar_occurrence_service.py / plant_utils.py
│       ├── calendar_event_service.py / care_calendar_service.py
│       ├── llm_service.py / weather_service.py / intent_service.py
│       └── ...
│
└── backend/data/                 # 数据目录
    ├── plantpulse.db             # SQLite 主库（植物、记录、日历、会话等）
    └── memory/                   # 设备级文件（LTM、天气缓存、迁移遗留 JSON）
        ├── memories.json         # 仅迁移用，运行时不再写入
        └── device_*/             # 单设备 LTM / 缓存子目录
```

## 启动方式

```bash
# 后端
cd backend
pip install -r requirements.txt
python main.py                    # http://localhost:8000

# 前端
cd frontend
npm install
npm run dev                       # http://localhost:5173

# 一键启动
# 根目录下使用 start-all.bat（Windows）
```

## 核心架构决策

### 前端无路由
当前版本使用 `App.vue` 中的 `activeNav` ref + `v-if` 实现 tab 导航（"助手"/"控制台"/"植物库"/"日历"），无 vue-router。这意味着：
- 没有基于 URL 的导航，所有页面共享同一个 URL
- 浏览器前进/后退不可用
- 状态通过 composables 和 props 层层传递管理

### 后端服务容器模式
所有业务服务在 `service_container.py` 中作为模块级单例实例化，所有路由模块从容器导入相同实例。这确保了状态一致性但增加了模块间的耦合。

### 三层意图识别
聊天消息意图识别采用分层策略：
1. Layer 1：关键词匹配（快速、低成本）
2. Layer 2：正则/模式匹配
3. Layer 3：LLM 语义理解（最昂贵，最后调用）

### 数据存储（SQLite + 领域服务）

结构化数据存于 `backend/data/plantpulse.db`（植物、养护记录、日历事件、会话、偏好等）。  
派生字段（`needsWater`、`healthScore`、`pendingTaskCount` 等）由后端服务统一计算，前端只读 API 结果：

| 服务 | 职责 |
|------|------|
| `CareRecordService` | 养护记录唯一写入 |
| `CalendarOccurrenceService` | 日历重复展开 |
| `CareTaskService` | 待办/浇水抵扣 |
| `PlantHealthService` | 有效健康分（相册 > 主表 > 80） |
| `MemoryFacade` | memory API schema v3 聚合 |

设备目录 `backend/data/memory/device_*/` 仍用于 LTM Markdown、天气影响缓存等文件。  
`memories.json` 仅在启动迁移时读取，不再作为运行时主存储。

### 聊天管线
每次用户消息 → LLM 回复 → 后处理管线提取：位置、养护动作、提醒、偏好、环境信息、纠正、日程意图。

## 关键 API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/chat/{device_id}` | 发送消息 |
| GET | `/api/memory/{device_id}` | 获取设备记忆 |
| POST | `/api/plant/identify` | 植物识别 |
| GET | `/api/dashboard/{device_id}` | 控制台聚合数据 |
| GET | `/api/plants-library/{device_id}` | 植物库（含派生字段） |
| GET | `/api/calendar/{device_id}/occurrences` | 日历展开 occurrence |
| GET | `/api/calendar/{device_id}/pending-tasks` | 逾期+今日待办 |
| GET | `/api/alerts/{device_id}` | 智能告警 |
| GET | `/api/enhanced/calendar/{device_id}` | 月度日历 |
| GET | `/api/enhanced/report/weekly/{device_id}` | 周报 |
| GET | `/api/enhanced/report/monthly/{device_id}` | 月报 |
| GET/POST/PUT/DELETE | `/api/calendar/{device_id}/events` | 日历事件 CRUD |
| GET | `/api/weather/{city_name}` | 天气查询 |
| POST | `/api/calendar/{device_id}/check-conflict` | 事件冲突检测 |

## 环境变量

后端 `.env` 需配置：
- `DASHSCOPE_API_KEY` — 通义千问 API Key
- `PLANTNET_API_KEY` — PlantNet API Key
- `QWEATHER_API_KEY` — 和风天气 API Key
