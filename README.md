# 植物养护助手 - PlantPulse

🌱 一个AI驱动的植物养护助手,帮助您科学养护植物。

## 项目简介

植物养护助手是一个集植物识别、养护建议、症状诊断、智能提醒于一体的AI应用。通过拍照识别植物品种,通过对话询问植物状态,提供个性化的养护建议。

### 核心功能

- **植物品种识别**: 拍照识别植物品种(准确率85-95%)
- **养护建议**: 基于植物品种提供个性化养护建议
- **症状诊断**: 通过对话诊断植物健康问题
- **智能提醒**: 自动提醒浇水、施肥、换盆等养护事项
- **长期记忆**: 记住您的植物清单和养护记录
- **语音交互**: 支持语音记录养护操作(待实现)

## 技术栈

### 前端
- Vue 3 + Vite
- Element Plus
- Axios

### 后端
- FastAPI
- LangChain
- 通义千问(LLM)
- PlantNet(植物识别)

## 快速开始

### 1. 环境要求

- Node.js >= 16
- Python >= 3.8

### 2. 安装依赖

#### 前端
```bash
cd frontend
npm install
```

#### 后端
```bash
cd backend
pip install -r requirements.txt
```

### 3. 配置 API 密钥

```bash
cd backend
copy .env.example .env   # Windows
# cp .env.example .env   # Linux/macOS
```

编辑 `backend/.env`，填入你的 Key（**切勿将 `.env` 提交到 Git**）：

```env
DASHSCOPE_API_KEY=your-dashscope-api-key
PLANTNET_API_KEY=your-plantnet-api-key
QWEATHER_API_KEY=your-qweather-api-key
```

完整可选项见 `backend/.env.example`（含 VL 模型、TTS、和风 Host 等）。

**获取 API 密钥：**
- 通义千问 / DashScope: https://dashscope.console.aliyun.com/
- PlantNet: https://my.plantnet.org/
- 和风天气: https://dev.qweather.com/

### 4. 启动服务

#### 启动后端
```bash
cd backend
python main.py
```
后端服务将运行在 http://localhost:8000

#### 启动前端
```bash
cd frontend
npm run dev
```
前端服务将运行在 http://localhost:5173

### 5. 访问应用

打开浏览器访问 http://localhost:5173

## 项目结构

```
PlantPulse/
├── frontend/                # 前端项目
│   ├── src/
│   │   ├── App.vue         # 主应用组件
│   │   ├── main.js         # 入口文件
│   │   └── style.css       # 样式文件
│   ├── index.html
│   └── package.json
│
├── backend/                 # 后端项目
│   ├── routers/            # API路由
│   │   ├── chat.py         # 对话接口
│   │   ├── memory.py       # 记忆接口
│   │   └── plant.py        # 植物识别接口
│   ├── services/           # 业务服务
│   │   ├── llm_service.py  # LLM服务
│   │   ├── memory_service.py # 记忆服务
│   │   └── plantnet_service.py # 植物识别服务
│   ├── models/             # 数据模型
│   ├── data/               # 数据存储
│   ├── main.py             # 主程序
│   └── requirements.txt    # 依赖列表
│
└── README.md
```

## API文档

启动后端服务后,访问以下地址查看API文档:

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 开发进度

### 第一周 ✅
- [x] 项目环境搭建
- [x] 前后端框架搭建
- [x] 设备身份管理
- [x] 基础对话功能
- [x] 长期记忆存储

### 第二周 ✅
- [x] PlantNet API集成
- [x] 图像上传功能
- [x] 植物品种识别
- [x] 识别结果确认

### 待完成功能
- [ ] 养护建议优化
- [ ] 症状诊断功能
- [ ] 智能养护提醒
- [ ] 语音交互功能
- [ ] 养护日历
- [ ] 养护报告

## 使用说明

### 植物识别
1. 点击"拍照识别"按钮
2. 上传植物图片
3. 系统自动识别并显示养护建议

### 对话咨询
- 输入问题,如"我的绿萝叶子发黄了怎么办?"
- 系统会分析问题并提供解决方案

### 养护记录
- 对话中提及养护操作,如"我今天给绿萝浇水了"
- 系统会自动记录并设置下次提醒

## 注意事项

1. **API 密钥**：复制 `backend/.env.example` 为 `.env` 后填入 Key；`.env` 与 `plantpulse.db` 已在 `.gitignore` 中，请勿提交
2. **本地数据**：首次运行会自动创建 `backend/data/plantpulse.db` 与 `backend/data/memory/device_*/`，属于本地用户数据
3. **Fork 使用**：克隆仓库后需自行申请 DashScope、PlantNet、和风天气 API Key

## 开源与安全

- 本仓库**不包含**任何 API Key 或用户数据库
- 若你曾在旧版本代码中硬编码过 Key，请在对应云平台**禁用并轮换**密钥
- 提交 PR 前请确认未包含 `.env`、`*.db`、个人记忆目录

## 贡献指南

欢迎提交Issue和Pull Request!

## 许可证

MIT License

## 联系方式

如有问题,请提交Issue或联系开发者。
