import json
import os
import re
import asyncio
from typing import Dict, Optional, Any

from langchain_openai import ChatOpenAI

try:
    from langchain_core.messages import HumanMessage, SystemMessage
except ImportError:
    from langchain.schema import HumanMessage, SystemMessage


class NameLocalizationService:
    """植物名称中文化服务: 本地数据库查表(优先) + LLM翻译(降级) + 缓存"""

    def __init__(self, name_cache_dir: str = None, plant_db_dir: str = None):
        self.data_dir = name_cache_dir or "data/name_cache"
        self.cache_file = os.path.join(self.data_dir, "plant_names.json")
        self.cache: Dict[str, str] = {}
        self.lock = asyncio.Lock()

        self._plant_db_dir = plant_db_dir or "data/plant_db"

        self.plant_lookup: Dict[str, Dict[str, Any]] = {}   # canonical_name(lower) -> info
        self.chinese_index: Dict[str, str] = {}             # 中文种名 -> canonical_name(lower)
        self.common_index: Dict[str, str] = {}              # 中文俗名 -> canonical_name(lower)
        self._load_plant_db()

        # ==================== LLM 降级 ====================
        self.api_key = os.getenv("DASHSCOPE_API_KEY", "").strip()
        self.enabled = bool(self.api_key and self.api_key != "your-api-key-here")

        self.llm = None
        if self.enabled:
            try:
                self.llm = ChatOpenAI(
                    model=os.getenv("DASHSCOPE_MODEL", "qwen3.7-plus"),
                    openai_api_key=self.api_key,
                    openai_api_base="https://dashscope.aliyuncs.com/compatible-mode/v1",
                    temperature=0,
                )
                print(f"[NameLocalization] LLM初始化成功，模型: {os.getenv('DASHSCOPE_MODEL', 'qwen3.7-plus')}")
            except Exception as e:
                print(f"[NameLocalization] LLM初始化失败: {e}")

        self._load_cache()

    def _load_plant_db(self):
        """加载本地植物数据库（从中国植物物种名录2025导出）"""
        lookup_file = os.path.join(self._plant_db_dir, "plant_lookup.json")
        chinese_file = os.path.join(self._plant_db_dir, "chinese_name_index.json")
        common_file = os.path.join(self._plant_db_dir, "common_name_index.json")

        try:
            if os.path.exists(lookup_file):
                with open(lookup_file, "r", encoding="utf-8") as f:
                    self.plant_lookup = json.load(f)
                print(f"[PlantDB] 加载 plant_lookup.json: {len(self.plant_lookup)} 条")
            else:
                print(f"[PlantDB] 未找到 {lookup_file}，跳过本地查表")

            if os.path.exists(chinese_file):
                with open(chinese_file, "r", encoding="utf-8") as f:
                    self.chinese_index = json.load(f)
                print(f"[PlantDB] 加载 chinese_name_index.json: {len(self.chinese_index)} 条")

            if os.path.exists(common_file):
                with open(common_file, "r", encoding="utf-8") as f:
                    self.common_index = json.load(f)
                print(f"[PlantDB] 加载 common_name_index.json: {len(self.common_index)} 条")
        except Exception as e:
            print(f"[PlantDB] 加载失败: {e}")

    def _load_cache(self):
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)
        if os.path.exists(self.cache_file):
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    self.cache = json.load(f)
            except Exception:
                self.cache = {}

    async def _save_cache(self):
        async with self.lock:
            with open(self.cache_file, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, ensure_ascii=False, indent=2)

    @staticmethod
    def _normalize(name: str) -> str:
        return (name or "").strip().lower()

    # ==================== 本地数据库查表 ====================

    def lookup_by_scientific_name(self, scientific_name: str) -> Optional[Dict[str, Any]]:
        """通过学名在本地数据库中查找植物信息"""
        key = self._normalize(scientific_name)
        return self.plant_lookup.get(key)

    def lookup_by_chinese_name(self, chinese_name: str) -> Optional[Dict[str, Any]]:
        """通过中文名在本地数据库中查找植物信息"""
        name = (chinese_name or "").strip()
        # 先查中文种名索引
        canonical_key = self.chinese_index.get(name)
        if canonical_key:
            return self.plant_lookup.get(canonical_key)
        # 再查俗名索引
        canonical_key = self.common_index.get(name)
        if canonical_key:
            return self.plant_lookup.get(canonical_key)
        return None

    def get_plant_detail(self, common_name: Optional[str], scientific_name: Optional[str]) -> Optional[Dict[str, Any]]:
        """
        获取植物完整信息（中文名 + 科属分类 + 分布）
        优先按学名查，再按俗名查
        """
        # 1. 按学名查
        if scientific_name:
            result = self.lookup_by_scientific_name(scientific_name)
            if result:
                return result

        # 2. 按俗名/中文名查
        if common_name:
            result = self.lookup_by_chinese_name(common_name)
            if result:
                return result

        # 3. 学名的属名部分模糊匹配
        if scientific_name:
            sci_key = self._normalize(scientific_name)
            # 尝试匹配属名 (第一个词)
            genus_part = sci_key.split()[0] if sci_key.split() else ""
            if genus_part:
                for key, info in self.plant_lookup.items():
                    if key.startswith(genus_part + " "):
                        return info

        return None

    # ==================== 获取中文名（主接口） ====================

    async def get_chinese_name(self, common_name: Optional[str], scientific_name: Optional[str]) -> Optional[str]:
        """
        获取植物中文名
        查找优先级：本地数据库 > LLM缓存 > LLM翻译
        """
        common_key = self._normalize(common_name or "")
        scientific_key = self._normalize(scientific_name or "")

        # 1. 优先：本地数据库查表（零成本）
        detail = self.get_plant_detail(common_name, scientific_name)
        if detail and detail.get("speciesC"):
            return detail["speciesC"]

        # 2. 其次：LLM缓存
        if scientific_key and scientific_key in self.cache:
            return self.cache[scientific_key]
        if common_key and common_key in self.cache:
            return self.cache[common_key]

        # 3. 最后：LLM翻译（降级）
        if not self.llm:
            return None

        source_name = scientific_name or common_name
        if not source_name:
            return None

        prompt = (
            "请把下面植物名称翻译成简体中文，只返回中文名称，不要解释，不要标点，不要英文。\n"
            f"植物名称: {source_name}"
        )
        try:
            response = await self.llm.ainvoke(
                [
                    SystemMessage(content="你是植物名称标准化助手。"),
                    HumanMessage(content=prompt),
                ]
            )
            translated = (response.content or "").strip().replace('"', "").replace("'", "")
            if not translated:
                print(f"[NameLocalization] LLM翻译返回空: {source_name}")
                return None
            if translated in {"未知", "未知植物", "不确定"}:
                print(f"[NameLocalization] LLM翻译返回无效值: {translated}")
                return None
            # 清理括号内的英文后再校验
            cleaned = re.sub(r'\([^)]*[a-zA-Z][^)]*\)', '', translated)
            cleaned = re.sub(r'（[^）]*[a-zA-Z][^）]*）', '', cleaned)
            # 如果清理后结果仍主要是英文，视为翻译失败
            if any("a" <= ch.lower() <= "z" for ch in cleaned):
                print(f"[NameLocalization] LLM翻译含英文，被拒: {translated} -> cleaned: {cleaned}")
                return None

            print(f"[NameLocalization] LLM翻译成功: {source_name} -> {translated}")
            if scientific_key:
                self.cache[scientific_key] = translated
            if common_key:
                self.cache[common_key] = translated
            await self._save_cache()
            return translated
        except Exception as e:
            print(f"[NameLocalization] LLM翻译异常: {source_name}, 错误: {e}")
            return None

    async def get_plant_full_info(self, common_name: Optional[str], scientific_name: Optional[str]) -> Dict[str, Any]:
        """
        获取植物完整信息（中文名 + 科属 + 分布）
        本地数据库查不到的字段，用 LLM 补充中文名
        """
        detail = self.get_plant_detail(common_name, scientific_name)

        result: Dict[str, Any] = {}

        if detail:
            result["chineseName"] = detail.get("speciesC", "")
            result["genus"] = detail.get("genus", "")
            result["genusC"] = detail.get("genusC", "")
            result["family"] = detail.get("family", "")
            result["phylum"] = detail.get("phylum", "")
            result["class_"] = detail.get("class", "")
            result["distribution"] = detail.get("distribution", "")
            result["commonNames"] = detail.get("commonNames", [])
            result["source"] = "local_db"
        else:
            # 本地数据库查不到，用 LLM 翻译中文名
            chinese_name = await self.get_chinese_name(common_name, scientific_name)
            result["chineseName"] = chinese_name or ""
            result["source"] = "llm" if chinese_name else "not_found"

        return result
