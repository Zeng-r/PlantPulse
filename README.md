# PlantPulse · 植物养护助手

AI 驱动的智能植物养护应用：对话即操作、天气联动决策、植物库与养护日历、智能告警与长期记忆。

面向城市室内植物爱好者，解决「有知识没数据、有提醒没环境感知」的养护痛点。

---

## 功能概览

| 模块 | 说明 |
|------|------|
| **智能对话** | 三层意图识别 + 安全兜底；说「今天给绿萝浇了水」自动记养护记录 |
| **植物识别** | PlantNet 拍照识别，写入植物库 |
| **天气联动** | 和风天气 + 品种规则 + 健康分，评估是否该浇水/调整日程 |
| **智能告警** | 浇水逾期、频率异常等策略检测，支持一键处理 |
| **植物库 & 相册** | 健康分检测、照片对比、派生字段统一由后端计算 |
| **养护日历** | 月/周/日视图、待办、周报/月报 |
| **长期记忆** | 用户画像、每日日志、Markdown LTM，会话越用越个性化 |
| **控制台** | 天气、环境、统计、待办聚合展示 |

---

## 技术栈

| 层 | 技术 |
|----|------|
| 前端 | Vue 3、Vite、Element Plus、Pinia、Axios |
| 后端 | FastAPI、Pydantic、LangChain |
| AI | 通义千问（DashScope） |
| 外部 API | PlantNet、和风天气 |
| 存储 | SQLite + 设备级 Markdown/JSON 记忆目录 |
| 定时任务 | APScheduler（天气评估、主动推送等） |

---

## 快速开始

### 环境要求

- **Node.js** ≥ 16  
- **Python** ≥ 3.10（推荐 3.11+）  
- 通义千问、PlantNet、和风天气的 API Key（见下方）

### 1. 克隆并安装依赖

```bash
git clone https://github.com/Zeng-r/PlantPulse.git
cd PlantPulse

# 后端
cd backend
pip install -r requirements.txt

# 前端
cd ../frontend
npm install
```

### 2. 配置环境变量

```bash
cd backend
copy .env.example .env      # Windows
# cp .env.example .env      # Linux / macOS
```

编辑 `backend/.env`，填入你的 Key（**不要提交 `.env`**）：

```env
DASHSCOPE_API_KEY=your-dashscope-api-key
PLANTNET_API_KEY=your-plantnet-api-key
QWEATHER_API_KEY=your-qweather-api-key
```

可选项（TTS、和风 Host 等）见 [`backend/.env.example`](backend/.env.example)。

**Key 申请地址：**

- [DashScope 控制台](https://dashscope.console.aliyun.com/)
- [PlantNet](https://my.plantnet.org/)
- [和风天气开发平台](https://dev.qweather.com/)

### 3. 启动

**Windows 一键启动（推荐）：**

```bat
start-all.bat
```

**或分别启动：**

```bash
# 终端 1 — 后端 http://localhost:8000
cd backend
python main.py

# 终端 2 — 前端 http://localhost:5173
cd frontend
npm run dev
```

浏览器打开：**http://localhost:5173**

API 文档：**http://localhost:8000/docs**

---

## 项目结构

```
PlantPulse/
├── frontend/                 # Vue 3 前端
│   ├── src/
│   │   ├── components/       # Dashboard、PlantLibrary、CareCalendar 等
│   │   ├── views/            # 助手 / 控制台 / 植物库 / 日历
│   │   ├── composables/      # useChat、useCalendar、useSmartAlert …
│   │   └── stores/           # Pinia
│   └── .env.example
│
├── backend/
│   ├── routers/              # chat、plant、weather_impact、smart_alerts …
│   ├── app_services/         # 业务服务（意图、天气、记忆、健康分 …）
│   ├── models/schemas.py
│   ├── main.py
│   ├── requirements.txt
│   ├── .env.example
│   └── data/                 # 运行时生成，大部分不在 Git 中
│       └── memory/_migration/  # 用户档案空模板
│
├── data/
│   └── 中国植物物种名录.json   # 开源附带的植物名录参考数据
│
├── start-all.bat
└── README.md
```

---

## 使用提示

**对话记养护** — 直接说：「今天给绿萝浇了水」，系统写入记录并尝试完成对应日历待办。

**问天气影响** — 在控制台查看天气养护影响，或在对话中询问「今天要浇水吗」。

**添加植物** — 植物库 → 添加向导，支持拍照识别。

**告警处理** — 侧边栏或控制台中的智能告警可「立即浇水 / 推迟」等。

---

## 本地数据说明

首次运行会在本机自动创建（**不会上传到 GitHub**）：

| 路径 | 内容 |
|------|------|
| `backend/.env` | 你的 API Key |
| `backend/data/plantpulse.db` | 植物、日历、会话、养护记录 |
| `backend/data/memory/device_*/` | 长期记忆、天气缓存、每日日志 |
| `backend/data/plant_db/` 等 | 名称索引等（本地生成或自行维护） |

克隆仓库后若植物中文名本地化不完整，可在本地保留或重新生成 `backend/data/plant_db/` 索引文件。

---

## 开源与安全

- 本仓库**不包含** API Key、用户数据库或个人记忆文件  
- 请勿提交 `.env`、`*.db`、`backend/data/memory/device_*`  
- Fork 后请使用**自己的** API Key  

---

## 许可证

MIT License

---

## 贡献

欢迎提交 Issue 与 Pull Request。提交前请确认未包含密钥与个人数据。
