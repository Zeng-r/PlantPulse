"""
SQLite 数据库存储服务
提供结构化的数据存储，替代原有的单一 JSON 文件方案。
支持设备记忆、植物、会话、养护记录、日历事件等实体的 CRUD 操作。
"""
import sqlite3
import json
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "data", "plantpulse.db")


class DatabaseService:
    """SQLite 数据库服务，单例模式"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        self._conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._create_tables()
        self._migrate_schema()

    def _migrate_schema(self):
        """增量 schema 迁移（P0：植物健康列、设备扩展字段）"""
        cur = self._conn.cursor()
        plant_cols = {r[1] for r in cur.execute("PRAGMA table_info(plants)").fetchall()}
        if "health_status" not in plant_cols:
            cur.execute("ALTER TABLE plants ADD COLUMN health_status TEXT DEFAULT 'healthy'")
        if "health_issues" not in plant_cols:
            cur.execute("ALTER TABLE plants ADD COLUMN health_issues TEXT DEFAULT '[]'")
        if "health_suggestions" not in plant_cols:
            cur.execute("ALTER TABLE plants ADD COLUMN health_suggestions TEXT DEFAULT '[]'")
        if "health_updated_at" not in plant_cols:
            cur.execute("ALTER TABLE plants ADD COLUMN health_updated_at TEXT")

        pref_cols = {r[1] for r in cur.execute("PRAGMA table_info(device_preferences)").fetchall()}
        if "active_pushes" not in pref_cols:
            cur.execute("ALTER TABLE device_preferences ADD COLUMN active_pushes TEXT DEFAULT '[]'")
        if "indoor_environment" not in pref_cols:
            cur.execute("ALTER TABLE device_preferences ADD COLUMN indoor_environment TEXT DEFAULT '{}'")

        self._conn.commit()

    def _create_tables(self):
        cur = self._conn.cursor()
        cur.executescript("""
            CREATE TABLE IF NOT EXISTS devices (
                device_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                last_active TEXT
            );

            CREATE TABLE IF NOT EXISTS plants (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                name TEXT NOT NULL,
                image TEXT DEFAULT '',
                images TEXT DEFAULT '[]',
                species TEXT DEFAULT '',
                family TEXT DEFAULT '',
                genus TEXT DEFAULT '',
                location TEXT DEFAULT '',
                water_every_days INTEGER DEFAULT 7,
                fertilize_every_days INTEGER DEFAULT 30,
                care_plan TEXT DEFAULT '{}',
                health_score INTEGER DEFAULT 80,
                archived INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_plants_device ON plants(device_id);

            CREATE TABLE IF NOT EXISTS growth_records (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                plant_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                height_cm REAL,
                leaf_count INTEGER,
                notes TEXT DEFAULT '',
                photo TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_growth_records_plant ON growth_records(plant_id);

            CREATE TABLE IF NOT EXISTS album_entries (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                plant_id TEXT NOT NULL,
                photo TEXT DEFAULT '',
                timestamp TEXT NOT NULL,
                health_score INTEGER,
                health_status TEXT,
                health_issues TEXT DEFAULT '[]',
                health_suggestions TEXT DEFAULT '[]',
                height_cm REAL,
                leaf_count INTEGER,
                auto_tags TEXT DEFAULT '[]',
                notes TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_album_entries_plant ON album_entries(plant_id);

            CREATE TABLE IF NOT EXISTS device_preferences (
                device_id TEXT PRIMARY KEY REFERENCES devices(device_id),
                current_session_id TEXT,
                preferences TEXT DEFAULT '{}',
                active_pushes TEXT DEFAULT '[]',
                indoor_environment TEXT DEFAULT '{}',
                updated_at TEXT DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS health_snapshots (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                plant_id TEXT NOT NULL,
                health_score INTEGER NOT NULL,
                health_status TEXT DEFAULT 'healthy',
                source TEXT DEFAULT 'health_check',
                issues TEXT DEFAULT '[]',
                suggestions TEXT DEFAULT '[]',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_health_snapshots_plant ON health_snapshots(device_id, plant_id);

            CREATE TABLE IF NOT EXISTS care_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                plant_id TEXT NOT NULL,
                plant_name TEXT DEFAULT '',
                action TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_care_records_device ON care_records(device_id);
            CREATE INDEX IF NOT EXISTS idx_care_records_plant ON care_records(plant_id);

            CREATE TABLE IF NOT EXISTS calendar_events (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                title TEXT NOT NULL,
                event_time TEXT NOT NULL,
                repeat_type TEXT DEFAULT 'none',
                repeat_interval INTEGER DEFAULT 1,
                repeat_end_date TEXT,
                reminder_offsets TEXT DEFAULT '[]',
                plant_id TEXT DEFAULT '',
                plant_name TEXT DEFAULT '',
                action TEXT DEFAULT '',
                priority TEXT DEFAULT 'medium',
                notes TEXT DEFAULT '',
                duration_min INTEGER DEFAULT 30,
                source_care_plan_id TEXT DEFAULT '',
                completed_occurrences TEXT DEFAULT '[]',
                dismissed_occurrences TEXT DEFAULT '[]',
                status TEXT DEFAULT 'active',
                archived_at TEXT,
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_calendar_device ON calendar_events(device_id);

            CREATE TABLE IF NOT EXISTS calendar_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                event_id TEXT DEFAULT '',
                operation TEXT NOT NULL,
                detail TEXT DEFAULT '',
                timestamp TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_calendar_logs_device ON calendar_logs(device_id);

            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                title TEXT DEFAULT '新对话',
                created_at TEXT DEFAULT (datetime('now')),
                updated_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_sessions_device ON sessions(device_id);

            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL REFERENCES sessions(id),
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                metadata TEXT DEFAULT '{}',
                timestamp TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id);

            CREATE TABLE IF NOT EXISTS reminders (
                id TEXT PRIMARY KEY,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                type TEXT NOT NULL,
                message TEXT NOT NULL,
                plant_id TEXT DEFAULT '',
                plant_name TEXT DEFAULT '',
                done INTEGER DEFAULT 0,
                dismissed INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_reminders_device ON reminders(device_id);

            CREATE TABLE IF NOT EXISTS ltm_feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                rule TEXT NOT NULL,
                why TEXT DEFAULT '',
                how_to_apply TEXT DEFAULT '',
                plant_name TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_ltm_feedback_device ON ltm_feedback(device_id);

            CREATE TABLE IF NOT EXISTS daily_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                device_id TEXT NOT NULL REFERENCES devices(device_id),
                log_date TEXT NOT NULL,
                content TEXT DEFAULT '',
                created_at TEXT DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_daily_logs_device ON daily_logs(device_id);
        """)
        # 迁移：为已有的 plants 表添加 images 列（如果不存在）
        try:
            cur.execute("ALTER TABLE plants ADD COLUMN images TEXT DEFAULT '[]'")
        except Exception:
            pass  # 列已存在或表重新创建
        # 迁移：为已有的 sessions 表添加 updated_at 列（如果不存在）
        try:
            cur.execute("ALTER TABLE sessions ADD COLUMN updated_at TEXT")
        except Exception:
            pass
        # 迁移：为已有的 calendar_events 表添加缺失列（JSON→DB 迁移）
        try:
            cur.execute("ALTER TABLE calendar_events ADD COLUMN dismissed_occurrences TEXT DEFAULT '[]'")
        except Exception:
            pass
        try:
            cur.execute("ALTER TABLE calendar_events ADD COLUMN status TEXT DEFAULT 'active'")
        except Exception:
            pass
        try:
            cur.execute("ALTER TABLE calendar_events ADD COLUMN archived_at TEXT")
        except Exception:
            pass
        self._conn.commit()

    # ========== Device ==========

    def ensure_device(self, device_id: str) -> None:
        self._conn.execute(
            "INSERT OR IGNORE INTO devices (device_id, last_active) VALUES (?, datetime('now'))",
            (device_id,)
        )
        self._conn.commit()

    def get_all_device_ids(self) -> List[str]:
        rows = self._conn.execute("SELECT device_id FROM devices ORDER BY last_active DESC").fetchall()
        return [r["device_id"] for r in rows]

    def touch_device(self, device_id: str) -> None:
        self._conn.execute("UPDATE devices SET last_active = datetime('now') WHERE device_id = ?", (device_id,))
        self._conn.commit()

    # ========== Plants ==========

    def get_plants(self, device_id: str) -> List[Dict[str, Any]]:
        rows = self._conn.execute("SELECT * FROM plants WHERE device_id = ? AND archived = 0", (device_id,)).fetchall()
        return [self._plant_row_to_dict(r) for r in rows]

    def add_plant(self, device_id: str, plant: Dict[str, Any]) -> Dict[str, Any]:
        import uuid
        plant_id = plant.get("id") or f"plant_{uuid.uuid4().hex[:8]}"
        # Handle images array
        images = plant.get("images", [])
        main_image = plant.get("image", "")
        if not images and main_image:
            images = [main_image]
        if images and not main_image:
            main_image = images[0]
        created_at = plant.get("addedAt") or plant.get("created_at") or datetime.now().isoformat()
        health_status = plant.get("healthStatus") or "healthy"
        health_issues = json.dumps(plant.get("healthIssues", []), ensure_ascii=False)
        health_suggestions = json.dumps(plant.get("healthSuggestions", []), ensure_ascii=False)
        health_updated_at = plant.get("healthUpdatedAt")
        self._conn.execute("""
            INSERT INTO plants (id, device_id, name, image, images, species, family, genus, location,
                water_every_days, fertilize_every_days, care_plan, health_score,
                health_status, health_issues, health_suggestions, health_updated_at,
                created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ON CONFLICT(id) DO UPDATE SET
                device_id = excluded.device_id,
                name = excluded.name,
                image = excluded.image,
                images = excluded.images,
                species = excluded.species,
                family = excluded.family,
                genus = excluded.genus,
                location = excluded.location,
                water_every_days = excluded.water_every_days,
                fertilize_every_days = excluded.fertilize_every_days,
                care_plan = excluded.care_plan,
                health_score = excluded.health_score,
                health_status = excluded.health_status,
                health_issues = excluded.health_issues,
                health_suggestions = excluded.health_suggestions,
                health_updated_at = COALESCE(excluded.health_updated_at, plants.health_updated_at),
                updated_at = datetime('now')
        """, (
            plant_id, device_id, plant.get("name", ""),
            main_image, json.dumps(images, ensure_ascii=False),
            plant.get("species", ""), plant.get("family", ""),
            plant.get("genus", ""), plant.get("location", ""),
            plant.get("waterEveryDays", 7), plant.get("fertilizeEveryDays", 30),
            json.dumps(plant.get("carePlan", {}), ensure_ascii=False),
            plant.get("healthScore", 80),
            health_status, health_issues, health_suggestions, health_updated_at,
            created_at,
        ))
        self._conn.commit()
        self.touch_device(device_id)
        return {**plant, "id": plant_id, "image": main_image, "images": images}

    def update_plant(self, device_id: str, plant_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        fields = []
        values = []
        field_map = {
            "name": "name", "image": "image", "species": "species",
            "family": "family", "genus": "genus", "location": "location",
            "waterEveryDays": "water_every_days", "fertilizeEveryDays": "fertilize_every_days",
            "healthScore": "health_score", "healthStatus": "health_status",
            "healthUpdatedAt": "health_updated_at",
        }
        for api_key, db_key in field_map.items():
            if api_key in updates:
                fields.append(f"{db_key} = ?")
                values.append(updates[api_key])
        if "carePlan" in updates:
            fields.append("care_plan = ?")
            values.append(json.dumps(updates["carePlan"], ensure_ascii=False))
        if "healthIssues" in updates:
            fields.append("health_issues = ?")
            values.append(json.dumps(updates["healthIssues"], ensure_ascii=False))
        if "healthSuggestions" in updates:
            fields.append("health_suggestions = ?")
            values.append(json.dumps(updates["healthSuggestions"], ensure_ascii=False))
        fields.append("updated_at = datetime('now')")

        values.extend([device_id, plant_id])
        cur = self._conn.execute(
            f"UPDATE plants SET {', '.join(fields)} WHERE device_id = ? AND id = ?", values
        )
        self._conn.commit()
        return None if cur.rowcount == 0 else {"id": plant_id, **updates}

    def delete_plant(self, device_id: str, plant_id: str) -> bool:
        cur = self._conn.execute(
            "UPDATE plants SET archived = 1 WHERE device_id = ? AND id = ?", (device_id, plant_id)
        )
        self._conn.commit()
        return cur.rowcount > 0

    def delete_care_records_by_plant(self, device_id: str, plant_id: str) -> int:
        cur = self._conn.execute(
            "DELETE FROM care_records WHERE device_id = ? AND plant_id = ?",
            (device_id, plant_id),
        )
        self._conn.commit()
        return cur.rowcount

    def delete_health_snapshots_by_plant(self, device_id: str, plant_id: str) -> int:
        cur = self._conn.execute(
            "DELETE FROM health_snapshots WHERE device_id = ? AND plant_id = ?",
            (device_id, plant_id),
        )
        self._conn.commit()
        return cur.rowcount

    # ========== Care Records ==========

    def get_care_records(self, device_id: str) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM care_records WHERE device_id = ? ORDER BY timestamp DESC", (device_id,)
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["plantId"] = d.pop("plant_id", "")
            d["plantName"] = d.pop("plant_name", "")
            result.append(d)
        return result

    def add_care_record(self, device_id: str, record: Dict[str, Any]) -> Dict[str, Any]:
        self._conn.execute("""
            INSERT INTO care_records (device_id, plant_id, plant_name, action, timestamp, notes)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            device_id, record.get("plantId", ""), record.get("plantName", ""),
            record.get("action", ""), record.get("timestamp", datetime.now().isoformat()),
            record.get("notes", "")
        ))
        self._conn.commit()
        self.touch_device(device_id)
        return record

    # ========== Calendar Events ==========

    def get_calendar_events(self, device_id: str, start_date: str = "", end_date: str = "") -> List[Dict[str, Any]]:
        query = "SELECT * FROM calendar_events WHERE device_id = ?"
        params = [device_id]
        if start_date:
            query += " AND event_time >= ?"
            params.append(start_date)
        if end_date:
            query += " AND event_time <= ?"
            params.append(end_date + "T23:59:59")
        rows = self._conn.execute(query, params).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            for json_field in ["reminder_offsets", "completed_occurrences", "dismissed_occurrences"]:
                raw = d.get(json_field, "[]") or "[]"
                d[json_field] = json.loads(raw) if isinstance(raw, str) else raw
            d["repeatType"] = d.pop("repeat_type", "none")
            d["repeatInterval"] = d.pop("repeat_interval", 1)
            d["repeatEndDate"] = d.pop("repeat_end_date", None)
            d["eventTime"] = d.pop("event_time", "")
            d["plantId"] = d.pop("plant_id", "")
            d["plantName"] = d.pop("plant_name", "")
            d["sourceCarePlanId"] = d.pop("source_care_plan_id", "")
            d["durationMin"] = d.pop("duration_min", 30)
            d["completedOccurrences"] = d.pop("completed_occurrences", [])
            d["dismissedOccurrences"] = d.pop("dismissed_occurrences", [])
            d["status"] = d.pop("status", "active")
            d["archivedAt"] = d.pop("archived_at", None)
            result.append(d)
        return result

    def save_calendar_event(self, device_id: str, event: Dict[str, Any]) -> Dict[str, Any]:
        import uuid
        event_id = event.get("id") or f"evt_{uuid.uuid4().hex[:12]}"
        self._conn.execute("""
            INSERT OR REPLACE INTO calendar_events (id, device_id, title, event_time,
                repeat_type, repeat_interval, repeat_end_date, reminder_offsets,
                plant_id, plant_name, action, priority, notes, duration_min,
                source_care_plan_id, completed_occurrences, dismissed_occurrences,
                status, archived_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
        """, (
            event_id, device_id, event.get("title", ""),
            event.get("eventTime", "").replace("T", " "),
            event.get("repeatType", "none"), event.get("repeatInterval", 1),
            event.get("repeatEndDate"), json.dumps(event.get("reminderOffsets", []), ensure_ascii=False),
            event.get("plantId", ""), event.get("plantName", ""),
            event.get("action", ""), event.get("priority", "medium"),
            event.get("notes", ""), event.get("durationMin", 30),
            event.get("sourceCarePlanId", ""),
            json.dumps(event.get("completedOccurrences", []), ensure_ascii=False),
            json.dumps(event.get("dismissedOccurrences", []), ensure_ascii=False),
            event.get("status", "active"), event.get("archivedAt"),
        ))
        self._conn.commit()
        self.touch_device(device_id)
        return {**event, "id": event_id}

    def delete_calendar_event(self, device_id: str, event_id: str) -> bool:
        cur = self._conn.execute(
            "DELETE FROM calendar_events WHERE device_id = ? AND id = ?", (device_id, event_id)
        )
        self._conn.commit()
        return cur.rowcount > 0

    def delete_calendar_events_by_plant(self, device_id: str, plant_id: str) -> int:
        """删除某植物的所有日历事件，返回删除数量"""
        # 先记录日志再删除
        events = self._conn.execute(
            "SELECT id FROM calendar_events WHERE device_id = ? AND plant_id = ?",
            (device_id, plant_id)
        ).fetchall()
        for evt in events:
            self.add_calendar_log(device_id, evt["id"], "delete",
                                  f"植物 {plant_id} 被删除，级联删除日程")
        cur = self._conn.execute(
            "DELETE FROM calendar_events WHERE device_id = ? AND plant_id = ?",
            (device_id, plant_id)
        )
        self._conn.commit()
        return cur.rowcount

    def replace_all_calendar_events(self, device_id: str, events: List[Dict[str, Any]]) -> None:
        """替换某设备的所有日历事件（先删后插）"""
        self._conn.execute("DELETE FROM calendar_events WHERE device_id = ?", (device_id,))
        for event in events:
            self.save_calendar_event(device_id, event)
        self._conn.commit()

    # ========== Calendar Logs ==========

    def add_calendar_log(self, device_id: str, event_id: str, operation: str, detail: str = "") -> None:
        self._conn.execute(
            "INSERT INTO calendar_logs (device_id, event_id, operation, detail) VALUES (?, ?, ?, ?)",
            (device_id, event_id, operation, detail)
        )
        self._conn.commit()

    def get_calendar_logs(self, device_id: str, event_id: str = "") -> List[Dict[str, Any]]:
        if event_id:
            rows = self._conn.execute(
                "SELECT * FROM calendar_logs WHERE device_id = ? AND event_id = ? ORDER BY timestamp DESC LIMIT 50",
                (device_id, event_id)
            ).fetchall()
        else:
            rows = self._conn.execute(
                "SELECT * FROM calendar_logs WHERE device_id = ? ORDER BY timestamp DESC LIMIT 100",
                (device_id,)
            ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["eventId"] = d.pop("event_id", "")
            d["operation"] = d.get("operation", "")
            d["detail"] = d.get("detail", "")
            d["timestamp"] = d.get("timestamp", "")
            d["operator"] = "system"
            result.append(d)
        return result

    # ========== Sessions ==========

    def get_sessions(self, device_id: str) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM sessions WHERE device_id = ? ORDER BY created_at DESC", (device_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def create_session(self, device_id: str, session: Dict[str, Any]) -> Dict[str, Any]:
        import uuid
        sid = session.get("id") or f"session_{uuid.uuid4().hex[:12]}"
        now = datetime.now().isoformat()
        self._conn.execute(
            "INSERT INTO sessions (id, device_id, title, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
            (sid, device_id, session.get("title", "新对话"), now, now)
        )
        self._conn.commit()
        self.touch_device(device_id)
        return {**session, "id": sid, "created_at": now, "updated_at": now}

    def delete_session(self, device_id: str, session_id: str) -> bool:
        # 先删除 messages（子表）再删除 sessions（父表），避免外键约束冲突
        self._conn.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        cur = self._conn.execute(
            "DELETE FROM sessions WHERE device_id = ? AND id = ?", (device_id, session_id)
        )
        self._conn.commit()
        return cur.rowcount > 0

    # ========== Messages ==========

    def get_messages(self, session_id: str) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY timestamp ASC", (session_id,)
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["metadata"] = json.loads(d.get("metadata", "{}") or "{}")
            result.append(d)
        return result

    def add_message(self, session_id: str, msg: Dict[str, Any]) -> Dict[str, Any]:
        self._conn.execute(
            "INSERT INTO messages (session_id, role, content, metadata, timestamp) VALUES (?, ?, ?, ?, ?)",
            (session_id, msg.get("role", ""), msg.get("content", ""),
             json.dumps(msg.get("metadata", {}), ensure_ascii=False),
             msg.get("timestamp", datetime.now().isoformat()))
        )
        # 更新所属 session 的 updated_at
        self._conn.execute(
            "UPDATE sessions SET updated_at = datetime('now') WHERE id = ?", (session_id,)
        )
        self._conn.commit()
        return msg

    # ========== Reminders (deprecated — 使用 calendar_events + CareTaskService) ==========

    def get_reminders(self, device_id: str) -> List[Dict[str, Any]]:
        """已废弃：养护提醒改由 calendar_events 展开 + CareTaskService 提供"""
        import warnings
        warnings.warn("reminders 表已废弃，请使用 CareTaskService", DeprecationWarning, stacklevel=2)
        rows = self._conn.execute(
            "SELECT * FROM reminders WHERE device_id = ? AND dismissed = 0 ORDER BY created_at DESC", (device_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def save_reminder(self, device_id: str, reminder: Dict[str, Any]) -> Dict[str, Any]:
        """已废弃：请通过 calendar_event_service.create_event 创建日程"""
        import warnings
        warnings.warn("reminders 表已废弃，请使用 calendar_events", DeprecationWarning, stacklevel=2)
        import uuid
        rid = reminder.get("id") or f"rem_{uuid.uuid4().hex[:10]}"
        self._conn.execute("""
            INSERT OR REPLACE INTO reminders (id, device_id, type, message, plant_id, plant_name, done, dismissed)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (rid, device_id, reminder.get("type", ""), reminder.get("message", ""),
              reminder.get("plantId", ""), reminder.get("plantName", ""),
              reminder.get("done", 0), reminder.get("dismissed", 0)))
        self._conn.commit()
        return {**reminder, "id": rid}

    # ========== LTM ==========

    def get_ltm_feedback(self, device_id: str) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM ltm_feedback WHERE device_id = ? ORDER BY created_at DESC", (device_id,)
        ).fetchall()
        return [dict(r) for r in rows]

    def add_ltm_feedback(self, device_id: str, feedback: Dict[str, Any]) -> Dict[str, Any]:
        self._conn.execute(
            "INSERT INTO ltm_feedback (device_id, rule, why, how_to_apply, plant_name) VALUES (?, ?, ?, ?, ?)",
            (device_id, feedback.get("rule", ""), feedback.get("why", ""),
             feedback.get("howToApply", ""), feedback.get("plantName", ""))
        )
        self._conn.commit()
        return feedback

    # ========== Daily Logs ==========

    def get_daily_logs(self, device_id: str, limit: int = 30) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM daily_logs WHERE device_id = ? ORDER BY log_date DESC LIMIT ?", (device_id, limit)
        ).fetchall()
        return [dict(r) for r in rows]

    def add_daily_log(self, device_id: str, log_date: str, content: str) -> Dict[str, Any]:
        self._conn.execute(
            "INSERT INTO daily_logs (device_id, log_date, content) VALUES (?, ?, ?)",
            (device_id, log_date, content)
        )
        self._conn.commit()
        return {"device_id": device_id, "log_date": log_date, "content": content}

    # ========== Growth Records ==========

    def get_growth_records(self, device_id: str, plant_id: str) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM growth_records WHERE device_id = ? AND plant_id = ? ORDER BY timestamp DESC",
            (device_id, plant_id)
        ).fetchall()
        return [dict(r) for r in rows]

    def add_growth_record(self, device_id: str, plant_id: str, record: Dict[str, Any]) -> Dict[str, Any]:
        import uuid
        rid = record.get("id") or f"gr_{uuid.uuid4().hex[:10]}"
        self._conn.execute(
            "INSERT INTO growth_records (id, device_id, plant_id, timestamp, height_cm, leaf_count, notes, photo) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (rid, device_id, plant_id,
             record.get("timestamp", datetime.now().isoformat()),
             record.get("heightCm"), record.get("leafCount"),
             record.get("notes", ""), record.get("photo", ""))
        )
        self._conn.commit()
        self.touch_device(device_id)
        return {**record, "id": rid}

    # ========== Album Entries ==========

    def get_album_entries(self, device_id: str, plant_id: str) -> List[Dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT * FROM album_entries WHERE device_id = ? AND plant_id = ? ORDER BY timestamp DESC",
            (device_id, plant_id)
        ).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            for jf in ["health_issues", "health_suggestions", "auto_tags"]:
                raw = d.get(jf, "[]") or "[]"
                d[jf] = json.loads(raw) if isinstance(raw, str) else raw
            d["healthScore"] = d.pop("health_score", None)
            d["healthStatus"] = d.pop("health_status", None)
            d["heightCm"] = d.pop("height_cm", None)
            d["leafCount"] = d.pop("leaf_count", None)
            d["autoTags"] = d.pop("auto_tags", [])
            d["healthIssues"] = d.pop("health_issues", [])
            d["healthSuggestions"] = d.pop("health_suggestions", [])
            result.append(d)
        return result

    def add_album_entry(self, device_id: str, plant_id: str, entry: Dict[str, Any]) -> Dict[str, Any]:
        import uuid
        eid = entry.get("id") or f"alb_{uuid.uuid4().hex[:12]}"
        self._conn.execute(
            "INSERT INTO album_entries (id, device_id, plant_id, photo, timestamp, "
            "health_score, health_status, health_issues, health_suggestions, "
            "height_cm, leaf_count, auto_tags, notes) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (eid, device_id, plant_id,
             entry.get("photo", ""),
             entry.get("timestamp", datetime.now().isoformat()),
             entry.get("healthScore"), entry.get("healthStatus"),
             json.dumps(entry.get("healthIssues", []), ensure_ascii=False),
             json.dumps(entry.get("healthSuggestions", []), ensure_ascii=False),
             entry.get("heightCm"), entry.get("leafCount"),
             json.dumps(entry.get("autoTags", []), ensure_ascii=False),
             entry.get("notes", ""))
        )
        self._conn.commit()
        self.touch_device(device_id)
        return {**entry, "id": eid}

    def update_album_entry(self, device_id: str, plant_id: str, entry_id: str,
                           data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        fields = []
        values = []
        fm = {"heightCm": "height_cm", "leafCount": "leaf_count", "notes": "notes",
              "healthScore": "health_score", "healthStatus": "health_status"}
        json_fm = {"healthIssues": "health_issues", "healthSuggestions": "health_suggestions", "autoTags": "auto_tags"}
        for k, col in fm.items():
            if k in data:
                fields.append(f"{col} = ?")
                values.append(data[k])
        for k, col in json_fm.items():
            if k in data:
                fields.append(f"{col} = ?")
                values.append(json.dumps(data[k], ensure_ascii=False))
        if not fields:
            return None
        values.extend([device_id, plant_id, entry_id])
        cur = self._conn.execute(
            f"UPDATE album_entries SET {', '.join(fields)} WHERE device_id = ? AND plant_id = ? AND id = ?",
            values
        )
        self._conn.commit()
        return None if cur.rowcount == 0 else {"id": entry_id, **data}

    def delete_album_entry(self, device_id: str, plant_id: str, entry_id: str) -> bool:
        cur = self._conn.execute(
            "DELETE FROM album_entries WHERE device_id = ? AND plant_id = ? AND id = ?",
            (device_id, plant_id, entry_id)
        )
        self._conn.commit()
        return cur.rowcount > 0

    # ========== Device Preferences ==========

    def get_device_preferences(self, device_id: str) -> Dict[str, Any]:
        row = self._conn.execute(
            "SELECT * FROM device_preferences WHERE device_id = ?", (device_id,)
        ).fetchone()
        if row:
            d = dict(row)
            d["preferences"] = json.loads(d.get("preferences", "{}") or "{}")
            d["currentSessionId"] = d.pop("current_session_id", None)
            d["activePushes"] = json.loads(d.get("active_pushes", "[]") or "[]")
            d["indoorEnvironment"] = json.loads(d.get("indoor_environment", "{}") or "{}")
            d.pop("active_pushes", None)
            d.pop("indoor_environment", None)
            return d
        return {
            "device_id": device_id,
            "currentSessionId": None,
            "preferences": {},
            "activePushes": [],
            "indoorEnvironment": {},
        }

    def set_current_session(self, device_id: str, session_id: str) -> None:
        self.update_device_state(device_id, {"currentSessionId": session_id})

    def update_preferences(self, device_id: str, prefs: Dict[str, Any]) -> None:
        """兼容旧调用：仅更新 preferences / currentSessionId"""
        self.update_device_state(device_id, prefs)

    def update_device_state(self, device_id: str, state: Dict[str, Any]) -> None:
        """更新设备级状态（preferences、会话、推送、室内环境）"""
        existing = self.get_device_preferences(device_id)
        csid = state.get("currentSessionId", state.get("current_session_id"))
        if csid is not None:
            existing["currentSessionId"] = csid
        if "preferences" in state:
            existing["preferences"] = state["preferences"]
        if "activePushes" in state:
            existing["activePushes"] = state["activePushes"]
        if "indoorEnvironment" in state:
            existing["indoorEnvironment"] = state["indoorEnvironment"]

        self._conn.execute("""
            INSERT INTO device_preferences (
                device_id, current_session_id, preferences, active_pushes, indoor_environment
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(device_id) DO UPDATE SET
                current_session_id = excluded.current_session_id,
                preferences = excluded.preferences,
                active_pushes = excluded.active_pushes,
                indoor_environment = excluded.indoor_environment,
                updated_at = datetime('now')
        """, (
            device_id,
            existing.get("currentSessionId"),
            json.dumps(existing.get("preferences", {}), ensure_ascii=False),
            json.dumps(existing.get("activePushes", []), ensure_ascii=False),
            json.dumps(existing.get("indoorEnvironment", {}), ensure_ascii=False),
        ))
        self._conn.commit()

    # ========== Health Snapshots ==========

    def add_health_snapshot(self, device_id: str, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        import uuid
        snap_id = snapshot.get("id") or f"hs_{uuid.uuid4().hex[:12]}"
        created_at = snapshot.get("createdAt") or datetime.now().isoformat()
        self._conn.execute("""
            INSERT INTO health_snapshots (
                id, device_id, plant_id, health_score, health_status, source,
                issues, suggestions, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            snap_id, device_id, snapshot.get("plantId", ""),
            int(snapshot.get("healthScore", 80)),
            snapshot.get("healthStatus", "healthy"),
            snapshot.get("source", "health_check"),
            json.dumps(snapshot.get("issues", []), ensure_ascii=False),
            json.dumps(snapshot.get("suggestions", []), ensure_ascii=False),
            created_at,
        ))
        self._conn.commit()
        return {**snapshot, "id": snap_id, "createdAt": created_at}

    def get_health_snapshots_grouped(self, device_id: str, limit_per_plant: int = 50) -> Dict[str, List[Dict[str, Any]]]:
        """按 plant_id 分组返回设备下所有健康快照"""
        rows = self._conn.execute("""
            SELECT * FROM health_snapshots
            WHERE device_id = ?
            ORDER BY plant_id ASC, created_at ASC
        """, (device_id,)).fetchall()
        grouped: Dict[str, List[Dict[str, Any]]] = {}
        for r in rows:
            d = dict(r)
            pid = d.get("plant_id", "")
            if not pid:
                continue
            bucket = grouped.setdefault(pid, [])
            if len(bucket) >= limit_per_plant:
                continue
            bucket.append({
                "id": d["id"],
                "plantId": pid,
                "date": (d.get("created_at") or "")[:10],
                "healthScore": d.get("health_score", 80),
                "healthStatus": d.get("health_status", "healthy"),
                "source": d.get("source", "health_check"),
                "issues": json.loads(d.get("issues", "[]") or "[]"),
                "suggestions": json.loads(d.get("suggestions", "[]") or "[]"),
                "createdAt": d.get("created_at", ""),
            })
        return grouped

    def get_health_snapshots(self, device_id: str, plant_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        rows = self._conn.execute("""
            SELECT * FROM health_snapshots
            WHERE device_id = ? AND plant_id = ?
            ORDER BY created_at ASC
            LIMIT ?
        """, (device_id, plant_id, limit)).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            result.append({
                "id": d["id"],
                "plantId": d["plant_id"],
                "date": (d.get("created_at") or "")[:10],
                "healthScore": d.get("health_score", 80),
                "healthStatus": d.get("health_status", "healthy"),
                "source": d.get("source", "health_check"),
                "issues": json.loads(d.get("issues", "[]") or "[]"),
                "suggestions": json.loads(d.get("suggestions", "[]") or "[]"),
                "createdAt": d.get("created_at", ""),
            })
        return result

    # ========== Plant Photos (multi-photo support) ==========

    def add_plant_photo(self, device_id: str, plant_id: str, image_base64: str) -> Optional[Dict[str, Any]]:
        """为植物追加照片到 images 数组"""
        row = self._conn.execute(
            "SELECT images, image FROM plants WHERE device_id = ? AND id = ?",
            (device_id, plant_id)
        ).fetchone()
        if not row:
            return None
        images = json.loads(row["images"] or "[]")
        if not images and row["image"]:
            images = [row["image"]]
        images.append(image_base64)
        self._conn.execute(
            "UPDATE plants SET images = ?, image = ?, updated_at = datetime('now') WHERE device_id = ? AND id = ?",
            (json.dumps(images, ensure_ascii=False), image_base64, device_id, plant_id)
        )
        self._conn.commit()
        return {"id": plant_id, "image": image_base64, "images": images}

    def delete_plant_photo(self, device_id: str, plant_id: str, photo_index: int) -> Optional[Dict[str, Any]]:
        """删除植物的某张照片（按索引）"""
        row = self._conn.execute(
            "SELECT images, image FROM plants WHERE device_id = ? AND id = ?",
            (device_id, plant_id)
        ).fetchone()
        if not row:
            return None
        images = json.loads(row["images"] or "[]")
        if not images and row["image"]:
            images = [row["image"]]
        if not (0 <= photo_index < len(images)):
            return None
        removed = images.pop(photo_index)
        new_main = images[-1] if images else ""
        self._conn.execute(
            "UPDATE plants SET images = ?, image = ?, updated_at = datetime('now') WHERE device_id = ? AND id = ?",
            (json.dumps(images, ensure_ascii=False), new_main, device_id, plant_id)
        )
        self._conn.commit()
        return {"id": plant_id, "image": new_main, "images": images}

    # ========== Plant Search ==========

    def get_plant_by_name(self, device_id: str, name: str) -> Optional[Dict[str, Any]]:
        """按名称模糊匹配植物"""
        if not name:
            return None
        rows = self._conn.execute(
            "SELECT * FROM plants WHERE device_id = ? AND archived = 0", (device_id,)
        ).fetchall()
        name_lower = name.strip().lower()
        for r in rows:
            p = dict(r)
            p_name = (p.get("name") or "").strip().lower()
            if p_name == name_lower:
                return self._plant_row_to_dict(p)
        for r in rows:
            p = dict(r)
            p_name = (p.get("name") or "").strip().lower()
            if name_lower in p_name:
                return self._plant_row_to_dict(p)
        return None

    @staticmethod
    def _plant_row_to_dict(r: Dict[str, Any]) -> Dict[str, Any]:
        """将数据库行转换为 API 格式"""
        d = dict(r)
        d["carePlan"] = json.loads(d.pop("care_plan", "{}") or "{}")
        d["waterEveryDays"] = d.pop("water_every_days", 7)
        d["fertilizeEveryDays"] = d.pop("fertilize_every_days", 30)
        d["healthScore"] = d.pop("health_score", 80)
        d["healthStatus"] = d.pop("health_status", None) or "healthy"
        d["healthIssues"] = json.loads(d.pop("health_issues", "[]") or "[]")
        d["healthSuggestions"] = json.loads(d.pop("health_suggestions", "[]") or "[]")
        d["healthUpdatedAt"] = d.pop("health_updated_at", None)
        d["addedAt"] = d.pop("created_at", "") or ""
        d["updatedAt"] = d.pop("updated_at", "") or d["addedAt"]
        d["images"] = json.loads(d.get("images", "[]") or "[]")
        if not d["images"] and d.get("image"):
            d["images"] = [d["image"]]
        d.pop("archived", None)
        d.pop("device_id", None)
        d.pop("genus", None)
        return d

    # ========== Sessions (extended) ==========

    def get_session_with_messages(self, device_id: str, session_id: str) -> Optional[Dict[str, Any]]:
        """获取单个会话详情（含消息列表）"""
        row = self._conn.execute(
            "SELECT * FROM sessions WHERE device_id = ? AND id = ?", (device_id, session_id)
        ).fetchone()
        if not row:
            return None
        session = dict(row)
        msg_rows = self._conn.execute(
            "SELECT * FROM messages WHERE session_id = ? ORDER BY timestamp ASC", (session_id,)
        ).fetchall()
        session["messages"] = []
        for mr in msg_rows:
            md = dict(mr)
            meta = json.loads(md.get("metadata", "{}") or "{}")
            # 将 metadata 中的字段展平到消息顶层，前端才能渲染卡片和图片
            if isinstance(meta, dict):
                for key in ("image", "plantInfo", "carePlan", "weatherInfo",
                           "weatherImpact", "extra", "diagnosis", "diagnosisPrompt",
                           "plantId", "plantName", "autoTag"):
                    if key in meta and meta[key]:
                        md[key] = meta[key]
                # 展平 extra 中的字段
                extra = meta.get("extra", {})
                if isinstance(extra, dict):
                    for k, v in extra.items():
                        if k not in md:
                            md[k] = v
            md["metadata"] = meta
            session["messages"].append(md)
        return session

    # ========== Messages (aggregated) ==========

    def get_all_messages(self, device_id: str) -> List[Dict[str, Any]]:
        """获取设备所有会话的所有消息（按时间排序）"""
        rows = self._conn.execute("""
            SELECT m.* FROM messages m
            JOIN sessions s ON m.session_id = s.id
            WHERE s.device_id = ?
            ORDER BY m.timestamp ASC
        """, (device_id,)).fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["metadata"] = json.loads(d.get("metadata", "{}") or "{}")
            result.append(d)
        return result

    # ========== Utility ==========

    def get_device_summary(self, device_id: str) -> Dict[str, Any]:
        plants = self.get_plants(device_id)
        records = self.get_care_records(device_id)
        events = self.get_calendar_events(device_id)
        return {
            "device_id": device_id,
            "plant_count": len(plants),
            "record_count": len(records),
            "event_count": len(events),
        }

    def close(self):
        if self._conn:
            self._conn.close()


# 模块级单例
db_service = DatabaseService()
