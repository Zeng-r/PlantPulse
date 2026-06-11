"""
知识库更新服务 - 自动从对话和记忆中提取养护知识并更新知识库
参考PPT幻灯片11：知识库每日更新计划

功能：
1. 从用户反馈记忆中提取有效的养护知识
2. 从MEMORY.md养护经验中提取植物养护模式
3. 自动更新CareAdviceService的知识库
4. 持久化新增知识到知识库JSON文件
5. 知识去重和验证
"""

import os
import json
import re
from typing import Dict, Any, List, Optional
from datetime import datetime
from collections import Counter


class KnowledgeUpdateService:
    """知识库更新服务"""

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        self.knowledge_file = os.path.join(os.path.dirname(base_dir), "knowledge_base", "learned_knowledge.json")
        self._ensure_dirs()

    def _ensure_dirs(self):
        os.makedirs(os.path.dirname(self.knowledge_file), exist_ok=True)

    # ==================== 知识库读写 ====================

    def load_learned_knowledge(self) -> Dict[str, Any]:
        """加载学习到的知识库"""
        if os.path.exists(self.knowledge_file):
            with open(self.knowledge_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {
            "plants": {},
            "rules": [],
            "last_updated": None,
            "version": 1,
        }

    def save_learned_knowledge(self, knowledge: Dict[str, Any]):
        """保存学习到的知识库"""
        knowledge["last_updated"] = datetime.now().isoformat()
        knowledge["version"] = knowledge.get("version", 1) + 1
        with open(self.knowledge_file, "w", encoding="utf-8") as f:
            json.dump(knowledge, f, ensure_ascii=False, indent=2)

    # ==================== 从反馈记忆提取知识 ====================

    def extract_from_feedback(
        self,
        feedback_memories: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        从反馈记忆中提取养护规则
        反馈记忆格式: {rule, why, howToApply, plant, source}

        Returns:
            提取的知识规则列表
        """
        rules = []
        for fb in feedback_memories:
            if fb.get("status") != "active":
                continue

            rule_text = fb.get("rule", "")
            why_text = fb.get("why", "")
            how_apply = fb.get("howToApply", "")
            plant = fb.get("plant", "通用")

            if not rule_text:
                continue

            knowledge_rule = self._parse_rule_to_knowledge(
                rule_text, why_text, how_apply, plant
            )
            if knowledge_rule:
                rules.append(knowledge_rule)

        return rules

    def _parse_rule_to_knowledge(
        self,
        rule: str,
        why: str,
        how_apply: str,
        plant: str,
    ) -> Optional[Dict[str, Any]]:
        """将反馈规则解析为结构化知识"""
        knowledge = {
            "plant": plant if plant != "通用" else None,
            "source": "user_feedback",
            "original_rule": rule[:150],
            "why": why[:200],
            "how_to_apply": how_apply[:200],
            "confidence": 0.7,
            "created_at": datetime.now().isoformat(),
        }

        water_pattern = re.search(
            r'(?:不要|别|不能|不可)\s*(?:每天|天天|一直)\s*浇水', rule
        )
        if water_pattern:
            knowledge["type"] = "watering_rule"
            knowledge["action"] = "avoid_overwatering"
            knowledge["confidence"] = 0.9
            return knowledge

        freq_match = re.search(
            r'(\d+)\s*(?:天|日)\s*(?:浇|浇水|一次)', rule
        )
        if freq_match:
            knowledge["type"] = "watering_frequency"
            knowledge["action"] = "water_every_n_days"
            knowledge["value"] = int(freq_match.group(1))
            knowledge["confidence"] = 0.8
            return knowledge

        light_match = re.search(
            r'(散射光|半阴|直射光|充足光照|明亮散射光|避免暴晒)', rule
        )
        if light_match:
            knowledge["type"] = "light_preference"
            knowledge["action"] = "light_requirement"
            knowledge["value"] = light_match.group(1)
            knowledge["confidence"] = 0.8
            return knowledge

        knowledge["type"] = "general_rule"
        return knowledge

    # ==================== 从MEMORY.md提取知识 ====================

    def extract_from_memory_index(
        self,
        memory_index_content: str,
    ) -> List[Dict[str, Any]]:
        """从MEMORY.md索引中提取养护模式"""
        rules = []
        plant_pattern = re.compile(
            r'(绿萝|吊兰|多肉|仙人掌|月季|玫瑰|兰花|君子兰|发财树|富贵竹|'
            r'文竹|芦荟|虎皮兰|龟背竹|常春藤|橡皮树|茉莉花|栀子花|仙客来|长寿花)'
        )

        current_section = ""
        for line in memory_index_content.split("\n"):
            stripped = line.strip()
            if stripped.startswith("## "):
                current_section = stripped[3:].strip()
                continue

            if current_section != "养护经验":
                continue

            if not stripped.startswith("- "):
                continue

            entry = stripped[2:]
            plant_match = plant_pattern.search(entry)
            if not plant_match:
                continue

            plant_name = plant_match.group(1)
            knowledge = {
                "plant": plant_name,
                "source": "memory_index",
                "type": "care_experience",
                "original_rule": entry[:150],
                "confidence": 0.6,
                "created_at": datetime.now().isoformat(),
            }

            if "浇水" in entry:
                knowledge["action"] = "watering_experience"
            elif "施肥" in entry:
                knowledge["action"] = "fertilizing_experience"
            elif "光照" in entry or "阳光" in entry:
                knowledge["action"] = "light_experience"
            elif "症状" in entry or "发黄" in entry or "烂根" in entry:
                knowledge["action"] = "health_experience"
                knowledge["type"] = "health_pattern"
            else:
                knowledge["action"] = "general_experience"

            rules.append(knowledge)

        return rules

    # ==================== 从对话历史提取知识 ====================

    def extract_from_conversations(
        self,
        conversation_history: List[Dict[str, Any]],
        recent_days: int = 7,
    ) -> List[Dict[str, Any]]:
        """
        从最近对话中提取养护知识
        关注用户确认或纠正的养护建议
        """
        from datetime import timedelta
        cutoff = datetime.now() - timedelta(days=recent_days)
        rules = []

        for i, msg in enumerate(conversation_history):
            ts = msg.get("timestamp", "")
            if not ts:
                continue
            try:
                msg_time = datetime.fromisoformat(ts)
            except ValueError:
                continue
            if msg_time < cutoff:
                continue

            if msg.get("role") != "assistant":
                continue

            content = msg.get("content", "")
            if not content:
                continue

            knowledge = self._extract_knowledge_from_response(content)
            if knowledge:
                rules.extend(knowledge)

        return rules

    def _extract_knowledge_from_response(self, response: str) -> List[Dict[str, Any]]:
        """从LLM回复中提取可学习的养护知识"""
        rules = []
        plant_pattern = re.compile(
            r'(绿萝|吊兰|多肉|仙人掌|月季|发财树|富贵竹|芦荟|虎皮兰|龟背竹|仙客来|长寿花)'
        )

        water_match = re.search(
            r'(?:每|每隔)\s*(\d+)\s*(?:天|日)\s*浇水', response
        )
        if water_match:
            plant_match = plant_pattern.search(response)
            rules.append({
                "plant": plant_match.group(1) if plant_match else None,
                "source": "llm_response",
                "type": "watering_frequency",
                "action": "water_every_n_days",
                "value": int(water_match.group(1)),
                "original_rule": f"每{water_match.group(1)}天浇水",
                "confidence": 0.6,
                "created_at": datetime.now().isoformat(),
            })

        light_keywords = {
            "散射光": "indirect_light",
            "半阴": "partial_shade",
            "充足光照": "full_sun",
            "直射光": "direct_sun",
            "避免暴晒": "avoid_direct_sun",
        }
        for kw, action in light_keywords.items():
            if kw in response:
                plant_match = plant_pattern.search(response)
                rules.append({
                    "plant": plant_match.group(1) if plant_match else None,
                    "source": "llm_response",
                    "type": "light_preference",
                    "action": action,
                    "value": kw,
                    "original_rule": f"光照: {kw}",
                    "confidence": 0.5,
                    "created_at": datetime.now().isoformat(),
                })
                break

        return rules[:3]

    # ==================== 知识合并与去重 ====================

    def merge_knowledge(
        self,
        existing: Dict[str, Any],
        new_rules: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        将新提取的知识合并到知识库
        去重策略：同plant+action+value视为重复，保留置信度更高的
        """
        existing_rules = existing.get("rules", [])

        def rule_key(r):
            return (r.get("plant"), r.get("action"), str(r.get("value", "")))

        existing_map = {}
        for r in existing_rules:
            key = rule_key(r)
            existing_map[key] = r

        added = 0
        updated = 0
        for new_rule in new_rules:
            key = rule_key(new_rule)
            if key in existing_map:
                old = existing_map[key]
                if new_rule.get("confidence", 0) > old.get("confidence", 0):
                    existing_map[key] = new_rule
                    updated += 1
            else:
                existing_map[key] = new_rule
                added += 1

        existing["rules"] = list(existing_map.values())
        existing["stats"] = {
            "total_rules": len(existing["rules"]),
            "added": added,
            "updated": updated,
        }

        return existing

    # ==================== 更新CareAdviceService知识库 ====================

    def update_care_advice_kb(
        self,
        knowledge: Dict[str, Any],
        care_advice_service: Any,
    ) -> Dict[str, Any]:
        """
        将学习到的知识应用到CareAdviceService
        优先级：用户反馈 > 记忆索引 > LLM回复
        """
        updated_plants = {}

        for rule in knowledge.get("rules", []):
            plant = rule.get("plant")
            if not plant or plant == "通用":
                continue

            if plant not in care_advice_service.knowledge_base:
                continue

            profile = care_advice_service.knowledge_base[plant]
            rule_type = rule.get("type")
            value = rule.get("value")
            confidence = rule.get("confidence", 0)

            if confidence < 0.8:
                continue

            if rule_type == "watering_frequency" and isinstance(value, int):
                if 1 <= value <= 30:
                    profile["water_days"] = value
                    updated_plants[plant] = updated_plants.get(plant, [])
                    updated_plants[plant].append(f"浇水周期调整为{value}天")

            elif rule_type == "light_preference" and isinstance(value, str):
                profile["light"] = value
                updated_plants[plant] = updated_plants.get(plant, [])
                updated_plants[plant].append(f"光照调整为{value}")

        return {
            "updated_plants": updated_plants,
            "total_updates": sum(len(v) for v in updated_plants.values()),
        }

    # ==================== 完整更新流程 ====================

    async def run_knowledge_update(
        self,
        feedback_memories: List[Dict[str, Any]],
        memory_index_content: str,
        conversation_history: List[Dict[str, Any]],
        care_advice_service: Any = None,
    ) -> Dict[str, Any]:
        """执行完整的知识库更新流程"""
        rules_from_feedback = self.extract_from_feedback(feedback_memories)
        rules_from_memory = self.extract_from_memory_index(memory_index_content)
        rules_from_conversation = self.extract_from_conversations(conversation_history)

        all_new_rules = rules_from_feedback + rules_from_memory + rules_from_conversation

        knowledge = self.load_learned_knowledge()
        knowledge = self.merge_knowledge(knowledge, all_new_rules)
        self.save_learned_knowledge(knowledge)

        kb_update_result = {}
        if care_advice_service:
            kb_update_result = self.update_care_advice_kb(knowledge, care_advice_service)

        return {
            "new_rules_count": len(all_new_rules),
            "from_feedback": len(rules_from_feedback),
            "from_memory": len(rules_from_memory),
            "from_conversation": len(rules_from_conversation),
            "total_rules": len(knowledge.get("rules", [])),
            "kb_update": kb_update_result,
        }

    async def run_knowledge_update_all_devices(
        self,
        device_ids: List[str],
        ltm_service: Any,
        memory_service: Any,
        care_advice_service: Any = None,
    ) -> Dict[str, Dict[str, Any]]:
        """对所有设备执行知识库更新"""
        results = {}
        for device_id in device_ids:
            try:
                feedbacks = await ltm_service.get_feedback_memories(device_id)
                memory_index = await ltm_service.get_memory_index(device_id)
                memory = await memory_service.get_memory(device_id)
                history = await memory_service.get_conversation_history(device_id, limit=50)

                result = await self.run_knowledge_update(
                    feedback_memories=feedbacks,
                    memory_index_content=memory_index,
                    conversation_history=history,
                    care_advice_service=care_advice_service,
                )
                results[device_id] = result
            except Exception as e:
                results[device_id] = {"status": "error", "error": str(e)}

        return results
