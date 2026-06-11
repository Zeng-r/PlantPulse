import json
from app_services.intent_service import IntentService

async def test_intent_service():
    intent_service = IntentService()
    
    # 测试消息，包含特殊字符
    message = "绿萝什么时候浇水"
    plant_info = {"name": "绿萝", "confidence": 95.5, "careTips": "绿萝喜欢湿润的环境，需要定期浇水"}
    
    try:
        # 构建提示词
        prompt = intent_service._build_intent_prompt(message, plant_info, [])
        print("提示词构建成功:")
        print(prompt)
        print("\n测试通过！")
    except Exception as e:
        print(f"错误: {e}")
        import traceback
        traceback.print_exc()

# 运行测试
import asyncio
asyncio.run(test_intent_service())
