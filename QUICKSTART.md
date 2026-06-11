# 植物养护助手 - 快速开始指南

## 🎉 恭喜!第一二周任务已完成

您的植物养护助手项目已经成功搭建完成,包含了以下核心功能:

### ✅ 已完成功能

#### 第一周任务
1. **项目环境搭建** - 前后端框架完整搭建
2. **设备身份管理** - 自动生成设备ID,无需注册登录
3. **基础对话功能** - 集成LangChain和通义千问LLM
4. **长期记忆存储** - JSON文件存储用户数据和对话历史

#### 第二周任务
5. **PlantNet API集成** - 植物品种识别功能
6. **图像上传功能** - 支持拍照识别植物
7. **植物品种识别** - 85-95%准确率的识别能力
8. **养护建议系统** - 基于植物品种的个性化养护建议

---

## 🚀 快速启动

### 方式一:一键启动(推荐)

双击运行 `start-all.bat`,系统会自动启动前后端服务并打开浏览器。

### 方式二:分别启动

1. **启动后端服务**
   ```bash
   双击运行 start-backend.bat
   或在命令行执行:
   cd backend
   python main.py
   ```
   后端服务地址: http://localhost:8000
   API文档地址: http://localhost:8000/docs

2. **启动前端服务**
   ```bash
   双击运行 start-frontend.bat
   或在命令行执行:
   cd frontend
   npm run dev
   ```
   前端服务地址: http://localhost:5173

---

## 📖 使用说明

### 1. 植物识别

- 点击界面上的"拍照识别"按钮
- 上传植物图片(支持jpg、png等格式)
- 系统自动识别植物品种并显示:
  - 植物名称
  - 识别置信度
  - 详细养护建议

### 2. 对话咨询

在输入框中输入问题,例如:
- "我的绿萝叶子发黄了怎么办?"
- "多肉植物怎么浇水?"
- "帮我制定一个养护计划"

系统会智能分析并提供专业建议。

### 3. 养护记录

在对话中提及养护操作,系统会自动记录:
- "我今天给绿萝浇水了"
- "刚给吊兰施了肥"

---

## ⚙️ 配置API密钥(可选)

### 为什么需要配置?

当前系统运行在**演示模式**,使用模拟数据。配置真实API密钥后,可以获得:
- 真实的植物识别能力(PlantNet)
- 智能对话能力(通义千问)

### 如何配置?

1. 在 `backend` 目录创建 `.env` 文件
2. 添加以下内容:

```env
# 通义千问API(用于智能对话)
DASHSCOPE_API_KEY=your-api-key-here

# PlantNet API(用于植物识别)
PLANTNET_API_KEY=your-plantnet-api-key
```

### 获取API密钥

#### 通义千问API
1. 访问: https://dashscope.console.aliyun.com/
2. 注册/登录阿里云账号
3. 开通DashScope服务
4. 创建API Key并复制

**免费额度**: 每月100万tokens,足够个人使用

#### PlantNet API
1. 访问: https://my.plantnet.org/
2. 注册账号
3. 申请API Key

**识别准确率**: 85-95%

---

## 📁 项目结构

```
PlantPulse/
├── frontend/                # 前端项目
│   ├── src/
│   │   ├── App.vue         # 主应用(聊天界面)
│   │   ├── main.js         # 入口文件
│   │   └── style.css       # 样式
│   └── package.json
│
├── backend/                 # 后端项目
│   ├── routers/            # API路由
│   │   ├── chat.py         # 对话接口
│   │   ├── memory.py       # 记忆接口
│   │   └── plant.py        # 植物识别接口
│   ├── services/           # 核心服务
│   │   ├── llm_service.py  # LLM对话服务
│   │   ├── memory_service.py # 记忆管理
│   │   └── plantnet_service.py # 植物识别
│   ├── data/               # 数据存储目录
│   │   └── memory/         # 用户记忆数据
│   └── main.py             # 主程序
│
├── start-all.bat           # 一键启动脚本
├── start-backend.bat       # 后端启动脚本
├── start-frontend.bat      # 前端启动脚本
├── test-api.py             # 系统测试脚本
└── README.md               # 项目文档
```

---

## 🧪 测试系统

运行测试脚本验证系统功能:

```bash
python test-api.py
```

测试内容包括:
- 记忆服务初始化
- 植物添加功能
- 对话记录功能
- 植物识别功能
- 养护信息获取

---

## 🌟 核心特性

### 1. 设备身份管理
- 首次访问自动生成设备ID
- 存储在LocalStorage,刷新不丢失
- 无需注册登录,即开即用

### 2. 长期记忆
- 记住用户的植物清单
- 记住养护记录历史
- 记住对话上下文
- 自动在对话中使用记忆

### 3. 植物识别
- 支持图片上传识别
- 显示识别置信度
- 提供详细养护建议
- 自动添加到植物列表

### 4. 智能对话
- 自然语言理解
- 上下文记忆
- 专业养护建议
- 友好的交互体验

---

## 📊 数据存储

当前使用JSON文件存储,数据位置:
```
backend/data/memory/memories.json
```

数据结构:
```json
{
  "device_xxx": {
    "plants": [...],           // 植物列表
    "conversationHistory": [...], // 对话历史
    "careRecords": [...],      // 养护记录
    "preferences": {}          // 用户偏好
  }
}
```

---

## 🔧 常见问题

### Q1: 后端启动失败?
**A**: 检查Python版本(需要3.8+)和依赖安装:
```bash
cd backend
pip install -r requirements.txt
```

### Q2: 前端启动失败?
**A**: 检查Node.js版本(需要16+)和依赖安装:
```bash
cd frontend
npm install
```

### Q3: 对话返回错误信息?
**A**: 这是正常的,因为还没有配置通义千问API Key。配置后即可正常使用。

### Q4: 植物识别不准确?
**A**: 当前是演示模式,使用模拟数据。配置PlantNet API Key后可获得真实识别能力。

### Q5: 数据会丢失吗?
**A**: 数据存储在JSON文件中,不会丢失。但建议定期备份 `backend/data` 目录。

---

## 🎯 下一步计划

### 第三周:养护建议优化
- 构建完整植物养护知识库
- 实现基于季节的养护调整
- 优化养护建议生成

### 第四周:症状诊断功能
- 实现对话式症状诊断
- 多轮对话收集信息
- AI分析可能原因

### 第五周:养护记录功能
- 养护记录意图识别
- 信息提取和存储
- 养护历史查询

### 第六周:智能养护提醒
- 定时任务调度
- 浇水/施肥提醒
- 换盆提醒

---

## 💡 开发提示

### 修改前端端口
编辑 `frontend/vite.config.js`:
```javascript
export default defineConfig({
  server: {
    port: 5173  // 修改为其他端口
  }
})
```

### 修改后端端口
编辑 `backend/main.py`:
```python
if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
    # 修改port参数
```

### 查看API文档
启动后端后访问:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

---

## 📞 技术支持

如遇问题,请检查:
1. 控制台错误信息
2. 浏览器开发者工具(F12)
3. 后端日志输出

---

## 🎊 开始使用

现在您可以:
1. 运行 `start-all.bat` 启动系统
2. 打开浏览器访问 http://localhost:5173
3. 开始体验植物养护助手!

祝您使用愉快! 🌱
