"""
和风天气服务 - 获取天气和空气质量数据
API文档: https://dev.qweather.com/
"""

import os
import httpx
from typing import Dict, Any, Optional
from datetime import datetime, timedelta


class WeatherService:
    """和风天气服务"""

    def __init__(self):
        self.api_key = os.getenv("QWEATHER_API_KEY", "")
        self.base_host = os.getenv("QWEATHER_API_HOST", "devapi.qweather.com")
        self.timeout = 10.0
        self._geo_cache: Dict[str, Dict[str, Any]] = {}
        self._weather_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_ttl = timedelta(minutes=30)

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def _base_url(self) -> str:
        return f"https://{self.base_host}"

    # ==================== 城市ID映射 ====================

    # 主要城市 LocationID 映射（和风天气标准ID）
    CITY_ID_MAP = {
        "北京": "101010100", "上海": "101020100", "广州": "101280101",
        "深圳": "101280601", "杭州": "101210101", "成都": "101270101",
        "武汉": "101200101", "南京": "101190101", "重庆": "101040100",
        "天津": "101030100", "苏州": "101190401", "西安": "101110101",
        "长沙": "101250101", "沈阳": "101070101", "青岛": "101120201",
        "郑州": "101180101", "大连": "101070201", "东莞": "101281601",
        "宁波": "101210401", "厦门": "101230201", "福州": "101230101",
        "无锡": "101190201", "合肥": "101220101", "昆明": "101290101",
        "哈尔滨": "101050101", "济南": "101120101", "佛山": "101281701",
        "南昌": "101240101", "贵阳": "101260101", "南宁": "101300101",
        "太原": "101100101", "石家庄": "101090101", "兰州": "101160101",
        "银川": "101170101", "西宁": "101150101", "海口": "101310101",
        "呼和浩特": "101080101", "乌鲁木齐": "101130101",
        "拉萨": "101140101", "珠海": "101280701", "中山": "101281801",
        "惠州": "101280301", "江门": "101281401", "汕头": "101281501",
        "肇庆": "101281201", "湛江": "101281001", "茂名": "101281301",
        "扬州": "101190701", "常州": "101190301", "徐州": "101190501",
        "温州": "101210701", "绍兴": "101210501", "嘉兴": "101210301",
        "金华": "101210901", "台州": "101210601", "泉州": "101230501",
        "漳州": "101230601", "烟台": "101120501", "潍坊": "101120601",
        "保定": "101090201", "唐山": "101090301", "秦皇岛": "101090401",
        "洛阳": "101180901", "开封": "101180801", "三亚": "101310201",
    }

    # ==================== GeoAPI ====================

    async def lookup_city(self, city_name: str) -> Optional[Dict[str, Any]]:
        """根据城市名搜索 LocationID"""
        if not self.is_configured:
            return None
        if city_name in self._geo_cache:
            cached = self._geo_cache[city_name]
            if datetime.now() - cached["_time"] < self._cache_ttl:
                return cached
        try:
            url = f"{self._base_url()}/geo/v2/city/lookup"
            params = {"location": city_name, "key": self.api_key, "lang": "zh"}
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, params=params)
                data = resp.json()
            if data.get("code") != "200" or not data.get("location"):
                return None
            loc = data["location"][0]
            result = {
                "id": loc["id"], "name": loc["name"],
                "adm1": loc.get("adm1", ""), "adm2": loc.get("adm2", ""),
                "lat": loc.get("lat", ""), "lon": loc.get("lon", ""),
                "_time": datetime.now(),
            }
            self._geo_cache[city_name] = result
            return result
        except Exception as e:
            print(f"[Weather] GeoAPI failed: {e}")
            return None

    # ==================== Weather API ====================

    async def get_weather_now(self, location_id: str) -> Optional[Dict[str, Any]]:
        """获取实时天气"""
        if not self.is_configured:
            return None
        cache_key = f"weather_{location_id}"
        if cache_key in self._weather_cache:
            cached = self._weather_cache[cache_key]
            if datetime.now() - cached["_time"] < timedelta(minutes=10):
                return cached
        try:
            url = f"{self._base_url()}/v7/weather/now"
            params = {"location": location_id, "key": self.api_key, "lang": "zh"}
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, params=params)
                data = resp.json()
            if data.get("code") != "200":
                return None
            now = data.get("now", {})
            result = {
                "temp": now.get("temp"), "feelsLike": now.get("feelsLike"),
                "text": now.get("text"), "icon": now.get("icon"),
                "windDir": now.get("windDir"), "windScale": now.get("windScale"),
                "windSpeed": now.get("windSpeed"), "humidity": now.get("humidity"),
                "precip": now.get("precip"), "pressure": now.get("pressure"),
                "vis": now.get("vis"), "cloud": now.get("cloud"),
                "updateTime": data.get("updateTime", ""),
                "_time": datetime.now(),
            }
            self._weather_cache[cache_key] = result
            return result
        except Exception as e:
            print(f"[Weather] get_weather_now failed: {e}")
            return None

    # ==================== Air Quality API ====================

    async def get_air_quality(self, location_id: str) -> Optional[Dict[str, Any]]:
        """获取空气质量（尝试多个接口）"""
        if not self.is_configured:
            return None
        # 先尝试 v7 接口
        result = await self._get_air_quality_v7(location_id)
        if result:
            return result
        # 再尝试 station 接口
        try:
            url = f"{self._base_url()}/airquality/v1/station/{location_id}"
            params = {"lang": "zh", "apikey": self.api_key}
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, params=params)
                data = resp.json()
            return self._parse_air_quality(data)
        except Exception as e:
            print(f"[Weather] air quality station failed: {e}")
            return None

    async def _get_air_quality_v7(self, location_id: str) -> Optional[Dict[str, Any]]:
        """v7 空气质量接口"""
        try:
            url = f"{self._base_url()}/v7/air/now"
            params = {"location": location_id, "key": self.api_key, "lang": "zh"}
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(url, params=params)
                data = resp.json()
            if data.get("code") != "200":
                return None
            now = data.get("now", {})
            return {
                "aqi": now.get("aqi"), "category": now.get("category"),
                "primary": now.get("primary"), "pm10": now.get("pm10"),
                "pm2p5": now.get("pm2p5"), "no2": now.get("no2"),
                "so2": now.get("so2"), "co": now.get("co"), "o3": now.get("o3"),
                "source": "v7",
            }
        except Exception as e:
            print(f"[Weather] air v7 failed: {e}")
            return None

    def _parse_air_quality(self, data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """解析空气质量数据"""
        if not data:
            return None
        aqi = data.get("aqi") or data.get("AQI")
        if aqi:
            return {
                "aqi": str(aqi),
                "category": data.get("category") or self._aqi_category(aqi),
                "pm2p5": data.get("pm2p5"), "pm10": data.get("pm10"),
                "source": "station",
            }
        return None

    @staticmethod
    def _aqi_category(aqi) -> str:
        try:
            val = int(aqi)
        except (TypeError, ValueError):
            return "unknown"
        if val <= 50: return "优"
        elif val <= 100: return "良"
        elif val <= 150: return "轻度污染"
        elif val <= 200: return "中度污染"
        elif val <= 300: return "重度污染"
        else: return "严重污染"

    # ==================== 综合查询 ====================

    @staticmethod
    def _extract_city_core(city_name: str) -> str:
        """提取城市核心名: '广州市黄埔区' -> '广州'"""
        city_core = city_name
        for suffix in ['市', '区', '县', '省', '镇']:
            idx = city_core.rfind(suffix)
            if idx > 0:
                city_core = city_core[:idx]
        return city_core if city_core else city_name

    async def get_weather_for_plant(self, city_name: str) -> Dict[str, Any]:
        """获取植物养护相关的天气综合信息"""
        result = {
            "city": city_name, "weather": None,
            "airQuality": None, "plantAdvice": [],
            "configured": self.is_configured,
        }
        if not self.is_configured:
            result["plantAdvice"] = ["天气API未配置"]
            return result

        # 1. 查找城市 LocationID（优先本地映射 → 逐级回退 → GeoAPI → 城市名）
        city_core = self._extract_city_core(city_name)
        location_id = self.CITY_ID_MAP.get(city_core)

        if not location_id and len(city_core) > 2:
            fallback = city_core
            while len(fallback) > 2:
                fallback = fallback[:-1]
                if fallback in self.CITY_ID_MAP:
                    location_id = self.CITY_ID_MAP[fallback]
                    print(f"[Weather] 回退匹配: {city_core} -> {fallback} -> {location_id}")
                    break

        if location_id:
            result["locationId"] = location_id
            result["city"] = city_name
            print(f"[Weather] 使用本地映射: {city_core} -> {location_id}")
        else:
            # 尝试 GeoAPI
            geo = await self.lookup_city(city_name)
            if geo:
                location_id = geo["id"]
                result["locationId"] = geo["id"]
                result["city"] = geo.get("adm2", "") or geo["name"]
            else:
                # 最后回退用城市名（部分host支持）
                location_id = city_core
                result["city"] = city_name
                print(f"[Weather] GeoAPI failed, using city name: {city_core}")

        # 2. 获取天气
        weather = await self.get_weather_now(location_id)
        if weather:
            result["weather"] = {k: v for k, v in weather.items() if k != "_time"}

        # 3. 获取空气质量
        air = await self.get_air_quality(location_id)
        if air:
            result["airQuality"] = air

        # 4. 生成植物养护建议
        result["plantAdvice"] = self._generate_plant_advice(weather, air)
        return result

    def _generate_plant_advice(self, weather: Optional[Dict], air: Optional[Dict]) -> list:
        """根据天气和空气质量生成植物养护建议"""
        advice = []
        if weather:
            try: temp = float(weather.get("temp", 0))
            except: temp = None
            try: humidity = float(weather.get("humidity", 0))
            except: humidity = None
            text = weather.get("text", "")

            if temp is not None:
                if temp > 35: advice.append("高温预警：气温超过35°C，注意遮阴通风，避免正午浇水")
                elif temp > 30: advice.append("天气炎热，建议早晚浇水，避免正午高温时段")
                elif temp < 5: advice.append("低温预警：气温低于5°C，注意防寒保暖，移入室内")
                elif temp < 10: advice.append("天气较冷，减少浇水频率，注意保温")
                elif 20 <= temp <= 28: advice.append("温度适宜，大部分植物生长良好")

            if humidity is not None:
                if humidity > 85: advice.append("空气湿度很高，减少浇水，注意通风防霉")
                elif humidity < 30: advice.append("空气干燥，可适当增加浇水频率或喷雾增湿")
                elif 50 <= humidity <= 70: advice.append("湿度适中，适合大部分植物生长")

            if "雨" in text: advice.append("下雨天，无需浇水，注意排水防涝")
            elif "雪" in text: advice.append("下雪天，注意保温防冻，不要浇水")
            elif "晴" in text: advice.append("晴天，喜阳植物可充分接受光照")

        if air:
            try: aqi_val = int(air.get("aqi", 0))
            except: aqi_val = 999
            if aqi_val > 150: advice.append(f"空气质量较差(AQI={aqi_val})，建议将植物移入室内")
            elif aqi_val > 100: advice.append(f"空气质量一般(AQI={aqi_val})，敏感植物建议移入室内")
            elif aqi_val <= 50: advice.append(f"空气质量优(AQI={aqi_val})，适合开窗通风")

        if not advice:
            advice.append("天气条件良好，正常养护即可")
        return advice
