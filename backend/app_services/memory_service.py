import json
import os
from typing import Dict, Any, List, Optional
from datetime import datetime
from uuid import uuid4
import asyncio

class MemoryService:
    def __init__(self, data_dir: str = None, db_service=None):
        self.data_dir = data_dir or "data/memory"
        self.memory_file = os.path.join(self.data_dir, "memories.json")
        self.db = db_service  # SQLite 存储引擎，注入后优先使用
        self._monthly_storage_service = None
        self._ltm_service = None
        self._device_locks: Dict[str, asyncio.Lock] = {}
        self._calendar_event_service = None
        self._care_record_service = None
        self._plant_health_service = None
        self._care_task_service = None
        self._memory_facade = None
        self._weather_care_impact_service = None

    def _lock_for(self, device_id: str) -> asyncio.Lock:
        if device_id not in self._device_locks:
            self._device_locks[device_id] = asyncio.Lock()
        return self._device_locks[device_id]

    def _using_db(self) -> bool:
        return self.db is not None

    def set_monthly_storage_service(self, service):
        self._monthly_storage_service = service

    def set_ltm_service(self, service):
        self._ltm_service = service

    def set_calendar_event_service(self, service):
        self._calendar_event_service = service

    def set_care_record_service(self, service):
        self._care_record_service = service

    def set_plant_health_service(self, service):
        self._plant_health_service = service

    def set_care_task_service(self, service):
        self._care_task_service = service

    def set_memory_facade(self, facade):
        self._memory_facade = facade

    def set_weather_care_impact_service(self, service):
        self._weather_care_impact_service = service

    async def init_memory_storage(self):
        """初始化记忆存储"""
        if not os.path.exists(self.data_dir):
            os.makedirs(self.data_dir)

    async def get_memory(self, device_id: str) -> Dict[str, Any]:
        """获取设备记忆"""
        async with self._lock_for(device_id):
            return await self._get_memory_unlocked(device_id)

    async def _get_memory_unlocked(self, device_id: str) -> Dict[str, Any]:
        if not self._using_db():
            # 旧版 JSON 文件兼容路径
            return await self._get_memory_json(device_id)

        # 从 SQLite 组装完整记忆
        self.db.ensure_device(device_id)
        plants = self.db.get_plants(device_id)
        if self._care_record_service:
            care_records = self._care_record_service.get_care_records(device_id)
        else:
            care_records = self.db.get_care_records(device_id)
        prefs = self.db.get_device_preferences(device_id)
        sessions = self.db.get_sessions(device_id)
        all_messages = self.db.get_all_messages(device_id)
        dev_row = self.db._conn.execute(
            "SELECT created_at, last_active FROM devices WHERE device_id = ?", (device_id,)
        ).fetchone()

        # 将 messages 按 session_id 分组
        msg_by_session: Dict[str, list] = {}
        for m in all_messages:
            sid = m.get("session_id", "")
            msg_by_session.setdefault(sid, []).append(m)

        # 组装完整 sessions 列表（含 messages）
        full_sessions = []
        for s in sessions:
            sid = s["id"]
            msgs = msg_by_session.pop(sid, [])
            light_msgs = []
            for m in msgs:
                entry = {
                    "role": m.get("role", ""),
                    "content": m.get("content", ""),
                    "timestamp": m.get("timestamp", ""),
                }
                meta = m.get("metadata", {})
                if isinstance(meta, dict):
                    for key in ("plantInfo", "carePlan", "weatherInfo", "image", "extra"):
                        if key in meta:
                            entry[key] = meta[key]
                    for key in meta:
                        if key not in entry:
                            entry[key] = meta[key]
                light_msgs.append(entry)
            full_sessions.append({
                "id": s["id"],
                "title": s.get("title", "新对话"),
                "messages": light_msgs,
                "createdAt": s.get("created_at", ""),
                "updatedAt": s.get("updated_at") or s.get("created_at", ""),
            })

        # 处理未关联到任何 session 的孤儿消息
        for sid, msgs in msg_by_session.items():
            light_msgs = []
            for m in msgs:
                entry = {"role": m.get("role", ""), "content": m.get("content", ""),
                         "timestamp": m.get("timestamp", "")}
                light_msgs.append(entry)
            full_sessions.append({
                "id": sid, "title": "未知会话", "messages": light_msgs,
                "createdAt": "", "updatedAt": "",
            })

        # 归一化植物 + P6 派生字段
        for p in plants:
            self._normalize_plant(p)
        if self._memory_facade:
            await self._memory_facade.enrich_plants(device_id, plants)
        elif self._plant_health_service:
            await self._plant_health_service.enrich_plants(device_id, plants)

        health_snapshots = self.db.get_health_snapshots_grouped(device_id)

        from app_services.memory_facade import MemoryFacade
        snapshot = {
            "schemaVersion": MemoryFacade.SCHEMA_VERSION,
            "plants": plants,
            "careRecords": care_records,
            "preferences": prefs.get("preferences", {}),
            "sessions": full_sessions,
            "currentSessionId": prefs.get("currentSessionId"),
            "activePushes": prefs.get("activePushes", []),
            "indoorEnvironment": prefs.get("indoorEnvironment", {}),
            "healthSnapshots": health_snapshots,
            "conversationHistory": [],
            "createdAt": dev_row["created_at"] if dev_row else "",
            "updatedAt": dev_row["last_active"] if dev_row else "",
        }
        MemoryFacade.apply_workflow_fields(snapshot, prefs)
        return snapshot

    async def _get_memory_json(self, device_id: str) -> Dict[str, Any]:
        """遗留 JSON 读取路径（仅 db_service 未注入时使用；生产环境应走 SQLite）"""
        """旧版 JSON 文件路径（无 db_service 时使用）"""
        if not os.path.exists(self.memory_file):
            return {
                "schemaVersion": 2, "plants": [], "conversationHistory": [],
                "careRecords": [], "preferences": {}, "sessions": [],
                "currentSessionId": None, "createdAt": datetime.now().isoformat()
            }
        import json as _json
        with open(self.memory_file, 'r', encoding='utf-8') as f:
            memories = _json.load(f)
        memory = memories.get(device_id, {})
        memory.setdefault("plants", [])
        memory.setdefault("careRecords", [])
        memory.setdefault("preferences", {})
        memory.setdefault("sessions", [])
        memory.setdefault("currentSessionId", None)
        memory.setdefault("conversationHistory", [])
        for p in memory.get("plants", []):
            self._normalize_plant(p)
        return memory

    @staticmethod
    def _match_plant_identity(existing: Dict[str, Any], name: str, species: str) -> bool:
        ename = (existing.get("name") or "").strip()
        especies = (existing.get("species") or "").strip().lower()
        if name and ename == name.strip():
            return True
        if species and especies and especies == species.strip().lower():
            return True
        return False

    async def find_or_add_plant(self, device_id: str, plant: Dict[str, Any]) -> Dict[str, Any]:
        """按名称或学名合并植物，避免重复识别入库"""
        async with self._lock_for(device_id):
            name = (plant.get("name") or "").strip()
            species = (plant.get("species") or "").strip()
            image = plant.get("image", "")

            if self._using_db():
                self.db.ensure_device(device_id)
                existing_plants = self.db.get_plants(device_id)
                for p in existing_plants:
                    if not self._match_plant_identity(p, name, species):
                        continue
                    if image:
                        images = p.get("images", [])
                        if image not in images:
                            images.append(image)
                        p["image"] = image
                        p["images"] = images
                    for key in ("careTips", "confidence", "family", "genusC", "distribution", "lowConfidence"):
                        if plant.get(key) is not None:
                            p[key] = plant[key]
                    p["updatedAt"] = datetime.now().isoformat()
                    self.db.add_plant(device_id, p)
                    return p

                plant["id"] = f"plant_{uuid4().hex[:12]}"
                plant["addedAt"] = datetime.now().isoformat()
                if image and "images" not in plant:
                    plant["images"] = [image]
                elif not plant.get("images"):
                    plant["images"] = []
                self.db.add_plant(device_id, plant)
                return plant

            # 旧版 JSON 路径
            memory = await self._get_memory_json(device_id)
            for p in memory.get("plants", []):
                if not self._match_plant_identity(p, name, species):
                    continue
                if image:
                    if "images" not in p:
                        p["images"] = []
                        if p.get("image"):
                            p["images"].append(p["image"])
                    if image not in p["images"]:
                        p["images"].append(image)
                    p["image"] = image
                for key in ("careTips", "confidence", "family", "genusC", "distribution", "lowConfidence"):
                    if plant.get(key) is not None:
                        p[key] = plant[key]
                p["updatedAt"] = datetime.now().isoformat()
                return p

            plant["id"] = f"plant_{uuid4().hex[:12]}"
            plant["addedAt"] = datetime.now().isoformat()
            if image and "images" not in plant:
                plant["images"] = [image]
            elif not plant.get("images"):
                plant["images"] = []
            memory["plants"].append(plant)
            return plant

    async def update_memory(self, device_id: str, memory_data: Dict[str, Any]):
        """更新设备记忆（SQLite：按字段分流写入，派生字段不落库）"""
        if not self._using_db():
            return

        from app_services.memory_facade import MemoryFacade
        MemoryFacade.warn_unknown_fields(memory_data)

        async with self._lock_for(device_id):
            self.db.ensure_device(device_id)
            existing_prefs = self.db.get_device_preferences(device_id)

            plants = memory_data.get("plants", [])
            if plants:
                for plant in plants:
                    clean = MemoryFacade.strip_derived_plant_fields(plant)
                    self.db.add_plant(device_id, clean)

            state: Dict[str, Any] = {}
            prefs = dict(memory_data.get("preferences") or existing_prefs.get("preferences") or {})
            workflow_patch = MemoryFacade.extract_workflow_patch(memory_data)
            if workflow_patch:
                prefs["chatWorkflow"] = {
                    **(prefs.get("chatWorkflow") or {}),
                    **workflow_patch,
                }
            if "preferences" in memory_data or workflow_patch:
                state["preferences"] = prefs
            if "currentSessionId" in memory_data:
                state["currentSessionId"] = memory_data.get("currentSessionId")
            if "activePushes" in memory_data:
                state["activePushes"] = memory_data.get("activePushes", [])
            if "indoorEnvironment" in memory_data:
                state["indoorEnvironment"] = memory_data.get("indoorEnvironment", {})
            if state:
                self.db.update_device_state(device_id, state)
            self.db.touch_device(device_id)

    async def add_plant(self, device_id: str, plant: Dict[str, Any]):
        """添加植物到记忆"""
        return await self.find_or_add_plant(device_id, plant)

    async def add_plant_photo(self, device_id: str, plant_id: str, image_base64: str) -> Optional[Dict[str, Any]]:
        """为植物追加一张照片"""
        if self._using_db():
            return self.db.add_plant_photo(device_id, plant_id, image_base64)

        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
        for p in memory.get("plants", []):
            if p.get("id") == plant_id:
                if "images" not in p:
                    p["images"] = []
                    if p.get("image"):
                        p["images"].append(p["image"])
                p["images"].append(image_base64)
                p["image"] = image_base64
                return p
        return None

    async def delete_plant_photo(self, device_id: str, plant_id: str, photo_index: int) -> Optional[Dict[str, Any]]:
        """删除植物的某张照片（按索引）"""
        if self._using_db():
            return self.db.delete_plant_photo(device_id, plant_id, photo_index)

        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
        for p in memory.get("plants", []):
            if p.get("id") == plant_id:
                images = p.get("images", [])
                if 0 <= photo_index < len(images):
                    removed = images.pop(photo_index)
                    if p.get("image") == removed:
                        p["image"] = images[-1] if images else ""
                    return p
                raise ValueError(f"照片索引 {photo_index} 超出范围")
        return None

    async def add_conversation(self, device_id: str, role: str, content: str, session_id: str = None,
                               image: str = None, plant_info: Dict[str, Any] = None,
                               care_plan: Dict[str, Any] = None, weather_info: Dict[str, Any] = None,
                               extra: Dict[str, Any] = None):
        """添加对话记录到指定会话"""
        async with self._lock_for(device_id):
            if self._using_db():
                await self._add_conversation_db(
                    device_id, role, content, session_id, image, plant_info, care_plan, weather_info, extra
                )
            else:
                memory = await self._get_memory_json(device_id)
                await self._add_conversation_unlocked_json(
                    device_id, memory, role, content, session_id,
                    image, plant_info, care_plan, weather_info, extra,
                )

    async def _add_conversation_db(
        self, device_id: str, role: str, content: str, session_id: str = None,
        image: str = None, plant_info: Dict[str, Any] = None,
        care_plan: Dict[str, Any] = None, weather_info: Dict[str, Any] = None,
        extra: Dict[str, Any] = None,
    ):
        self.db.ensure_device(device_id)

        metadata = {}
        if image:
            metadata["image"] = image
        if plant_info:
            metadata["plantInfo"] = plant_info
        if care_plan:
            metadata["carePlan"] = care_plan
        if weather_info:
            metadata["weatherInfo"] = weather_info
        if extra:
            metadata.update(extra)

        # 确定目标会话
        if not session_id:
            prefs = self.db.get_device_preferences(device_id)
            session_id = prefs.get("currentSessionId")

        if not session_id:
            ses = self.db.create_session(device_id, {"title": "养护提醒"})
            session_id = ses["id"]

        # 确保会话存在
        existing = self.db.get_session_with_messages(device_id, session_id)
        if not existing:
            self.db.create_session(device_id, {"id": session_id, "title": "新对话"})

        self.db.add_message(session_id, {
            "role": role, "content": content, "metadata": metadata,
            "timestamp": datetime.now().isoformat(),
        })
        self.db.touch_device(device_id)

    async def _add_conversation_unlocked_json(
        self, device_id: str, memory: Dict[str, Any], role: str, content: str,
        session_id: str = None, image: str = None, plant_info: Dict[str, Any] = None,
        care_plan: Dict[str, Any] = None, weather_info: Dict[str, Any] = None,
        extra: Dict[str, Any] = None,
    ):
        """旧版 JSON 路径的对话存储"""
        msg = {"role": role, "content": content, "timestamp": datetime.now().isoformat()}
        if image:
            msg["image"] = image
        if plant_info:
            msg["plantInfo"] = plant_info
        if care_plan:
            msg["carePlan"] = care_plan
        if weather_info:
            msg["weatherInfo"] = weather_info
        if extra:
            msg.update(extra)

        MAX_SESSION_MESSAGES = 200
        target_session_id = session_id or memory.get("currentSessionId")
        if not target_session_id:
            new_session = await self._create_session_unlocked_json(device_id, memory, title="养护提醒")
            target_session_id = new_session["id"]

        appended = False
        for s in memory.get("sessions", []):
            if s["id"] == target_session_id:
                s["messages"].append(msg)
                if len(s["messages"]) > MAX_SESSION_MESSAGES:
                    s["messages"] = s["messages"][-MAX_SESSION_MESSAGES:]
                s["updatedAt"] = msg["timestamp"]
                if role == "user" and len(s["messages"]) <= 2:
                    s["title"] = content[:30] or "新对话"
                appended = True
                break

        if not appended:
            new_session = await self._create_session_unlocked_json(device_id, memory, title="养护提醒")
            for s in memory.get("sessions", []):
                if s["id"] == new_session["id"]:
                    s["messages"].append(msg)
                    s["updatedAt"] = msg["timestamp"]
                    break

    async def add_care_record(
        self, device_id: str, plant_id: str, action: str, notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """添加养护记录（经 CareRecordService 单一写入 + 联动相册标签）"""
        async with self._lock_for(device_id):
            if self._care_record_service:
                result = await self._care_record_service.add_simple(
                    device_id, plant_id, action, notes
                )
                record = result.get("record", {})
            elif self._using_db():
                record = {
                    "plantId": plant_id,
                    "action": action,
                    "timestamp": datetime.now().isoformat(),
                    "notes": notes or "",
                }
                self.db.ensure_device(device_id)
                self.db.add_care_record(device_id, record)
            elif self._monthly_storage_service:
                record = {
                    "plantId": plant_id,
                    "action": action,
                    "timestamp": datetime.now().isoformat(),
                    "notes": notes or "",
                }
                await self._monthly_storage_service.add_care_record_legacy(device_id, record)
            else:
                record = {
                    "plantId": plant_id,
                    "action": action,
                    "timestamp": datetime.now().isoformat(),
                    "notes": notes or "",
                }
        try:
            await self.auto_tag_recent_entry(device_id, plant_id, action)
        except Exception:
            pass
        return record

    async def add_care_record_with_meta(
        self, device_id: str, plant_id: str, action: str, notes: Optional[str] = None
    ) -> Dict[str, Any]:
        """添加养护记录，返回 {record, completedTasks}（供 API 路由使用）"""
        async with self._lock_for(device_id):
            if self._care_record_service:
                result = await self._care_record_service.add_simple(
                    device_id, plant_id, action, notes
                )
            elif self._using_db():
                record = {
                    "plantId": plant_id,
                    "action": action,
                    "timestamp": datetime.now().isoformat(),
                    "notes": notes or "",
                }
                self.db.ensure_device(device_id)
                self.db.add_care_record(device_id, record)
                result = {"record": record, "completedTasks": 0}
            else:
                record = {
                    "plantId": plant_id,
                    "action": action,
                    "timestamp": datetime.now().isoformat(),
                    "notes": notes or "",
                }
                if self._monthly_storage_service:
                    await self._monthly_storage_service.add_care_record_legacy(device_id, record)
                result = {"record": record, "completedTasks": 0}
        try:
            await self.auto_tag_recent_entry(device_id, plant_id, action)
        except Exception:
            pass
        return result

    async def get_plants(self, device_id: str, *, enrich: bool = True) -> List[Dict[str, Any]]:
        """获取植物列表"""
        if self._using_db():
            plants = self.db.get_plants(device_id)
            for p in plants:
                self._normalize_plant(p)
            if enrich:
                if self._memory_facade:
                    await self._memory_facade.enrich_plants(device_id, plants)
                elif self._plant_health_service:
                    await self._plant_health_service.enrich_plants(device_id, plants)
            return plants
        memory = await self.get_memory(device_id)
        plants = memory.get("plants", [])
        if not enrich:
            for p in plants:
                self._normalize_plant(p)
            return [dict(p) for p in plants]
        return plants

    @staticmethod
    def _normalize_plant(plant: Dict[str, Any]):
        plant.setdefault("images", [])
        if plant.get("image") and not plant.get("images"):
            plant["images"] = [plant["image"]]
        plant.setdefault("location", "")
        if not plant.get("addedAt"):
            plant["addedAt"] = plant.get("created_at", "")
        plant.setdefault("updatedAt", plant.get("addedAt", ""))
        plant.setdefault("healthScore", 80)
        if plant.get("healthScore") is not None and not plant.get("healthStatus"):
            plant["healthStatus"] = MemoryService._health_status_from_score(int(plant["healthScore"]))
        plant.setdefault("healthStatus", "healthy")
        plant.setdefault("waterEveryDays", 7)
        plant.setdefault("fertilizeEveryDays", 30)
        plant.setdefault("family", "")
        plant.setdefault("genusC", "")
        plant.setdefault("distribution", "")
        plant.setdefault("lowConfidence", False)
        plant.setdefault("growthRecords", [])
        plant.setdefault("albumEntries", [])

    async def get_growth_records(self, device_id: str, plant_id: str) -> List[Dict[str, Any]]:
        """获取某棵植物的生长记录列表"""
        if self._using_db():
            return self.db.get_growth_records(device_id, plant_id)
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
        for p in memory.get("plants", []):
            if p.get("id") == plant_id:
                records = p.get("growthRecords", [])
                return sorted(records, key=lambda r: r.get("timestamp", ""), reverse=True)
        return []

    async def add_growth_record(self, device_id: str, plant_id: str,
                                height_cm: Optional[float] = None,
                                leaf_count: Optional[int] = None,
                                notes: Optional[str] = None,
                                photo: Optional[str] = None,
                                timestamp: Optional[str] = None) -> Dict[str, Any]:
        """为植物添加一条生长记录"""
        record = {
            "id": f"gr_{datetime.now().timestamp():.0f}_{id(self)}",
            "timestamp": timestamp or datetime.now().isoformat(),
            "heightCm": height_cm,
            "leafCount": leaf_count,
            "notes": notes or "",
            "photo": photo or "",
        }
        if self._using_db():
            self.db.add_growth_record(device_id, plant_id, record)
            return record
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
        for p in memory.get("plants", []):
            if p.get("id") == plant_id:
                p.setdefault("growthRecords", []).append(record)
                return record
        raise ValueError("植物不存在")

    # ==================== 智能相册 (Album) ====================

    @staticmethod
    def _health_status_from_score(score: int) -> str:
        if score >= 70:
            return "healthy"
        if score >= 40:
            return "warning"
        return "critical"

    async def get_plant_effective_health(
        self, device_id: str, plant_id: str, plant: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """兼容入口，委托 PlantHealthService"""
        if self._plant_health_service:
            return await self._plant_health_service.get_effective_health(device_id, plant_id, plant)
        return await self._get_plant_effective_health_legacy(device_id, plant_id, plant)

    async def _get_plant_effective_health_legacy(
        self, device_id: str, plant_id: str, plant: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """取植物有效健康分：优先最新相册 AI 分析，其次植物主表记录"""
        latest_album = None
        entries = await self.get_album_entries(device_id, plant_id)
        for entry in entries:
            if entry.get("healthScore") is not None:
                latest_album = entry
                break

        if latest_album:
            score = int(latest_album["healthScore"])
            status = latest_album.get("healthStatus") or self._health_status_from_score(score)
            return {
                "healthScore": score,
                "healthStatus": status,
                "healthSource": "album",
                "analyzedAt": latest_album.get("timestamp"),
            }

        if plant is None:
            plants = await self.get_plants(device_id, enrich=False)
            plant = next((p for p in plants if p.get("id") == plant_id), {})

        score = int(plant.get("healthScore") or 80)
        return {
            "healthScore": score,
            "healthStatus": plant.get("healthStatus") or self._health_status_from_score(score),
            "healthSource": "plant",
            "analyzedAt": plant.get("updatedAt") or plant.get("addedAt"),
        }

    async def sync_plant_health_score(
        self, device_id: str, plant_id: str, health_score: int, health_status: str = None,
        health_issues: Optional[List] = None, health_suggestions: Optional[List] = None,
    ):
        """将健康分同步到植物主表（供天气影响、植物库、侧边栏等模块读取）"""
        if health_status is None:
            health_status = self._health_status_from_score(int(health_score))
        updates: Dict[str, Any] = {
            "healthScore": int(health_score),
            "healthStatus": health_status,
            "healthUpdatedAt": datetime.now().isoformat(),
        }
        if health_issues is not None:
            updates["healthIssues"] = health_issues
        if health_suggestions is not None:
            updates["healthSuggestions"] = health_suggestions
        await self.update_plant(device_id, plant_id, updates)
        if self._weather_care_impact_service:
            try:
                self._weather_care_impact_service.invalidate_cache(device_id)
            except Exception as e:
                print(f"[Memory] 天气缓存失效失败 (非致命): {e}")

    async def add_health_snapshot(self, device_id: str, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        """持久化健康检测快照到 SQLite"""
        if not self._using_db():
            return snapshot
        self.db.ensure_device(device_id)
        return self.db.add_health_snapshot(device_id, snapshot)

    async def get_health_snapshots(self, device_id: str, plant_id: str) -> List[Dict[str, Any]]:
        if not self._using_db():
            memory = await self.get_memory(device_id)
            return memory.get("healthSnapshots", {}).get(plant_id, [])
        return self.db.get_health_snapshots(device_id, plant_id)

    async def get_active_pushes(self, device_id: str) -> List[Dict[str, Any]]:
        if not self._using_db():
            memory = await self._get_memory_json(device_id)
            return memory.get("activePushes", [])
        prefs = self.db.get_device_preferences(device_id)
        return prefs.get("activePushes", [])

    async def set_active_pushes(self, device_id: str, pushes: List[Dict[str, Any]]) -> None:
        if not self._using_db():
            return
        self.db.ensure_device(device_id)
        self.db.update_device_state(device_id, {"activePushes": pushes[-20:]})

    async def append_active_push(self, device_id: str, push_record: Dict[str, Any]) -> None:
        pushes = await self.get_active_pushes(device_id)
        pushes.append(push_record)
        await self.set_active_pushes(device_id, pushes)

    async def get_indoor_environment_stored(self, device_id: str) -> Dict[str, Any]:
        if not self._using_db():
            memory = await self._get_memory_json(device_id)
            return memory.get("indoorEnvironment", {})
        prefs = self.db.get_device_preferences(device_id)
        return prefs.get("indoorEnvironment", {})

    async def set_indoor_environment_stored(self, device_id: str, env: Dict[str, Any]) -> None:
        if not self._using_db():
            return
        self.db.ensure_device(device_id)
        self.db.update_device_state(device_id, {"indoorEnvironment": env})

    async def get_album_entries(self, device_id: str, plant_id: str) -> List[Dict[str, Any]]:
        """获取植物的相册条目列表"""
        if self._using_db():
            return self.db.get_album_entries(device_id, plant_id)
        await self._ensure_album_migrated(device_id, plant_id)
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
        for p in memory.get("plants", []):
            if p.get("id") == plant_id:
                return sorted(p.get("albumEntries", []), key=lambda e: e.get("timestamp", ""), reverse=True)
        return []

    async def get_album_entry(self, device_id: str, plant_id: str, entry_id: str) -> Optional[Dict[str, Any]]:
        """获取单条相册条目"""
        entries = await self.get_album_entries(device_id, plant_id)
        for e in entries:
            if e.get("id") == entry_id:
                return e
        return None

    async def add_album_entry(self, device_id: str, plant_id: str, entry_data: Dict[str, Any]) -> Dict[str, Any]:
        """添加相册条目"""
        if self._using_db():
            return self.db.add_album_entry(device_id, plant_id, entry_data)
        await self._ensure_album_migrated(device_id, plant_id)
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
            for p in memory.get("plants", []):
                if p.get("id") == plant_id:
                    entry = {
                        "id": f"alb_{uuid4().hex[:12]}",
                        "photo": entry_data.get("photo", ""),
                        "timestamp": entry_data.get("timestamp", datetime.now().isoformat()),
                        "healthScore": entry_data.get("healthScore"),
                        "healthStatus": entry_data.get("healthStatus"),
                        "healthIssues": entry_data.get("healthIssues", []),
                        "healthSuggestions": entry_data.get("healthSuggestions", []),
                        "heightCm": entry_data.get("heightCm"),
                        "leafCount": entry_data.get("leafCount"),
                        "autoTags": entry_data.get("autoTags", []),
                        "notes": entry_data.get("notes", ""),
                    }
                    p.setdefault("albumEntries", []).append(entry)
                    if entry["photo"]:
                        p["image"] = entry["photo"]
                    return entry
            raise ValueError("植物不存在")

    async def update_album_entry(self, device_id: str, plant_id: str, entry_id: str,
                                 data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """更新相册条目"""
        if self._using_db():
            return self.db.update_album_entry(device_id, plant_id, entry_id, data)
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
            for p in memory.get("plants", []):
                if p.get("id") == plant_id:
                    for entry in p.get("albumEntries", []):
                        if entry.get("id") == entry_id:
                            for k in ("heightCm", "leafCount", "notes",
                                      "healthScore", "healthStatus", "healthIssues", "healthSuggestions"):
                                if k in data:
                                    entry[k] = data[k]
                            return entry
            return None

    async def delete_album_entry(self, device_id: str, plant_id: str, entry_id: str) -> bool:
        """删除相册条目"""
        if self._using_db():
            return self.db.delete_album_entry(device_id, plant_id, entry_id)
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
            for p in memory.get("plants", []):
                if p.get("id") == plant_id:
                    entries = p.get("albumEntries", [])
                    deleted, new_entries = None, []
                    for e in entries:
                        if e.get("id") == entry_id:
                            deleted = e
                        else:
                            new_entries.append(e)
                    if deleted:
                        p["albumEntries"] = new_entries
                        if new_entries:
                            p["image"] = new_entries[0].get("photo", "")
                        elif p.get("image") == deleted.get("photo", ""):
                            p["image"] = ""
                        return True
            return False

    async def auto_tag_recent_entry(self, device_id: str, plant_id: str, action: str) -> bool:
        """给最近 24h 的最新 albumEntry 打养护分类标签"""
        action_map = {"water": "浇水后", "fertilize": "施肥后", "repot": "换盆后"}
        tag = action_map.get(action)
        if not tag:
            return False

        if self._using_db():
            entries = self.db.get_album_entries(device_id, plant_id)
            if not entries:
                return False
            now = datetime.now()
            recent = None
            for e in entries:
                try:
                    t = datetime.fromisoformat(e.get("timestamp", ""))
                    if (now - t).total_seconds() < 24 * 3600:
                        if recent is None or t > datetime.fromisoformat(recent.get("timestamp", "")):
                            recent = e
                except (ValueError, TypeError):
                    continue
            if recent:
                tags = list(recent.get("autoTags", []) or [])
                if tag not in tags:
                    tags.append(tag)
                    self.db.update_album_entry(device_id, plant_id, recent["id"],
                                               {"autoTags": tags})
                    return True
            return False

        # 旧版 JSON 路径
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
            for p in memory.get("plants", []):
                if p.get("id") == plant_id:
                    self._migrate_plant_to_album(p)
                    entries = p.get("albumEntries", [])
                    if not entries:
                        return False
                    now = datetime.now()
                    recent = None
                    for e in entries:
                        try:
                            t = datetime.fromisoformat(e.get("timestamp", ""))
                            if (now - t).total_seconds() < 24 * 3600:
                                if recent is None or t > datetime.fromisoformat(recent.get("timestamp", "")):
                                    recent = e
                        except (ValueError, TypeError):
                            continue
                    if recent:
                        tags = recent.get("autoTags", [])
                        if tag not in tags:
                            tags.append(tag)
                            recent["autoTags"] = tags
                            return True
            return False

    def _migrate_plant_to_album(self, plant: Dict[str, Any]):
        """将旧 images[] + growthRecords[] 迁移到 albumEntries[]（仅 JSON 路径使用）"""
        if plant.get("_albumMigrated"):
            return
        entries = []
        seen_photos = set()
        for gr in plant.get("growthRecords", []) or []:
            photo = gr.get("photo", "")
            entry = {
                "id": gr.get("id", f"alb_{uuid4().hex[:12]}"),
                "photo": photo, "timestamp": gr.get("timestamp", datetime.now().isoformat()),
                "healthScore": None, "healthStatus": None, "healthIssues": [],
                "healthSuggestions": [], "heightCm": gr.get("heightCm"),
                "leafCount": gr.get("leafCount"), "autoTags": [], "notes": gr.get("notes", ""),
            }
            entries.append(entry)
            if photo:
                seen_photos.add(photo)
        for img in plant.get("images", []) or []:
            if img and img not in seen_photos:
                entries.append({
                    "id": f"alb_{uuid4().hex[:12]}", "photo": img,
                    "timestamp": plant.get("updatedAt") or plant.get("addedAt") or datetime.now().isoformat(),
                    "healthScore": None, "healthStatus": None, "healthIssues": [],
                    "healthSuggestions": [], "heightCm": None, "leafCount": None,
                    "autoTags": [], "notes": "",
                })
                seen_photos.add(img)
        plant["albumEntries"] = entries
        plant["_albumMigrated"] = True
        if entries and entries[0].get("photo"):
            plant["image"] = entries[0]["photo"]

    async def _ensure_album_migrated(self, device_id: str, plant_id: str):
        """确保指定 plant 已完成相册迁移（仅 JSON 路径使用）"""
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
            for p in memory.get("plants", []):
                if p.get("id") == plant_id:
                    self._migrate_plant_to_album(p)
                    return
            raise ValueError("植物不存在")

    async def match_plant_by_name(self, device_id: str, name: str) -> Optional[Dict[str, Any]]:
        """按名称模糊匹配植物"""
        if self._using_db():
            return self.db.get_plant_by_name(device_id, name)
        if not name:
            return None
        memory = await self.get_memory(device_id)
        plants = memory.get("plants", [])
        if not plants:
            return None
        name_lower = name.strip().lower()
        for p in plants:
            if (p.get("name") or "").strip().lower() == name_lower:
                return p
        for p in plants:
            if name_lower in (p.get("name") or "").strip().lower():
                return p
        return None

    async def update_plant(self, device_id: str, plant_id: str, plant_data: Dict[str, Any]):
        """更新植物信息"""
        if self._using_db():
            old_plant = self.db.get_plant_by_name(device_id,
                plant_data.get("name", "")) or {"name": ""}
            result = self.db.update_plant(device_id, plant_id, plant_data)
            if result and self._ltm_service:
                old_name = old_plant.get("name", "")
                new_name = plant_data.get("name", old_name)
                if new_name != old_name and old_name:
                    await self._ltm_service.rename_plant_references(device_id, old_name, new_name)
            return result

        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
        for i, plant in enumerate(memory.get("plants", [])):
            if plant.get("id") == plant_id:
                old_name = plant.get("name")
                new_name = plant_data.get("name", old_name)
                memory["plants"][i] = {**plant, **plant_data, "updatedAt": datetime.now().isoformat()}
                if new_name != old_name and old_name and self._ltm_service:
                    await self._ltm_service.rename_plant_references(device_id, old_name, new_name)
                return memory["plants"][i]
        raise ValueError(f"Plant {plant_id} not found")

    async def delete_plant(self, device_id: str, plant_id: str):
        """删除植物（级联清理：日历事件、养护记录、LTM、月度存储）"""
        if self._using_db():
            plant_name = None
            plants = self.db.get_plants(device_id)
            for p in plants:
                if p.get("id") == plant_id:
                    plant_name = p.get("name")
                    break
            ok = self.db.delete_plant(device_id, plant_id)
            if not ok:
                raise ValueError(f"Plant {plant_id} not found")
            # 级联删除该植物的所有日历日程
            deleted_db = self.db.delete_calendar_events_by_plant(device_id, plant_id)
            if deleted_db > 0:
                print(f"[DeletePlant] 级联删除了 {deleted_db} 条日历日程")
            self.db.delete_care_records_by_plant(device_id, plant_id)
            self.db.delete_health_snapshots_by_plant(device_id, plant_id)
            if self._ltm_service and plant_name:
                await self._ltm_service.cleanup_plant_references(device_id, plant_id, plant_name)
            return

        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
        plants = memory.get("plants", [])
        original_length = len(plants)
        plant_name = None
        for p in plants:
            if p.get("id") == plant_id:
                plant_name = p.get("name")
                break
        memory["plants"] = [p for p in plants if p.get("id") != plant_id]
        if len(memory["plants"]) == original_length:
            raise ValueError(f"Plant {plant_id} not found")
        memory["careRecords"] = [c for c in memory.get("careRecords", []) if c.get("plantId") != plant_id]
        # 级联删除该植物的所有日历日程（JSON 文件）
        if self._calendar_event_service:
            deleted_json = await self._calendar_event_service.delete_events_by_plant(device_id, plant_id)
            if deleted_json > 0:
                print(f"[DeletePlant] JSON 级联删除了 {deleted_json} 条日历日程")
        if self._monthly_storage_service:
            await self._monthly_storage_service.delete_plant_records(device_id, plant_id)
        if self._ltm_service and plant_name:
            await self._ltm_service.cleanup_plant_references(device_id, plant_id, plant_name)

    async def get_session_conversation_history(
        self, device_id: str, session_id: Optional[str] = None, limit: int = 10
    ) -> List[Dict[str, str]]:
        """获取指定会话的对话历史（供 LLM 上下文）"""
        if self._using_db():
            memory = await self.get_memory(device_id)
            sid = session_id or memory.get("currentSessionId")
            if sid:
                for s in memory.get("sessions", []):
                    if s["id"] == sid:
                        return s.get("messages", [])[-limit:] if limit else s.get("messages", [])
            return await self.get_conversation_history(device_id, limit)

        memory = await self.get_memory(device_id)
        sid = session_id or memory.get("currentSessionId")
        if sid:
            for s in memory.get("sessions", []):
                if s["id"] == sid:
                    return s.get("messages", [])[-limit:] if limit else s.get("messages", [])
        return await self.get_conversation_history(device_id, limit)

    async def get_conversation_history(self, device_id: str, limit: int = 10) -> List[Dict[str, str]]:
        """获取对话历史（从sessions聚合）"""
        memory = await self.get_memory(device_id)
        all_messages = []
        for s in memory.get("sessions", []):
            for m in s.get("messages", []):
                all_messages.append(m)
        all_messages.sort(key=lambda x: x.get("timestamp", ""))
        return all_messages[-limit:] if limit else all_messages

    async def get_all_device_ids(self) -> List[str]:
        """获取所有设备ID"""
        if self._using_db():
            return self.db.get_all_device_ids()
        return []

    # ==================== 会话管理 ====================

    async def list_sessions(self, device_id: str) -> List[Dict[str, Any]]:
        """获取会话列表"""
        if self._using_db():
            sessions = self.db.get_sessions(device_id)
            result = []
            for s in sessions:
                msgs = self.db.get_messages(s["id"])
                result.append({
                    "id": s["id"],
                    "title": s.get("title", "新对话"),
                    "messageCount": len(msgs),
                    "createdAt": s.get("created_at", ""),
                    "updatedAt": s.get("updated_at") or s.get("created_at", ""),
                })
            result.sort(key=lambda x: x["updatedAt"], reverse=True)
            return result
        memory = await self.get_memory(device_id)
        result = []
        for s in memory.get("sessions", []):
            result.append({
                "id": s["id"], "title": s.get("title", "新对话"),
                "messageCount": len(s.get("messages", [])),
                "createdAt": s.get("createdAt", ""),
                "updatedAt": s.get("updatedAt", ""),
            })
        result.sort(key=lambda x: x["updatedAt"], reverse=True)
        return result

    async def create_session(self, device_id: str, title: str = None) -> Dict[str, Any]:
        """创建新会话（自动设为当前会话）"""
        if self._using_db():
            self.db.ensure_device(device_id)
            session = self.db.create_session(device_id, {"title": title or "新对话"})
            self.db.set_current_session(device_id, session["id"])
            return session

        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
            session = await self._create_session_unlocked_json(device_id, memory, title)
            return session

    async def _create_session_unlocked_json(
        self, device_id: str, memory: Dict[str, Any], title: str = None
    ) -> Dict[str, Any]:
        session_id = uuid4().hex[:12]
        now = datetime.now().isoformat()
        session = {
            "id": session_id, "title": title or "新对话",
            "messages": [], "createdAt": now, "updatedAt": now,
        }
        memory.setdefault("sessions", []).append(session)
        memory["currentSessionId"] = session_id
        return {"id": session_id, "title": session["title"]}

    async def get_session(self, device_id: str, session_id: str) -> Optional[Dict[str, Any]]:
        """获取会话详情（含消息）"""
        if self._using_db():
            return self.db.get_session_with_messages(device_id, session_id)
        memory = await self.get_memory(device_id)
        for s in memory.get("sessions", []):
            if s["id"] == session_id:
                return s
        return None

    async def set_current_session(self, device_id: str, session_id: str):
        """设置当前活跃会话"""
        if self._using_db():
            self.db.set_current_session(device_id, session_id)
            return
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
            for s in memory.get("sessions", []):
                if s["id"] == session_id:
                    memory["currentSessionId"] = session_id
                    return
            raise ValueError(f"Session {session_id} not found")

    async def delete_session(self, device_id: str, session_id: str):
        """删除会话"""
        if self._using_db():
            ok = self.db.delete_session(device_id, session_id)
            if not ok:
                raise ValueError(f"Session {session_id} not found")
            return
        async with self._lock_for(device_id):
            memory = await self._get_memory_json(device_id)
            memory["sessions"] = [s for s in memory.get("sessions", []) if s["id"] != session_id]
            if memory.get("currentSessionId") == session_id:
                memory["currentSessionId"] = None
