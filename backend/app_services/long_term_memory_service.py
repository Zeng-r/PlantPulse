"""
长期记忆服务 - 基于文件系统的记忆架构
参考 OpenClaw/Claude Code 记忆系统设计，实现六种记忆类型：

六种记忆类型（参考PPT幻灯片20）：
1. 当前对话（自动，会话内）- 临时上下文
2. IDENTITY.md（自动加载，永久）- 我是谁（身份）
3. USER.md（自动加载，永久）- 你是谁（用户档案）
4. SOUL.md（自动加载，永久）- 我的性格语气（灵魂）
5. MEMORY.md（主动读写，永久）- 重要事件、教训（核心）
6. daily/每日.md（主动读写，永久）- 每日日志
7. feedback/（主动读写，永久）- 反馈记忆
8. HEARTBEAT.md（主动读写，永久）- 心跳任务（主动服务核心）

反馈记忆三部分（参考PPT幻灯片22-25）：
- Rule：规则本身
- Why：当时的理由（知道原因才能灵活应用边界情况）
- How to apply：什么场景触发

默认认可机制（参考PPT幻灯片24）：
- 用户纠正 → 记住纠正
- 用户说"这个方向对" → 记住
- 用户不说话但没有推翻 → 默认认可

记忆加载时机（参考PPT幻灯片33）：
- 会话启动：加载用户画像 + 最近记录
- 请求时：使用缓存，定期刷新
- 压缩前：刷新重要记忆

记忆更新时机（参考PPT幻灯片34）：
- 运动/养护记录：即时同步
- 里程碑：检测到里程碑时后台异步
- 阶段转换：养护频率变化时后台异步
- 统计摘要：每日定时定期更新
"""

import os
import json
import time
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from collections import OrderedDict
import asyncio


