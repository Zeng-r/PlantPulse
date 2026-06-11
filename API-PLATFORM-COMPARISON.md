# 百炼平台 vs DashScope 平台对比

## 📊 平台对比

### 1. DashScope平台 (推荐)

**网址**: https://dashscope.console.aliyun.com/

**特点:**
- ✅ 专门用于通义千问API
- ✅ 免费额度明确: 100万tokens/月
- ✅ 价格便宜
- ✅ 文档清晰
- ✅ 适合个人开发者

**API地址:**
```
https://dashscope.aliyuncs.com/compatible-mode/v1
```

**免费额度:**
- qwen-turbo: 100万tokens/月
- qwen-plus: 100万tokens/月
- qwen3.7-plus: 100万tokens/月

---

### 2. 百炼平台 (您当前看到的)

**网址**: https://bailian.console.aliyun.com/

**特点:**
- ✅ 提供多种模型服务
- ✅ 支持模型训练和调优
- ✅ 企业级功能
- ⚠️ 免费额度需查看具体套餐
- ⚠️ 计费方式可能不同

**API地址:**
```
https://bailian.console.aliyun.com/v1
```

**免费额度:**
- 需要查看您的套餐详情
- 可能在"账单"或"用量统计"中查看

---

## 🔧 如何使用百炼API Key?

如果您想使用百炼平台的API Key,需要修改项目配置:

### 步骤1: 修改API地址

编辑 `backend/services/llm_service.py`:

```python
# 原配置 (DashScope)
self.base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"

# 改为百炼平台
self.base_url = "https://bailian.console.aliyun.com/v1"
```

### 步骤2: 配置API Key

编辑 `backend/.env`:

```env
# 使用百炼平台的API Key
DASHSCOPE_API_KEY=your-dashscope-api-key  # 您的百炼/DashScope API Key
```

### 步骤3: 重启服务

```bash
cd backend
python main.py
```

---

## 💡 推荐方案

### 方案一: 使用DashScope (推荐)

**优点:**
- 免费额度明确
- 价格便宜
- 文档完善

**步骤:**
1. 访问 https://dashscope.console.aliyun.com/
2. 开通服务
3. 创建API Key
4. 配置到项目

---

### 方案二: 使用百炼平台

**优点:**
- 您已有API Key
- 支持更多模型
- 企业级功能

**步骤:**
1. 查看您的免费额度
2. 修改API地址配置
3. 使用您的API Key

---

## 🎯 如何查看百炼平台的免费额度?

1. 登录百炼控制台
2. 点击右上角的"账单"或"费用中心"
3. 查看"用量统计"或"资源包"
4. 确认免费额度

---

## 📝 总结

**当前项目配置:**
- 模型: qwen-turbo ✅
- 平台: DashScope (默认)
- API地址: dashscope.aliyuncs.com

**您可以选择:**
1. 继续使用DashScope (推荐,免费额度明确)
2. 改用百炼平台 (使用您已有的API Key)

**建议:**
- 如果您不确定百炼的免费额度,建议使用DashScope
- DashScope的100万tokens/月足够个人使用
