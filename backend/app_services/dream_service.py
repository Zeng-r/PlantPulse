"""
Dream记忆压缩服务 - 定期整理和压缩长期记忆
参考PPT幻灯片33：压缩前刷新重要记忆，Dream机制

功能：
1. MEMORY.md索引超过200行时自动压缩
2. 合并重复/相似的记忆条目
3. 过期的每日日志归档压缩
4. 低价值反馈记忆降级（inactive）
5. 保留里程碑和核心记忆，精简日常记录
"""

import os
import re
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timedelta
from collections import Counter


class DreamService:
    """Dream记忆压缩服务"""

    MEMORY_INDEX_MAX_LINES = 200
    MEMORY_ENTRY_MAX_CHARS = 150
    DAILY_LOG_ARCHIVE_DAYS = 30
    FEEDBACK_INACTIVE_DAYS = 90

    def __init__(self, base_dir: str):
        self.base_dir = base_dir

    def _device_dir(self, device_id: str) -> str:
        return os.path.join(self.base_dir, device_id)

    # ==================== MEMORY.md 压缩 ====================

    async def compress_memory_index(self, device_id: str) -> Dict[str, Any]:
        """
        压缩MEMORY.md索引
        策略：
        1. 合并同一section下相似条目
        2. 保留里程碑和反馈教训（高价值）
        3. 精简养护经验和植物知识（去重+概括）
        4. 截断超长条目
        5. 如果仍超200行，按时间淘汰旧条目
        """
        memory_path = os.path.join(self._device_dir(device_id), "MEMORY.md")
        if not os.path.exists(memory_path):
            return {"status": "skipped", "reason": "no_memory_file"}

        with open(memory_path, "r", encoding="utf-8") as f:
            content = f.read()

        lines = content.split("\n")
        total_lines = len(lines)

        if total_lines <= self.MEMORY_INDEX_MAX_LINES:
            return {"status": "skipped", "reason": "under_limit", "lines": total_lines}

        parsed = self._parse_memory_sections(content)
        compressed = self._compress_sections(parsed)
        new_content = self._rebuild_memory_md(compressed)
        new_lines = len(new_content.split("\n"))

        with open(memory_path, "w", encoding="utf-8") as f:
            f.write(new_content)

        return {
            "status": "compressed",
            "original_lines": total_lines,
            "compressed_lines": new_lines,
            "reduction": total_lines - new_lines,
        }

    def _parse_memory_sections(self, content: str) -> Dict[str, List[str]]:
        """解析MEMORY.md为section -> entries映射"""
        sections: Dict[str, List[str]] = {}
        current_section = None

        for line in content.split("\n"):
            stripped = line.strip()
            if stripped.startswith("## ") and not stripped.startswith("## 植物养护助手"):
                current_section = stripped[3:].strip()
                sections[current_section] = []
            elif current_section and stripped.startswith("- "):
                entry = stripped[2:]
                if entry != "(暂无)":
                    sections[current_section].append(entry)
            elif stripped.startswith("---") or stripped.startswith("最后更新:"):
                current_section = None

        return sections

    def _compress_sections(self, sections: Dict[str, List[str]]) -> Dict[str, List[str]]:
        """压缩各section的条目"""
        compressed: Dict[str, List[str]] = {}

        for section, entries in sections.items():
            if not entries:
                compressed[section] = entries
                continue

            if section == "里程碑":
                compressed[section] = entries[-20:]
            elif section == "反馈教训":
                compressed[section] = self._deduplicate_entries(entries, max_keep=15)
            elif section == "用户偏好":
                compressed[section] = self._merge_preferences(entries, max_keep=10)
            elif section in ("养护经验", "植物知识"):
                merged = self._deduplicate_entries(entries, max_keep=30)
                compressed[section] = self._summarize_repeated(merged, max_keep=25)
            else:
                compressed[section] = self._deduplicate_entries(entries, max_keep=20)

        return compressed

    def _deduplicate_entries(self, entries: List[str], max_keep: int = 20) -> List[str]:
        """去重并保留最近的条目"""
        seen = set()
        unique = []
        for entry in reversed(entries):
            key = re.sub(r'[\d\-: ]+', '', entry)[:30]
            if key not in seen:
                seen.add(key)
                unique.append(entry)
            if len(unique) >= max_keep:
                break
        return list(reversed(unique))

    def _merge_preferences(self, entries: List[str], max_keep: int = 10) -> List[str]:
        """合并偏好条目，保留最新值"""
        pref_map: Dict[str, str] = {}
        for entry in entries:
            if ":" in entry or "：" in entry:
                sep = ":" if ":" in entry else "："
                key, _, val = entry.partition(sep)
                pref_map[key.strip()] = f"{key.strip()}{sep}{val.strip()}"
            else:
                pref_map[entry] = entry

        items = list(pref_map.values())
        return items[-max_keep:]

    def _summarize_repeated(self, entries: List[str], max_keep: int = 25) -> List[str]:
        """概括重复主题的条目"""
        if len(entries) <= max_keep:
            return entries

        plant_counts: Dict[str, int] = {}
        for entry in entries:
            for plant in ["绿萝", "吊兰", "多肉", "月季", "发财树", "富贵竹", "芦荟", "虎皮兰"]:
                if plant in entry:
                    plant_counts[plant] = plant_counts.get(plant, 0) + 1

        summarized = []
        for plant, count in plant_counts.items():
            if count >= 3:
                summarized.append(f"{plant}相关养护经验({count}条记录)")

        non_summarized = []
        for entry in entries:
            is_summarized = False
            for plant, count in plant_counts.items():
                if count >= 3 and plant in entry:
                    is_summarized = True
                    break
            if not is_summarized:
                non_summarized.append(entry)

        result = summarized + non_summarized[-(max_keep - len(summarized)):]
        return result

    def _rebuild_memory_md(self, sections: Dict[str, List[str]]) -> str:
        """从压缩后的sections重建MEMORY.md"""
        lines = ["# 植物养护助手 - 长期记忆索引", ""]
        lines.append("> 自动维护，每条记忆不超过150字，索引最多200行")
        lines.append("")

        for section, entries in sections.items():
            lines.append(f"## {section}")
            if entries:
                for entry in entries:
                    if len(entry) > self.MEMORY_ENTRY_MAX_CHARS:
                        entry = entry[:self.MEMORY_ENTRY_MAX_CHARS - 3] + "..."
                    lines.append(f"- {entry}")
            else:
                lines.append("- (暂无)")
            lines.append("")

        lines.append("---")
        lines.append(f"最后更新: {datetime.now().strftime('%Y-%m-%d %H:%M')}")

        return "\n".join(lines)

    # ==================== 每日日志归档 ====================

    async def archive_old_daily_logs(self, device_id: str) -> Dict[str, Any]:
        """
        归档超过30天的每日日志
        将旧日志压缩到 archive/ 目录
        """
        daily_dir = os.path.join(self._device_dir(device_id), "daily")
        archive_dir = os.path.join(self._device_dir(device_id), "archive")

        if not os.path.exists(daily_dir):
            return {"status": "skipped", "reason": "no_daily_dir"}

        cutoff_date = datetime.now() - timedelta(days=self.DAILY_LOG_ARCHIVE_DAYS)
        archived_count = 0
        total_size_before = 0
        total_size_after = 0

        for filename in os.listdir(daily_dir):
            if not filename.endswith(".md"):
                continue

            date_match = re.match(r"(\d{4}-\d{2}-\d{2})\.md", filename)
            if not date_match:
                continue

            try:
                file_date = datetime.strptime(date_match.group(1), "%Y-%m-%d")
            except ValueError:
                continue

            if file_date >= cutoff_date:
                continue

            src_path = os.path.join(daily_dir, filename)
            with open(src_path, "r", encoding="utf-8") as f:
                original_content = f.read()
            total_size_before += len(original_content)

            compressed_content = self._compress_log_content(original_content)
            total_size_after += len(compressed_content)

            os.makedirs(archive_dir, exist_ok=True)
            dst_path = os.path.join(archive_dir, filename)
            with open(dst_path, "w", encoding="utf-8") as f:
                f.write(compressed_content)

            os.remove(src_path)
            archived_count += 1

        return {
            "status": "archived" if archived_count > 0 else "skipped",
            "archived_count": archived_count,
            "size_before": total_size_before,
            "size_after": total_size_after,
            "compression_ratio": round(total_size_after / total_size_before, 2) if total_size_before > 0 else 0,
        }

    def _compress_log_content(self, content: str) -> str:
        """压缩日志内容，保留摘要"""
        lines = content.split("\n")
        compressed_lines = []
        summary_count = 0

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("# ") or stripped.startswith("---"):
                compressed_lines.append(line)
                continue
            if stripped.startswith("### "):
                summary_count += 1
                if summary_count <= 5:
                    compressed_lines.append(line)
                continue
            if summary_count <= 5:
                if stripped.startswith("**用户**") or stripped.startswith("**助手**"):
                    short = stripped[:80] + "..." if len(stripped) > 80 else stripped
                    compressed_lines.append(short)
                elif stripped.startswith("**") and stripped.endswith("**"):
                    compressed_lines.append(stripped[:100])

        if summary_count > 5:
            compressed_lines.append(f"\n> ... 另有 {summary_count - 5} 条对话已省略")

        return "\n".join(compressed_lines)

    # ==================== 反馈记忆清理 ====================

    async def cleanup_stale_feedback(self, device_id: str) -> Dict[str, Any]:
        """
        清理过期的反馈记忆
        超过90天的inactive反馈记忆删除
        保留所有active反馈记忆
        """
        feedback_dir = os.path.join(self._device_dir(device_id), "feedback")
        if not os.path.exists(feedback_dir):
            return {"status": "skipped", "reason": "no_feedback_dir"}

        cutoff_date = datetime.now() - timedelta(days=self.FEEDBACK_INACTIVE_DAYS)
        deleted = 0
        deactivated = 0

        for filename in os.listdir(feedback_dir):
            if not filename.endswith(".md"):
                continue

            path = os.path.join(feedback_dir, filename)

            date_match = re.match(r"(\d{8})_\d{6}", filename)
            if not date_match:
                continue

            try:
                file_date = datetime.strptime(date_match.group(1), "%Y%m%d")
            except ValueError:
                continue

            with open(path, "r", encoding="utf-8") as f:
                content = f.read()

            is_inactive = "- 状态: inactive" in content
            is_active = "- 状态: active" in content

            if is_inactive and file_date < cutoff_date:
                os.remove(path)
                deleted += 1
            elif is_active and file_date < cutoff_date:
                content = content.replace("- 状态: active", "- 状态: inactive")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content)
                deactivated += 1

        return {
            "status": "cleaned" if (deleted + deactivated) > 0 else "skipped",
            "deleted": deleted,
            "deactivated": deactivated,
        }

    # ==================== Dream主流程 ====================

    async def run_dream_cycle(self, device_id: str) -> Dict[str, Any]:
        """
        执行一次完整的Dream周期
        1. 压缩MEMORY.md索引
        2. 归档旧每日日志
        3. 清理过期反馈记忆
        """
        results = {}

        results["memory_compress"] = await self.compress_memory_index(device_id)
        results["log_archive"] = await self.archive_old_daily_logs(device_id)
        results["feedback_cleanup"] = await self.cleanup_stale_feedback(device_id)

        dream_log_path = os.path.join(self._device_dir(device_id), "daily", f"{datetime.now().strftime('%Y-%m-%d')}.md")
        os.makedirs(os.path.dirname(dream_log_path), exist_ok=True)
        dream_entry = f"\n### Dream周期\n**Dream压缩执行**: " + \
            f"索引{results['memory_compress']['status']}, " + \
            f"日志{results['log_archive']['status']}, " + \
            f"反馈{results['feedback_cleanup']['status']}\n"
        with open(dream_log_path, "a", encoding="utf-8") as f:
            f.write(dream_entry)

        return results

    async def run_dream_all_devices(self, device_ids: List[str]) -> Dict[str, Dict[str, Any]]:
        """对所有设备执行Dream周期"""
        results = {}
        for device_id in device_ids:
            try:
                results[device_id] = await self.run_dream_cycle(device_id)
            except Exception as e:
                results[device_id] = {"status": "error", "error": str(e)}
        return results