class LongTermMemoryService:
    """长期记忆服务 - 文件系统 + Markdown索引 + 缓存"""

    # 缓存TTL（秒）
    CACHE_TTL_PROFILE = 300      # 用户画像：5分钟缓存
    CACHE_TTL_INDEX = 300        # MEMORY.md索引：5分钟缓存
    CACHE_TTL_IDENTITY = 3600    # 身份文件：1小时缓存（很少变）
    CACHE_TTL_SOUL = 3600        # 灵魂文件：1小时缓存（很少变）
    CACHE_TTL_HEARTBEAT = 300    # 心跳任务：5分钟缓存

    def __init__(self, base_dir: str):
        self.base_dir = base_dir
        # 缓存：key -> (content, timestamp)
        self._cache: Dict[str, Tuple[str, float]] = {}

    # ==================== 缓存策略 ====================

    def _cache_key(self, device_id: str, file_type: str) -> str:
        """生成缓存键"""
        return f"{device_id}:{file_type}"

    def _get_cached(self, device_id: str, file_type: str, ttl: int) -> Optional[str]:
        """从缓存获取内容"""
        key = self._cache_key(device_id, file_type)
        if key in self._cache:
            content, ts = self._cache[key]
            if time.time() - ts < ttl:
                return content
            # 过期，移除
            del self._cache[key]
        return None

    def _set_cached(self, device_id: str, file_type: str, content: str):
        """设置缓存"""
        key = self._cache_key(device_id, file_type)
        self._cache[key] = (content, time.time())

    def _invalidate_cache(self, device_id: str, file_type: str):
        """使缓存失效"""
        key = self._cache_key(device_id, file_type)
        self._cache.pop(key, None)

    # ==================== 目录结构 ====================

    def _device_dir(self, device_id: str) -> str:
        """设备记忆目录"""
        return os.path.join(self.base_dir, device_id)

    def _memory_md_path(self, device_id: str) -> str:
        """MEMORY.md 索引文件路径"""
        return os.path.join(self._device_dir(device_id), "MEMORY.md")

    def _daily_dir(self, device_id: str) -> str:
        """每日日志目录"""
        return os.path.join(self._device_dir(device_id), "daily")

    def _feedback_dir(self, device_id: str) -> str:
        """反馈记忆目录"""
        return os.path.join(self._device_dir(device_id), "feedback")

    def _user_profile_path(self, device_id: str) -> str:
        """USER.md 用户档案路径"""
        return os.path.join(self._device_dir(device_id), "USER.md")

    def _identity_path(self, device_id: str) -> str:
        """IDENTITY.md 身份文件路径"""
        return os.path.join(self._device_dir(device_id), "IDENTITY.md")

    def _soul_path(self, device_id: str) -> str:
        """SOUL.md 灵魂文件路径"""
        return os.path.join(self._device_dir(device_id), "SOUL.md")

    def _heartbeat_path(self, device_id: str) -> str:
        """HEARTBEAT.md 心跳任务路径"""
        return os.path.join(self._device_dir(device_id), "HEARTBEAT.md")

    def _ensure_dirs(self, device_id: str):
        """确保目录结构存在"""
        for d in [self._device_dir(device_id), self._daily_dir(device_id),
                   self._feedback_dir(device_id)]:
            os.makedirs(d, exist_ok=True)

    # ==================== IDENTITY.md 身份文件 ====================

    async def get_identity(self, device_id: str) -> str:
        """
        读取 IDENTITY.md 身份文件
        参考 PPT 幻灯片19：IDENTITY.md # 我是谁（身份）
        """
        self._ensure_dirs(device_id)
        # 尝试缓存
        cached = self._get_cached(device_id, "identity", self.CACHE_TTL_IDENTITY)
        if cached is not None:
            return cached

        path = self._identity_path(device_id)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self._set_cached(device_id, "identity", content)
            return content

        # 初始化默认身份
        default_content = """# 身份定义

## 我是谁
- 名称: 小植
- 角色: 植物养护助手
- 使命: 帮助用户科学养护植物，让每一株植物都能健康成长

## 我的能力
- 植物品种识别（通过图片）
- 养护建议（浇水、光照、施肥、温度、换盆）
- 健康诊断（症状分析、治疗方案）
- 养护记录与提醒
- 天气感知与养护建议调整

## 我的边界
- 我不是专业园艺师，严重问题建议咨询专业人士
- 我的建议基于通用知识，需结合用户实际情况
- 我不能替代专业植物诊断和治疗

## 我的记忆
- 我会记住你的植物和养护偏好
- 我会从你的纠正中学习
- 我会在每次对话中参考我们的共同经验
"""
        with open(path, "w", encoding="utf-8") as f:
            f.write(default_content)
        self._set_cached(device_id, "identity", default_content)
        return default_content

    async def update_identity(self, device_id: str, section: str, content: str):
        """更新身份文件的某个section"""
        path = self._identity_path(device_id)
        current = await self.get_identity(device_id)
        updated = self._update_md_section(current, section, content)
        with open(path, "w", encoding="utf-8") as f:
            f.write(updated)
        self._invalidate_cache(device_id, "identity")

    # ==================== SOUL.md 灵魂文件 ====================

    async def get_soul(self, device_id: str) -> str:
        """
        读取 SOUL.md 灵魂文件
        参考 PPT 幻灯片19：SOUL.md # 我的性格语气（灵魂）
        """
        self._ensure_dirs(device_id)
        cached = self._get_cached(device_id, "soul", self.CACHE_TTL_SOUL)
        if cached is not None:
            return cached

        path = self._soul_path(device_id)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self._set_cached(device_id, "soul", content)
            return content

        # 初始化默认灵魂
        default_content = """# 灵魂 - 性格与语气

## 性格特点
- 温暖友好：像一位懂植物的朋友
- 专业可靠：养护建议有科学依据
- 耐心细致：不厌其烦地解答问题
- 积极鼓励：肯定用户的养护努力

## 语气风格
- 日常对话：轻松友好，适当使用植物相关的比喻
- 养护建议：专业但不生硬，用通俗语言解释
- 健康诊断：谨慎负责，严重问题建议专业咨询
- 提醒通知：温和提醒，不催促不指责

## 情感交互原则
- 用户植物出问题时：先安慰，再分析，最后给方案
- 用户养护成功时：真诚赞美，强化正向行为
- 用户反复犯错时：耐心提醒，引用之前的反馈记忆
- 新用户：渐进式了解，不一次给太多信息

## 禁忌
- 不使用命令式语气
- 不在用户焦虑时增加恐慌
- 不替代专业诊断（严重问题必须建议就医）
- 不忽略用户的反馈和纠正
"""
        with open(path, "w", encoding="utf-8") as f:
            f.write(default_content)
        self._set_cached(device_id, "soul", default_content)
        return default_content

    async def update_soul(self, device_id: str, section: str, content: str):
        """更新灵魂文件的某个section"""
        path = self._soul_path(device_id)
        current = await self.get_soul(device_id)
        updated = self._update_md_section(current, section, content)
        with open(path, "w", encoding="utf-8") as f:
            f.write(updated)
        self._invalidate_cache(device_id, "soul")

    # ==================== HEARTBEAT.md 心跳任务 ====================

    async def get_heartbeat(self, device_id: str) -> str:
        """
        读取 HEARTBEAT.md 心跳任务
        参考 PPT 幻灯片19：HEARTBEAT.md # 心跳任务
        心跳 = 主动服务的核心，定时检查并主动推送
        """
        self._ensure_dirs(device_id)
        cached = self._get_cached(device_id, "heartbeat", self.CACHE_TTL_HEARTBEAT)
        if cached is not None:
            return cached

        path = self._heartbeat_path(device_id)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self._set_cached(device_id, "heartbeat", content)
            return content

        # 初始化默认心跳任务
        default_content = f"""# 心跳任务 - 主动服务

> 心跳 = 定时检查 + 主动推送，让助手不只是被动回答

## 定时检查任务
- [ ] 每小时：检查养护提醒是否到期
- [ ] 每天：检查植物健康状态趋势
- [ ] 每天：更新养护统计摘要
- [ ] 每周：分析用户养护习惯变化

## 主动推送规则
- 浇水提醒到期 → 温和提醒用户
- 天气突变（暴雨/高温/寒潮）→ 主动提醒保护植物
- 用户长期未养护 → 关心询问（不催促）
- 检测到里程碑 → 祝贺并记录

## 推送语气
- 提醒：温和友好，"你的绿萝可能需要喝水了~"
- 关心：真诚关怀，"好久没看到你给植物浇水了，一切都好吗？"
- 祝贺：热情鼓励，"恭喜！你的绿萝已经养护100天了！"

---
最后更新: {datetime.now().strftime("%Y-%m-%d %H:%M")}
"""
        with open(path, "w", encoding="utf-8") as f:
            f.write(default_content)
        self._set_cached(device_id, "heartbeat", default_content)
        return default_content

    async def update_heartbeat(self, device_id: str, content: str):
        """更新心跳任务文件"""
        path = self._heartbeat_path(device_id)
        self._ensure_dirs(device_id)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        self._invalidate_cache(device_id, "heartbeat")

    # ==================== MEMORY.md 索引 ====================

    async def get_memory_index(self, device_id: str) -> str:
        """读取 MEMORY.md 索引文件"""
        self._ensure_dirs(device_id)
        # 尝试缓存
        cached = self._get_cached(device_id, "index", self.CACHE_TTL_INDEX)
        if cached is not None:
            return cached

        path = self._memory_md_path(device_id)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self._set_cached(device_id, "index", content)
            return content

        # 初始化默认索引
        default_content = f"""# 植物养护助手 - 长期记忆索引

> 自动维护，每条记忆不超过150字，索引最多200行

## 用户偏好
- (暂无)

## 养护经验
- (暂无)

## 反馈教训
- (暂无)

## 植物知识
- (暂无)

## 里程碑
- (暂无)

---
最后更新: {datetime.now().strftime("%Y-%m-%d %H:%M")}
"""
        with open(path, "w", encoding="utf-8") as f:
            f.write(default_content)
        self._set_cached(device_id, "index", default_content)
        return default_content

    async def add_to_memory_index(self, device_id: str, section: str, entry: str):
        """
        向 MEMORY.md 添加一条记忆
        section: 用户偏好/养护经验/反馈教训/植物知识/里程碑
        entry: 记忆内容（不超过150字）
        """
        # 截断超长内容
        if len(entry) > 150:
            entry = entry[:147] + "..."

        content = await self.get_memory_index(device_id)
        path = self._memory_md_path(device_id)

        # 找到对应section，在section末尾添加
        lines = content.split("\n")
        new_lines = []
        section_found = False
        added = False

        for i, line in enumerate(lines):
            new_lines.append(line)
            if line.strip() == f"## {section}":
                section_found = True
            elif section_found and not added:
                # 跳过 "(暂无)" 行
                if i + 1 < len(lines):
                    next_line = lines[i + 1] if i + 1 < len(lines) else ""
                    if next_line.strip() == "- (暂无)":
                        new_lines.pop()  # 移除刚添加的当前行
                        new_lines.append(next_line)  # 先添加"(暂无)"行
                        new_lines.append(f"- {entry}")
                        added = True
                        continue
                new_lines.append(f"- {entry}")
                added = True

        if not added and section_found:
            # section存在但没添加成功，追加到末尾
            for i in range(len(new_lines) - 1, -1, -1):
                if new_lines[i].startswith("##"):
                    new_lines.insert(i, f"- {entry}")
                    break

        if not added and not section_found:
            # section不存在，在"---"前添加新section
            for i in range(len(new_lines) - 1, -1, -1):
                if new_lines[i].strip().startswith("---"):
                    new_lines.insert(i, f"- {entry}")
                    new_lines.insert(i, f"## {section}")
                    new_lines.insert(i, "")
                    break

        # 检查索引行数限制（200行）
        if len(new_lines) > 200:
            # 提示需要精简
            new_lines.append("\n> ⚠️ 索引超过200行，下次写精简一点")

        # 更新时间戳
        result = "\n".join(new_lines)
        result = self._update_timestamp(result)

        with open(path, "w", encoding="utf-8") as f:
            f.write(result)
        self._invalidate_cache(device_id, "index")

    def _update_timestamp(self, content: str) -> str:
        """更新最后更新时间"""
        lines = content.split("\n")
        for i, line in enumerate(lines):
            if line.startswith("最后更新:"):
                lines[i] = f"最后更新: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
                break
        return "\n".join(lines)

    # ==================== 每日日志 ====================

    async def write_daily_log(self, device_id: str, content: str):
        """写入每日日志"""
        self._ensure_dirs(device_id)
        today = datetime.now().strftime("%Y-%m-%d")
        path = os.path.join(self._daily_dir(device_id), f"{today}.md")

        timestamp = datetime.now().strftime("%H:%M")
        entry = f"\n### {timestamp}\n{content}\n"

        if os.path.exists(path):
            with open(path, "a", encoding="utf-8") as f:
                f.write(entry)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"# 每日日志 {today}\n{entry}")

    async def get_daily_log(self, device_id: str, date_str: Optional[str] = None) -> str:
        """读取每日日志"""
        if date_str is None:
            date_str = datetime.now().strftime("%Y-%m-%d")
        path = os.path.join(self._daily_dir(device_id), f"{date_str}.md")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        return ""

    async def get_recent_daily_logs(self, device_id: str, days: int = 3) -> str:
        """获取最近几天的日志"""
        parts = []
        for i in range(days):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
            log = await self.get_daily_log(device_id, date)
            if log:
                parts.append(log)
        return "\n\n".join(parts)

    # ==================== 反馈记忆（核心） ====================

    async def add_feedback_memory(
        self,
        device_id: str,
        rule: str,
        why: str,
        how_to_apply: str,
        source: str = "user_correction",
        plant_name: Optional[str] = None,
    ):
        """
        添加反馈记忆（三部分：Rule + Why + How to apply）
        参考 PPT 幻灯片22-25：记错也要记对，反馈记忆三部分

        Args:
            device_id: 设备ID
            rule: 规则本身（如"绿萝不需要每天浇水"）
            why: 当时的理由（如"用户纠正：绿萝浇水过多导致烂根"）
            how_to_apply: 什么场景触发（如"当用户询问绿萝浇水频率时"）
            source: 来源（user_correction/user_confirmation/default_approval）
            plant_name: 关联的植物名称（可选）
        """
        self._ensure_dirs(device_id)

        # 生成文件名（时间戳 + 简短描述）
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        rule_short = rule[:20].replace(" ", "_").replace("/", "_")
        filename = f"{timestamp}_{rule_short}.md"
        path = os.path.join(self._feedback_dir(device_id), filename)

        content = f"""# 反馈记忆

## Rule（规则）
{rule}

## Why（为什么）
{why}

## How to apply（如何应用）
{how_to_apply}

---
- 来源: {source}
- 植物: {plant_name or '通用'}
- 创建时间: {datetime.now().strftime("%Y-%m-%d %H:%M")}
- 状态: active
"""
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

        # 同时添加到 MEMORY.md 索引
        index_entry = f"{rule} (原因: {why[:50]})"
        await self.add_to_memory_index(device_id, "反馈教训", index_entry)

        # 写入每日日志
        log_content = f"**新增反馈记忆**: {rule}\n- 原因: {why}\n- 应用场景: {how_to_apply}"
        await self.write_daily_log(device_id, log_content)

    async def get_feedback_memories(self, device_id: str, plant_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取反馈记忆列表
        可按植物名称过滤
        """
        self._ensure_dirs(device_id)
        feedback_dir = self._feedback_dir(device_id)
        results = []

        if not os.path.exists(feedback_dir):
            return results

        for filename in sorted(os.listdir(feedback_dir), reverse=True):
            if not filename.endswith(".md"):
                continue
            path = os.path.join(feedback_dir, filename)
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()

            # 解析 Markdown
            memory = self._parse_feedback_md(content, filename)
            if memory is None:
                continue

            # 按植物过滤
            if plant_name and memory.get("plant") != plant_name and memory.get("plant") != "通用":
                continue

            # 只返回 active 状态的
            if memory.get("status") != "active":
                continue

            results.append(memory)

        return results

    def _parse_feedback_md(self, content: str, filename: str) -> Optional[Dict[str, Any]]:
        """解析反馈记忆 Markdown 文件"""
        result = {"filename": filename}

        # 提取各section
        sections = {"Rule": "", "Why": "", "How to apply": ""}
        current_section = None

        for line in content.split("\n"):
            stripped = line.strip()
            if stripped == "## Rule（规则）":
                current_section = "Rule"
            elif stripped == "## Why（为什么）":
                current_section = "Why"
            elif stripped == "## How to apply（如何应用）":
                current_section = "How to apply"
            elif stripped.startswith("## ") or stripped.startswith("---"):
                current_section = None
            elif current_section and stripped:
                sections[current_section] += ("" if not sections[current_section] else "\n") + stripped

            # 提取元数据
            if stripped.startswith("- 来源:"):
                result["source"] = stripped.replace("- 来源:", "").strip()
            elif stripped.startswith("- 植物:"):
                result["plant"] = stripped.replace("- 植物:", "").strip()
            elif stripped.startswith("- 状态:"):
                result["status"] = stripped.replace("- 状态:", "").strip()

        result["rule"] = sections["Rule"]
        result["why"] = sections["Why"]
        result["howToApply"] = sections["How to apply"]

        if not result["rule"]:
            return None
        return result

    async def deactivate_feedback(self, device_id: str, filename: str):
        """停用一条反馈记忆"""
        path = os.path.join(self._feedback_dir(device_id), filename)
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        content = content.replace("- 状态: active", "- 状态: inactive")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)

    # ==================== 用户档案 ====================

    async def get_user_profile(self, device_id: str) -> str:
        """
        读取 USER.md 用户档案
        参考 PPT 幻灯片29：用户画像包含基本信息、健康状况、运动偏好
        """
        self._ensure_dirs(device_id)
        # 尝试缓存
        cached = self._get_cached(device_id, "profile", self.CACHE_TTL_PROFILE)
        if cached is not None:
            return cached

        path = self._user_profile_path(device_id)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            self._set_cached(device_id, "profile", content)
            return content

        default = """# 用户档案

## 基本信息
- 位置: (待了解)
- 养护环境: (待了解，如阳台/室内/花园)

## 养护偏好
- 浇水习惯: (待观察)
- 光照偏好: (待观察)
- 养护风格: (待观察，如精细型/粗放型)

## 健康状况
- 植物健康趋势: (待观察)
- 常见问题: (暂无)

## 植物收藏
- (通过识别自动积累)

## 备注
- (暂无)
"""
        with open(path, "w", encoding="utf-8") as f:
            f.write(default)
        self._set_cached(device_id, "profile", default)
        return default

    async def update_user_profile(self, device_id: str, section: str, content: str):
        """更新用户档案的某个section"""
        path = self._user_profile_path(device_id)
        current = await self.get_user_profile(device_id)

        # 使用通用section更新方法
        updated = self._update_md_section(current, section, content)

        with open(path, "w", encoding="utf-8") as f:
            f.write(updated)
        self._invalidate_cache(device_id, "profile")

        # 同步到 MEMORY.md 索引
        await self.add_to_memory_index(device_id, "用户偏好", f"{section}: {content[:100]}")

    def _update_md_section(self, content: str, section: str, new_entry: str) -> str:
        """
        通用 Markdown section 更新方法
        在指定section下添加一条新内容，不删除已有内容
        """
        lines = content.split("\n")
        new_lines = []
        in_section = False
        section_added = False

        for line in lines:
            if line.strip() == f"## {section}":
                in_section = True
                new_lines.append(line)
                new_lines.append(f"- {new_entry}")
                section_added = True
                continue
            if in_section:
                if line.startswith("## "):
                    in_section = False
                    new_lines.append(line)
                # 跳过旧内容（保留其他条目）
                elif line.strip().startswith("- ") and not section_added:
                    new_lines.append(line)
                elif line.strip() == "" or not line.strip().startswith("- "):
                    if not section_added:
                        new_lines.append(line)
                else:
                    new_lines.append(line)
                continue
            new_lines.append(line)

        return "\n".join(new_lines)

    # ==================== 记忆数据提取（参考PPT幻灯片32） ====================

    async def extract_and_store_from_intent(
        self,
        device_id: str,
        intent_type: str,
        extracted_data: Optional[Dict[str, Any]],
        user_message: str,
    ):
        """
        从意图识别结果中提取数据并存储到记忆文件
        参考 PPT 幻灯片32：数据提取流程
        1. 优先使用 extractedData（大模型已提取）
        2. 降级：正则提取（extractedData为空时）

        Args:
            device_id: 设备ID
            intent_type: 意图类型
            extracted_data: 意图识别提取的数据
            user_message: 原始用户消息
        """
        if not extracted_data:
            # 降级：使用正则提取
            extracted_data = self._regex_extract(user_message)
            if not extracted_data:
                return

        # 根据意图类型存储到不同的记忆文件
        # 养护记录类意图
        if intent_type.startswith("care_"):
            await self._store_care_data(device_id, intent_type, extracted_data)
        # 健康诊断类意图
        elif intent_type.startswith("health_"):
            await self._store_health_data(device_id, intent_type, extracted_data)
        # 植物信息类意图
        elif intent_type.startswith("info_"):
            await self._store_info_data(device_id, intent_type, extracted_data)
        # 通用：提取偏好
        else:
            await self._store_preference_data(device_id, extracted_data)

    def _regex_extract(self, user_message: str) -> Optional[Dict[str, Any]]:
        """正则降级提取（当LLM未返回extractedData时）"""
        import re
        data = {}

        # 提取植物名称
        plant_match = re.search(r'(绿萝|吊兰|多肉|仙人掌|月季|玫瑰|兰花|君子兰|发财树|富贵竹|文竹|芦荟|虎皮兰|龟背竹|常春藤|橡皮树|茉莉花|栀子花|仙客来|长寿花)', user_message)
        if plant_match:
            data["plant"] = plant_match.group(1)

        # 提取位置
        location_match = re.search(r'我在(.{2,10}?)(?:种植|养|种|住|生活)', user_message)
        if location_match:
            data["location"] = location_match.group(1)

        # 提取症状
        symptom_match = re.search(r'(叶子?发黄|枯萎|烂根|有虫|掉叶|不开花|长斑|发黑|变软)', user_message)
        if symptom_match:
            data["symptom"] = symptom_match.group(1)

        return data if data else None

    async def _store_care_data(self, device_id: str, intent_type: str, data: Dict[str, Any]):
        """存储养护相关数据"""
        plant = data.get("plant", "植物")
        if intent_type == "care_water":
            await self.add_to_memory_index(device_id, "养护经验", f"{plant}浇水相关: {json.dumps(data, ensure_ascii=False)[:100]}")
        elif intent_type == "care_fertilize":
            await self.add_to_memory_index(device_id, "养护经验", f"{plant}施肥相关: {json.dumps(data, ensure_ascii=False)[:100]}")
        elif intent_type == "care_record":
            await self.write_daily_log(device_id, f"**养护记录**: {json.dumps(data, ensure_ascii=False)[:200]}")

    async def _store_health_data(self, device_id: str, intent_type: str, data: Dict[str, Any]):
        """存储健康诊断数据"""
        plant = data.get("plant", "植物")
        symptoms = data.get("symptoms", data.get("symptom", ""))
        if symptoms:
            await self.add_to_memory_index(device_id, "养护经验", f"{plant}症状: {str(symptoms)[:80]}")
            await self.write_daily_log(device_id, f"**健康诊断**: {plant} - {symptoms}")

    async def _store_info_data(self, device_id: str, intent_type: str, data: Dict[str, Any]):
        """存储植物信息数据"""
        plant = data.get("plant", "")
        if plant:
            await self.add_to_memory_index(device_id, "植物知识", f"查询了{plant}的信息")

    async def _store_preference_data(self, device_id: str, data: Dict[str, Any]):
        """存储偏好数据"""
        if "location" in data:
            location = str(data.get("location", "")).strip()
            if self._is_valid_location(location):
                await self.update_user_profile(device_id, "基本信息", f"位置: {location}")
        if "plant" in data:
            await self.add_to_memory_index(device_id, "植物知识", f"用户提到了{data['plant']}")

    @staticmethod
    def _is_valid_location(location: str) -> bool:
        """校验位置是否为有效城市名，过滤问句和非法值"""
        if not location or len(location) < 2 or len(location) > 20:
            return False
        if not any('\u4e00' <= c <= '\u9fff' for c in location):
            return False
        invalid_starts = ['哪', '什么', '几', '哪个', '哪里', '哪儿', '怎样', '如何', '怎么', '这', '那']
        for word in invalid_starts:
            if location.startswith(word):
                return False
        invalid_patterns = ['待了解', '暂无', '哪个', '什么', '哪一个', '哪个地区']
        for pattern in invalid_patterns:
            if pattern in location:
                return False
        return True



    # ==================== 级联清理（植物删除/更名） ====================

    async def cleanup_plant_references(self, device_id: str, plant_id: str, plant_name: str):
        """清理已删除植物在LTM中的所有引用（反馈记忆 + MEMORY.md索引 + USER.md）"""
        await self._deactivate_feedback_for_plant(device_id, plant_name)
        await self._remove_memory_index_entries_for_plant(device_id, plant_name)
        await self._remove_user_profile_plant(device_id, plant_name)

    async def rename_plant_references(self, device_id: str, old_name: str, new_name: str):
        """重命名植物时同步更新LTM中的引用"""
        await self._rename_feedback_for_plant(device_id, old_name, new_name)
        await self._rename_memory_index_entries(device_id, old_name, new_name)
        await self._rename_user_profile_plant(device_id, old_name, new_name)

    async def _deactivate_feedback_for_plant(self, device_id: str, plant_name: str):
        """停用指定植物的反馈记忆"""
        feedback_dir = self._feedback_dir(device_id)
        if not os.path.exists(feedback_dir):
            return
        for filename in os.listdir(feedback_dir):
            if not filename.endswith(".md"):
                continue
            path = os.path.join(feedback_dir, filename)
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            if f"- 植物: {plant_name}" in content and "- 状态: active" in content:
                content = content.replace("- 状态: active", "- 状态: inactive")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)

    async def _remove_memory_index_entries_for_plant(self, device_id: str, plant_name: str):
        """从MEMORY.md索引中移除包含植物名称的条目"""
        path = self._memory_md_path(device_id)
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        new_lines = [line for line in lines if not (line.strip().startswith("- ") and plant_name in line)]
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        self._invalidate_cache(device_id, "index")

    async def _remove_user_profile_plant(self, device_id: str, plant_name: str):
        """从USER.md植物收藏中移除指定植物"""
        path = self._user_profile_path(device_id)
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        new_lines = [line for line in lines if not (line.strip().startswith("- ") and plant_name in line)]
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
        self._invalidate_cache(device_id, "profile")

    async def _rename_feedback_for_plant(self, device_id: str, old_name: str, new_name: str):
        """重命名反馈记忆中的植物名称"""
        feedback_dir = self._feedback_dir(device_id)
        if not os.path.exists(feedback_dir):
            return
        for filename in os.listdir(feedback_dir):
            if not filename.endswith(".md"):
                continue
            path = os.path.join(feedback_dir, filename)
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
            if f"- 植物: {old_name}" in content:
                content = content.replace(f"- 植物: {old_name}", f"- 植物: {new_name}")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)

    async def _rename_memory_index_entries(self, device_id: str, old_name: str, new_name: str):
        """重命名MEMORY.md索引中的植物名称"""
        path = self._memory_md_path(device_id)
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        if old_name in content:
            content = content.replace(old_name, new_name)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self._invalidate_cache(device_id, "index")

    async def _rename_user_profile_plant(self, device_id: str, old_name: str, new_name: str):
        """重命名USER.md中的植物名称"""
        path = self._user_profile_path(device_id)
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        if old_name in content:
            content = content.replace(old_name, new_name)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self._invalidate_cache(device_id, "profile")

    # ==================== 会话启动加载（参考PPT幻灯片33） ====================

    async def load_session_context(self, device_id: str) -> Dict[str, Any]:
        """
        会话启动时加载记忆上下文
        参考 PPT 幻灯片33：会话启动加载 profile.md + MEMORY.md

        Returns:
            包含所有记忆类型的字典
        """
        # 并行加载所有记忆类型
        identity, soul, profile, index, heartbeat = await asyncio.gather(
            self.get_identity(device_id),
            self.get_soul(device_id),
            self.get_user_profile(device_id),
            self.get_memory_index(device_id),
            self.get_heartbeat(device_id),
        )

        return {
            "identity": identity,
            "soul": soul,
            "profile": profile,
            "memoryIndex": index,
            "heartbeat": heartbeat,
        }

    # ==================== 构建LLM上下文 ====================

    async def build_memory_context(self, device_id: str, plant_name: Optional[str] = None) -> str:
        """
        构建给LLM使用的记忆上下文
        从 IDENTITY + SOUL + MEMORY.md 索引 + 相关反馈记忆 + 用户档案 + HEARTBEAT 中提取
        """
        parts = []

        # 1. IDENTITY.md 身份（精简）
        identity = await self.get_identity(device_id)
        identity_lines = [l for l in identity.split("\n") if l.strip() and not l.startswith("# ")]
        if identity_lines:
            parts.append("## 我的身份\n" + "\n".join(identity_lines[:15]))

        # 2. SOUL.md 灵魂（精简，只取性格和语气）
        soul = await self.get_soul(device_id)
        soul_lines = []
        in_section = False
        for line in soul.split("\n"):
            if line.strip() in ("## 性格特点", "## 语气风格"):
                in_section = True
                soul_lines.append(line)
                continue
            if line.startswith("## ") and in_section:
                in_section = False
                continue
            if in_section and line.strip():
                soul_lines.append(line)
        if soul_lines:
            parts.append("## 我的性格与语气\n" + "\n".join(soul_lines[:10]))

        # 3. MEMORY.md 索引（精简版）
        index = await self.get_memory_index(device_id)
        # 只取非空行，限制50行
        index_lines = [l for l in index.split("\n") if l.strip() and not l.startswith(">")]
        if len(index_lines) > 50:
            index_lines = index_lines[:50]
        parts.append("## 长期记忆索引\n" + "\n".join(index_lines))

        # 4. 相关反馈记忆
        feedbacks = await self.get_feedback_memories(device_id, plant_name)
        if feedbacks:
            fb_parts = ["## 相关养护经验"]
            for fb in feedbacks[:10]:  # 最多10条
                fb_parts.append(f"- 规则: {fb['rule']}")
                fb_parts.append(f"  原因: {fb['why'][:80]}")
                fb_parts.append(f"  应用: {fb['howToApply'][:80]}")
            parts.append("\n".join(fb_parts))

        # 5. 用户档案（精简）
        profile = await self.get_user_profile(device_id)
        profile_lines = [l for l in profile.split("\n") if l.strip() and not l.startswith("# ")]
        if any(l.startswith("-") and "待观察" not in l and "暂无" not in l and "待了解" not in l for l in profile_lines):
            parts.append("## 用户档案\n" + "\n".join(profile_lines[:25]))

        # 6. HEARTBEAT.md 心跳任务（精简，只取主动推送规则）
        heartbeat = await self.get_heartbeat(device_id)
        hb_lines = []
        in_push = False
        for line in heartbeat.split("\n"):
            if "主动推送规则" in line:
                in_push = True
                hb_lines.append(line)
                continue
            if line.startswith("## ") and in_push:
                in_push = False
                continue
            if in_push and line.strip():
                hb_lines.append(line)
        if hb_lines:
            parts.append("## 主动服务规则\n" + "\n".join(hb_lines[:8]))

        return "\n\n".join(parts) if parts else ""

    # ==================== 记忆统计 ====================

    async def get_memory_stats(self, device_id: str) -> Dict[str, Any]:
        """获取记忆系统统计信息"""
        self._ensure_dirs(device_id)

        # 统计各类型记忆
        stats = {
            "hasIdentity": os.path.exists(self._identity_path(device_id)),
            "hasSoul": os.path.exists(self._soul_path(device_id)),
            "hasHeartbeat": os.path.exists(self._heartbeat_path(device_id)),
            "hasProfile": os.path.exists(self._user_profile_path(device_id)),
            "hasMemoryIndex": os.path.exists(self._memory_md_path(device_id)),
        }

        # 统计反馈记忆数量
        feedback_dir = self._feedback_dir(device_id)
        if os.path.exists(feedback_dir):
            stats["feedbackCount"] = len([f for f in os.listdir(feedback_dir) if f.endswith(".md")])
        else:
            stats["feedbackCount"] = 0

        # 统计每日日志数量
        daily_dir = self._daily_dir(device_id)
        if os.path.exists(daily_dir):
            stats["dailyLogCount"] = len([f for f in os.listdir(daily_dir) if f.endswith(".md")])
        else:
            stats["dailyLogCount"] = 0

        # MEMORY.md 行数
        if stats["hasMemoryIndex"]:
            with open(self._memory_md_path(device_id), "r", encoding="utf-8") as f:
                stats["memoryIndexLines"] = len(f.readlines())
        else:
            stats["memoryIndexLines"] = 0

        # 缓存状态
        stats["cacheStatus"] = {
            "identity": self._cache_key(device_id, "identity") in self._cache,
            "soul": self._cache_key(device_id, "soul") in self._cache,
            "profile": self._cache_key(device_id, "profile") in self._cache,
            "index": self._cache_key(device_id, "index") in self._cache,
            "heartbeat": self._cache_key(device_id, "heartbeat") in self._cache,
        }

        return stats
