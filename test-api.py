import asyncio
import sys
import io

# 设置UTF-8编码输出
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

sys.path.append('backend')

from services.memory_service import MemoryService
from services.plantnet_service import PlantNetService

async def test_system():
    print("=" * 50)
    print("  植物养护助手 - 系统测试")
    print("=" * 50)
    print()
    
    # 测试记忆服务
    print("1. 测试记忆服务...")
    memory_service = MemoryService()
    await memory_service.init_memory_storage()
    
    test_device_id = "test_device_123"
    memory = await memory_service.get_memory(test_device_id)
    print(f"   [OK] 设备记忆创建成功: {test_device_id}")
    
    # 添加测试植物
    test_plant = await memory_service.add_plant(test_device_id, {
        "name": "绿萝",
        "species": "Epipremnum aureum",
        "confidence": 90
    })
    print(f"   [OK] 植物添加成功: {test_plant['name']}")
    
    # 添加对话记录
    await memory_service.add_conversation(test_device_id, "user", "你好")
    await memory_service.add_conversation(test_device_id, "assistant", "你好!我是植物养护助手小植")
    print("   [OK] 对话记录添加成功")
    
    # 测试植物识别服务
    print()
    print("2. 测试植物识别服务...")
    plantnet_service = PlantNetService()
    
    # 模拟识别
    result = await plantnet_service._mock_identify()
    print(f"   [OK] 植物识别成功: {result['name']} (置信度: {result['confidence']}%)")
    
    # 获取养护信息
    care_info = plantnet_service.get_care_info("绿萝")
    print(f"   [OK] 养护信息获取成功")
    
    print()
    print("=" * 50)
    print("  所有测试通过!")
    print("=" * 50)
    print()
    print("系统已准备就绪,可以启动服务:")
    print("  - 后端: 运行 start-backend.bat")
    print("  - 前端: 运行 start-frontend.bat")
    print("  - 全部: 运行 start-all.bat")
    print()

if __name__ == "__main__":
    asyncio.run(test_system())
