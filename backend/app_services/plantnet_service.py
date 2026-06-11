import aiohttp
import base64
import certifi
import ssl
from datetime import datetime
from typing import Dict, Any, Optional, List
import os
import re
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from config import NAME_CACHE_DIR, PLANT_DB_DIR
from app_services.name_localization_service import NameLocalizationService

class PlantNetService:
    def __init__(self):
        # PlantNet API配置
        self.api_key = os.getenv("PLANTNET_API_KEY", "")
        self.api_url = "https://my-api.plantnet.org/v2/identify/all"
        
        # 植物养护知识库(简化版)
        self.plant_care_db = {
            "绿萝": {
                "name": "绿萝",
                "species": "Epipremnum aureum",
                "careTips": """
<strong>绿萝养护指南:</strong><br>
• <strong>浇水:</strong> 保持土壤湿润,但不要积水。夏季2-3天浇一次,冬季5-7天浇一次<br>
• <strong>光照:</strong> 喜欢散射光,避免阳光直射。适合放在室内明亮处<br>
• <strong>施肥:</strong> 每月施一次薄肥,以氮肥为主<br>
• <strong>温度:</strong> 适宜温度15-25℃,不耐寒,冬季注意保暖<br>
• <strong>换盆:</strong> 每年春季换盆一次
""",
                "waterFrequency": 3,  # 天
                "fertilizeFrequency": 30,  # 天
                "lightRequirement": "散射光",
                "temperatureRange": "15-25℃"
            },
            "吊兰": {
                "name": "吊兰",
                "species": "Chlorophytum comosum",
                "careTips": """
<strong>吊兰养护指南:</strong><br>
• <strong>浇水:</strong> 喜湿润环境,保持土壤微湿。夏季每天浇水,冬季减少<br>
• <strong>光照:</strong> 喜半阴环境,避免强光直射<br>
• <strong>施肥:</strong> 生长季每月施肥1-2次<br>
• <strong>温度:</strong> 适宜温度15-25℃,冬季不低于5℃<br>
• <strong>换盆:</strong> 每年春季换盆
""",
                "waterFrequency": 2,
                "fertilizeFrequency": 30,
                "lightRequirement": "半阴",
                "temperatureRange": "15-25℃"
            },
            "多肉植物": {
                "name": "多肉植物",
                "species": "Succulent",
                "careTips": """
<strong>多肉植物养护指南:</strong><br>
• <strong>浇水:</strong> 宁干勿湿,土干透再浇水。夏季休眠期减少浇水<br>
• <strong>光照:</strong> 喜充足阳光,但夏季需遮阴<br>
• <strong>施肥:</strong> 生长季每月施薄肥一次<br>
• <strong>温度:</strong> 适宜温度15-28℃,冬季保持5℃以上<br>
• <strong>换盆:</strong> 每年春季换盆
""",
                "waterFrequency": 7,
                "fertilizeFrequency": 30,
                "lightRequirement": "充足阳光",
                "temperatureRange": "15-28℃"
            }
        }
        self.name_localization_service = NameLocalizationService(name_cache_dir=NAME_CACHE_DIR, plant_db_dir=PLANT_DB_DIR)
    
    # 科 → 一级分类映射
    FAMILY_CATEGORY_MAP = {
        "araceae": "天南星科",
        "orchidaceae": "兰花/蕨类",
        "cactaceae": "多肉/块根",
        "crassulaceae": "多肉/块根",
        "euphorbiaceae": "多肉/块根",
        "asphodelaceae": "多肉/块根",
        "aizoaceae": "多肉/块根",
        "apocynaceae": "多肉/块根",
        "didiereaceae": "多肉/块根",
        "agavaceae": "多肉/块根",
        "droseraceae": "食虫植物",
        "nepenthaceae": "食虫植物",
        "sarraceniaceae": "食虫植物",
        "lentibulariaceae": "食虫植物",
        "dioncophyllaceae": "食虫植物",
        "begoniaceae": "秋海棠",
        "gesneriaceae": "非洲堇/苦苣苔",
        "bromeliaceae": "微景观/雨林缸",
        "polypodiaceae": "兰花/蕨类",
        "dryopteridaceae": "兰花/蕨类",
        "pteridaceae": "兰花/蕨类",
        "lycopodiaceae": "兰花/蕨类",
        "selaginellaceae": "微景观/雨林缸",
        "marantaceae": "天南星科",
        "alismataceae": "天南星科",
    }

    # 属 → 二级分类映射 (部分常见属)
    GENUS_CATEGORY2_MAP = {
        "epipremnum": "蔓绿绒",
        "philodendron": "蔓绿绒",
        "monstera": "龟背竹",
        "anthurium": "花烛",
        "alocasia": "海芋",
        "spathiphyllum": "其他天南星",
        "zamioculcas": "其他天南星",
        "dieffenbachia": "其他天南星",
        "syngonium": "蔓绿绒",
        "caladium": "其他天南星",
        "aglaonema": "其他天南星",
        "phalaenopsis": "蝴蝶兰",
        "dendrobium": "石斛",
        "oncidium": "其他兰花",
        "cymbidium": "其他兰花",
        "paphiopedilum": "其他兰花",
        "vanda": "其他兰花",
        "nephrolepis": "蕨类",
        "adiantum": "蕨类",
        "platycerium": "蕨类",
        "asplenium": "蕨类",
        "pteris": "蕨类",
        "echeveria": "景天",
        "sedum": "景天",
        "crassula": "景天",
        "haworthia": "十二卷",
        "aloe": "十二卷",
        "gasteria": "十二卷",
        "mammillaria": "仙人掌",
        "gymnocalycium": "仙人掌",
        "opuntia": "仙人掌",
        "echinocactus": "仙人掌",
        "adenium": "块根",
        "pachypodium": "块根",
        "dioscorea": "块根",
        "nepenthes": "猪笼草",
        "drosera": "茅膏菜",
        "dionaea": "捕蝇草",
        "sarracenia": "瓶子草",
        "utricularia": "狸藻",
        "pinguicula": "狸藻",
        "begonia": "秋海棠",
        "saintpaulia": "非洲堇",
        "streptocarpus": "非洲堇",
        "sinningia": "苦苣苔",
        "aeschynanthus": "苦苣苔",
        "columnea": "苦苣苔",
        "tillandsia": "雨林缸",
        "neoregelia": "雨林缸",
        "cryptanthus": "雨林缸",
    }

    def _suggest_category(self, family: str, genus: str) -> tuple:
        """根据科属建议分类"""
        cat1 = ""
        cat2 = ""
        family_lower = (family or "").strip().lower()
        genus_lower = (genus or "").strip().lower()

        if family_lower in self.FAMILY_CATEGORY_MAP:
            cat1 = self.FAMILY_CATEGORY_MAP[family_lower]
        if genus_lower in self.GENUS_CATEGORY2_MAP:
            cat2 = self.GENUS_CATEGORY2_MAP[genus_lower]

        return cat1, cat2

    def _generate_default_tasks(self, care_info: Dict[str, Any]) -> list:
        """根据养护信息生成默认任务列表"""
        tasks = []
        now_iso = datetime.now().strftime('%Y-%m-%dT%H:%M')
        if care_info.get("waterFrequency"):
            tasks.append({
                "type": "water",
                "frequency": f"{care_info['waterFrequency']}天",
                "nextTime": now_iso,
            })
        if care_info.get("fertilizeFrequency"):
            tasks.append({
                "type": "fertilize",
                "frequency": f"{care_info['fertilizeFrequency']}天",
                "nextTime": now_iso,
            })
        return tasks

    async def identify_plant(self, image_base64: str) -> Optional[Dict[str, Any]]:
        """识别植物品种"""
        if not self.api_key.strip():
            raise ValueError("未配置有效的PlantNet API Key,已禁用演示模式回退。")
        return await self._call_plantnet_api(image_base64)
    
    async def _call_plantnet_api(self, image_base64: str) -> Optional[Dict[str, Any]]:
        """调用PlantNet API"""
        try:
            # 解析data URL并校验格式(PlantNet仅支持jpeg/png)
            mime_type = "image/jpeg"
            file_ext = "jpg"
            payload = image_base64
            if image_base64.startswith("data:"):
                match = re.match(r"^data:(image\/[a-zA-Z0-9.+-]+);base64,(.+)$", image_base64, re.DOTALL)
                if not match:
                    raise ValueError("图片数据格式错误，请上传JPEG或PNG图片。")
                mime_type = match.group(1).lower()
                payload = match.group(2)
                if mime_type == "image/jpeg":
                    file_ext = "jpg"
                elif mime_type == "image/png":
                    file_ext = "png"
                else:
                    raise ValueError(f"不支持的图片格式: {mime_type}。PlantNet仅支持JPEG或PNG。")

            # 解码base64图片
            image_data = base64.b64decode(payload)
            
            print(f"[PlantNet] 正在调用API识别植物...")
            print(f"[PlantNet] API URL: {self.api_url}")
            
            ssl_context = ssl.create_default_context(cafile=certifi.where())
            connector = aiohttp.TCPConnector(ssl=ssl_context)
            async with aiohttp.ClientSession(connector=connector) as session:
                form = aiohttp.FormData()
                form.add_field('images', image_data, filename=f'plant.{file_ext}', content_type=mime_type)
                
                params = {'api-key': self.api_key}
                
                async with session.post(self.api_url, data=form, params=params) as response:
                    print(f"[PlantNet] API响应状态: {response.status}")
                    
                    if response.status == 200:
                        result = await response.json()
                        print(f"[PlantNet] API返回结果: {result}")
                        parsed = self._parse_plantnet_result(result)
                        if parsed:
                            await self._localize_plant_name(parsed)
                            # 补充分类建议 (优先用本地DB的科属，PlantNet的作为降级)
                            family_for_cat = parsed.get("familyFromDB") or parsed.get("family", "")
                            genus_for_cat = parsed.get("genusFromDB") or parsed.get("genus", "")
                            cat1, cat2 = self._suggest_category(family_for_cat, genus_for_cat)
                            parsed["suggestedCategory1"] = cat1
                            parsed["suggestedCategory2"] = cat2
                            # 补充养护信息
                            care_info = self.get_care_info(parsed["name"])
                            if care_info:
                                parsed["careInfo"] = care_info.get("careTips", "")
                                parsed["waterFrequency"] = care_info.get("waterFrequency")
                                parsed["fertilizeFrequency"] = care_info.get("fertilizeFrequency")
                                parsed["lightRequirement"] = care_info.get("lightRequirement", "")
                                parsed["temperatureRange"] = care_info.get("temperatureRange", "")
                                parsed["suggestedTasks"] = self._generate_default_tasks(care_info)
                            print(f"[PlantNet] 识别成功: {parsed['name']} (置信度: {parsed['confidence']}%)")
                            return parsed
                        raise RuntimeError("[PlantNet-v2] PlantNet返回成功但无有效识别结果。")
                    else:
                        error_text = await response.text()
                        print(f"[PlantNet] API错误: {response.status}")
                        print(f"[PlantNet] 错误详情: {error_text}")
                        raise RuntimeError(f"[PlantNet-v2] PlantNet API调用失败({response.status}): {error_text}")
        except Exception as e:
            print(f"[PlantNet] 调用异常: {e}")
            raise RuntimeError(f"[PlantNet-v2] PlantNet请求异常: {e}")

    async def _localize_plant_name(self, parsed: Dict[str, Any]):
        """将英文植物名自动中文化，并补充科属分类信息"""
        common_name = parsed.get("name")
        scientific_name = parsed.get("scientificName")
        
        # 通过本地数据库获取完整信息（中文名 + 科属 + 分布）
        full_info = await self.name_localization_service.get_plant_full_info(common_name, scientific_name)
        
        cn_name = full_info.get("chineseName")
        if cn_name:
            # 同时保留原始英文名，避免丢失可检索信息
            parsed["name"] = f"{cn_name}（{common_name}）"
            parsed["chineseName"] = cn_name
        
        # 补充科属分类信息（本地数据库优先，PlantNet返回的作为降级）
        if full_info.get("family") and not parsed.get("familyFromDB"):
            parsed["familyFromDB"] = full_info["family"]
        if full_info.get("genusC"):
            parsed["genusC"] = full_info["genusC"]
        if full_info.get("genus"):
            parsed["genusFromDB"] = full_info["genus"]
        if full_info.get("distribution"):
            parsed["distribution"] = full_info["distribution"]
        if full_info.get("commonNames"):
            parsed["commonNames"] = full_info["commonNames"]
        parsed["nameSource"] = full_info.get("source", "unknown")
    
    def _parse_plantnet_result(self, result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """解析PlantNet API结果"""
        if not result.get('results'):
            return None
        
        best_match = result['results'][0]
        species = best_match['species']
        
        raw_name = species.get('commonNames', ['未知植物'])[0] if species.get('commonNames') else species.get('scientificName', '未知植物')
        # 使用不带作者的学名（PlantNet返回的 scientificNameWithoutAuthor 更适合查表）
        scientific_name = species.get('scientificNameWithoutAuthor') or species.get('scientificName', '')

        return {
            "name": raw_name,
            "scientificName": scientific_name,
            "family": species.get('family', {}).get('scientificName'),
            "genus": species.get('genus', {}).get('scientificName'),
            "confidence": round(best_match.get('score', 0) * 100, 2),
            "images": species.get('images', [])
        }
    
    def get_care_info(self, plant_name: str) -> Optional[Dict[str, Any]]:
        """获取植物养护信息"""
        # 先尝试精确匹配
        if plant_name in self.plant_care_db:
            return self.plant_care_db[plant_name]
        
        # 模糊匹配
        for name, info in self.plant_care_db.items():
            if plant_name in name or name in plant_name:
                return info
        
        # 返回通用养护建议
        return {
            "name": plant_name,
            "careTips": f"""
<strong>{plant_name}养护建议:</strong><br>
• 保持适当浇水,避免积水<br>
• 提供适宜的光照条件<br>
• 定期施肥补充营养<br>
• 注意温度和湿度控制<br>
• 定期检查病虫害
""",
            "waterFrequency": 3,
            "fertilizeFrequency": 30
        }
