"""
对话后处理器 - 从 LLM 对话中提取意图并执行动作
解决核心问题：LLM 只能"说"要做什么，但不能真正执行

功能：
1. 从用户消息中提取位置信息 → 保存到长期记忆
2. 从 LLM 回复中识别提醒意图 → 真正创建提醒
3. 从用户消息中识别养护操作 → 记录养护记录
4. 从对话中提取用户偏好 → 保存到长期记忆
5. 提取纠正内容 → 保存反馈记忆（Rule + Why + How to apply）
6. 提取养护环境信息 → 更新用户档案
7. 检测用户采纳建议
"""

import re
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime

from app_services.reminder_schedule_parser import ReminderScheduleParser


class ChatPostProcessor:
    """对话后处理器"""

    def __init__(self):
        # 位置信息关键词 - 用于字符串匹配而非正则
        self.location_prefixes = ['我在', '我现在在', '我住在', '我位于', '住在', '位于']
        self.location_suffixes = ['种植', '养', '种', '住', '生活', '工作', '居住']
        self.location_end_markers = ['市', '区', '县', '镇', '省', '路', '街']
        self.location_stop_chars = ['，', ',', '。', '；', ';', '！', '!', '？', '?', ' ', '\n']

        # 养护操作关键词
        self.care_time_words = ['已经', '刚', '今天', '昨天', '刚刚']
        self.care_target_words = ['给', '为', '对']
        self.care_actions = {
            'water': ['浇水', '浇了水', '浇了点水'],
            'fertilize': ['施肥', '施了肥', '施了点肥'],
            'repot': ['换盆', '换了盆', '换了新盆'],
        }

        # 提醒意图关键词（从 LLM 回复中识别）
        self.reminder_setup_words = ['设置', '添加', '创建', '安排']
        self.reminder_care_words = ['浇水', '施肥', '换盆', '养护']
        self.reminder_freq_words = ['下次', '每天', '每周', '定期']

        # 用户确认关键词
        self.confirmation_words = [
            '对', '是的', '没错', '正确', '好的', 'OK', '可以', '行',
            '嗯', '嗯嗯', '这个方向对', '说得对', '就是这样',
        ]

        # 用户纠正关键词
        self.correction_words = [
            '不对', '不是', '错了', '纠正', '应该是', '其实', '实际上', '不是的', '不不',
        ]
        self.correction_negation_prefixes = ['不要', '别', '不能', '不可以']
        self.correction_freq_words = ['每天', '天天', '总是']

        # 天气意图关键词
        self.weather_topic_words = ['天气', '气温', '温度', '气候']
        self.weather_question_words = ['怎么样', '如何', '好吗', '怎样']
        self.weather_time_words = ['今天', '现在', '当前', '目前']
        self.weather_place_words = ['外面', '户外', '室外']
        self.air_quality_words = ['AQI', 'aqi', 'pm2.5', 'PM2.5', '空气']
        self.weather_action_words = ['浇水', '施肥', '遮阴', '保暖', '通风']
        self.weather_suit_actions = ['浇水', '施肥', '换盆', '出门']

        # 偏好提取关键词
        self.water_week_words = ['一周', '一星期', '7天', '每周', '每週']
        self.water_day_words = ['每天', '每日', '天天', '一天']
        self.light_strong_words = ['充足', '很多', '强', '直射']
        self.light_weak_words = ['散射', '间接', '半阴', '阴凉']
        self.light_target_words = ['阳光', '光照', '光']
        self.preference_prefixes = ['喜欢', '需要', '要']

    def extract_location(self, user_message: str) -> Optional[str]:
        """从用户消息中提取位置信息"""
        # 排除疑问句中的假位置
        question_words = ['哪', '什么', '几', '哪个', '哪里', '哪儿', '怎样', '如何']

        # 策略1: 匹配 "我在XXX种植/养/种/住/生活/工作/居住" 模式
        for prefix in self.location_prefixes:
            idx = user_message.find(prefix)
            if idx == -1:
                continue
            # 提取前缀之后的内容
            start = idx + len(prefix)
            # 找到最近的停用字符或位置后缀
            end = len(user_message)
            for suffix in self.location_suffixes:
                suffix_idx = user_message.find(suffix, start)
                if suffix_idx != -1 and suffix_idx < end:
                    end = suffix_idx
            for stop_char in self.location_stop_chars:
                stop_idx = user_message.find(stop_char, start)
                if stop_idx != -1 and stop_idx < end:
                    end = stop_idx

            location = user_message[start:end].strip()
            # 清理尾部的停用词
            for suffix in ['的', '了', '呢', '啊', '吧', '嘛']:
                if location.endswith(suffix):
                    location = location[:-1]
            if len(location) >= 2:
                # 排除疑问词开头的假位置
                if any(location.startswith(q) for q in question_words):
                    continue
                return location

        # 策略2: 匹配包含行政区划后缀的位置 (如"北京市"、"海淀区")
        for prefix in self.location_prefixes:
            idx = user_message.find(prefix)
            if idx == -1:
                continue
            start = idx + len(prefix)
            # 向后查找行政区划后缀
            for end_marker in self.location_end_markers:
                marker_idx = user_message.find(end_marker, start)
                if marker_idx != -1:
                    location = user_message[start:marker_idx + 1].strip()
                    for suffix in ['的', '了', '呢', '啊', '吧', '嘛']:
                        if location.endswith(suffix):
                            location = location[:-1]
                    if len(location) >= 2:
                        if any(location.startswith(q) for q in question_words):
                            continue
                        return location

        return None

    def extract_care_action(self, user_message: str) -> Optional[Tuple[str, str]]:
        """从用户消息中提取养护操作，返回 (plant_name, action)"""
        for action, keywords in self.care_actions.items():
            for keyword in keywords:
                idx = user_message.find(keyword)
                if idx == -1:
                    continue
                # 向前查找植物名称
                # 查找时间词和目标词的位置，确定植物名的起始位置
                plant_start = 0
                for time_word in self.care_time_words:
                    time_idx = user_message.find(time_word)
                    if time_idx != -1:
                        candidate_start = time_idx + len(time_word)
                        if candidate_start <= idx:
                            plant_start = max(plant_start, candidate_start)

                # 跳过 "给/为/对" 和 "我的"
                segment = user_message[plant_start:idx]
                for target_word in self.care_target_words:
                    t_idx = segment.find(target_word)
                    if t_idx != -1:
                        plant_start = plant_start + t_idx + len(target_word)
                        segment = user_message[plant_start:idx]
                        break

                my_idx = segment.find('我的')
                if my_idx != -1:
                    plant_start = plant_start + my_idx + len('我的')
                    segment = user_message[plant_start:idx]

                plant_name = segment.strip()
                if not plant_name or plant_name in ('的', '了'):
                    plant_name = None
                return (plant_name, action)
        return None

    def detect_reminder_intent(self, llm_response: str, user_message: str = "") -> bool:
        """检测 LLM 回复或用户消息中是否表达了设置提醒的意图"""
        if self._detect_reminder_in_llm(llm_response):
            return True
        if user_message and "提醒" in user_message:
            for care_word in self.reminder_care_words:
                if care_word in user_message:
                    return True
        if user_message and ReminderScheduleParser.has_time_hint(user_message) and "提醒" in user_message:
            return True
        return False

    def _detect_reminder_in_llm(self, llm_response: str) -> bool:
        """检测 LLM 回复中是否表达了设置提醒的意图"""
        # 模式1: "设置/添加/创建/安排" + "了/好了" + "浇水/施肥/换盆/养护/提醒"
        for setup_word in self.reminder_setup_words:
            setup_idx = llm_response.find(setup_word)
            if setup_idx == -1:
                continue
            # 在设置词后面查找养护关键词或"提醒"
            after_setup = llm_response[setup_idx + len(setup_word):]
            for care_word in self.reminder_care_words:
                if care_word in after_setup[:10]:  # 紧跟在设置词后面
                    return True
            if '提醒' in after_setup[:10]:
                return True

        # 模式2: "为您/帮你/替你" + "设置/添加" + "提醒"
        for agent in ['为您', '帮你', '替你']:
            agent_idx = llm_response.find(agent)
            if agent_idx == -1:
                continue
            after_agent = llm_response[agent_idx + len(agent):]
            for setup_word in self.reminder_setup_words:
                if setup_word in after_agent[:4]:
                    if '提醒' in after_agent[:20]:
                        return True

        # 模式3: "下次/每天/每周/定期" + "浇水/施肥/换盆" + "提醒/时间"
        for freq_word in self.reminder_freq_words:
            freq_idx = llm_response.find(freq_word)
            if freq_idx == -1:
                continue
            after_freq = llm_response[freq_idx + len(freq_word):]
            for care_word in self.reminder_care_words:
                care_idx = after_freq.find(care_word)
                if care_idx != -1 and care_idx < 6:
                    after_care = after_freq[care_idx + len(care_word):]
                    if '提醒' in after_care[:6] or '时间' in after_care[:6]:
                        return True

        # 模式4: "提醒" + ... + "浇水/施肥/换盆"
        remind_idx = llm_response.find('提醒')
        if remind_idx != -1:
            after_remind = llm_response[remind_idx + len('提醒'):]
            for care_word in self.reminder_care_words:
                if care_word in after_remind[:30]:
                    return True

        return False

    def extract_reminder_details(
        self,
        llm_response: str,
        user_message: str,
        user_plants: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        从 LLM 回复和用户消息中提取提醒详情
        返回 [{plant_name, action, message}]
        """
        reminders = []
        if not self.detect_reminder_intent(llm_response, user_message):
            return reminders

        schedule = ReminderScheduleParser.parse(user_message, llm_response)

        # 确定关联的植物（按名称最长匹配优先）
        target_plant = None
        best_match_len = 0
        if user_plants:
            for plant in user_plants:
                name = plant.get("name", "")
                if not name:
                    continue
                if name in user_message or name in llm_response:
                    if len(name) > best_match_len:
                        target_plant = plant
                        best_match_len = len(name)

        plant_name = target_plant.get("name", "您的植物") if target_plant else "您的植物"
        plant_id = target_plant.get("id", "") if target_plant else ""

        # 浇水提醒
        water_in_response = (
            "浇水提醒" in llm_response or "浇水时间" in llm_response or "浇水建议" in llm_response
        )
        water_in_user = "浇水" in user_message and "提醒" in user_message
        if water_in_response or water_in_user:
            reminders.append({
                "plantId": plant_id,
                "plantName": plant_name,
                "action": "water",
                "message": f"您的{plant_name}该浇水了，记得及时浇水哦！",
                **schedule,
            })

        # 施肥提醒
        fertilize_in_response = (
            "施肥提醒" in llm_response or "施肥时间" in llm_response or "施肥建议" in llm_response
        )
        fertilize_in_user = "施肥" in user_message and "提醒" in user_message
        if fertilize_in_response or fertilize_in_user:
            reminders.append({
                "plantId": plant_id,
                "plantName": plant_name,
                "action": "fertilize",
                "message": f"您的{plant_name}该施肥了，建议施一次复合肥。",
                **schedule,
            })

        # 换盆提醒
        repot_in_response = (
            "换盆提醒" in llm_response or "换盆时间" in llm_response or "换盆建议" in llm_response
        )
        repot_in_user = "换盆" in user_message and "提醒" in user_message
        if repot_in_response or repot_in_user:
            reminders.append({
                "plantId": plant_id,
                "plantName": plant_name,
                "action": "repot",
                "message": f"春季是换盆的好时机！您的{plant_name}建议在春季换盆。",
                **schedule,
            })

        return reminders

    def detect_user_correction(self, user_message: str) -> bool:
        """检测用户是否在纠正 AI"""
        # 直接纠正词
        for word in self.correction_words:
            if word in user_message:
                return True

        # 否定频率模式: "不要/别/不能" + "每天/天天/总是"
        for neg in self.correction_negation_prefixes:
            neg_idx = user_message.find(neg)
            if neg_idx == -1:
                continue
            after_neg = user_message[neg_idx + len(neg):]
            for freq in self.correction_freq_words:
                if freq in after_neg[:6]:
                    return True

        return False

    def detect_user_confirmation(self, user_message: str) -> bool:
        """检测用户是否在确认 AI 的建议"""
        for word in self.confirmation_words:
            if word in user_message:
                return True
        return False

    def extract_user_preference(self, user_message: str) -> Optional[Tuple[str, str]]:
        """
        从用户消息中提取养护偏好
        返回 (key, value) 如 ("浇水习惯", "一周一次")
        """
        # 浇水频率偏好 - 一周一次
        if '浇水' in user_message or '水' in user_message:
            for week_word in self.water_week_words:
                if week_word in user_message:
                    for once_word in ['一次', '1次', '一回']:
                        if once_word in user_message:
                            return ("浇水习惯", "一周一次")

        # 浇水频率偏好 - 每天一次
        if '浇水' in user_message or '水' in user_message:
            for day_word in self.water_day_words:
                if day_word in user_message:
                    for once_word in ['一次', '1次', '一回', '浇']:
                        if once_word in user_message:
                            return ("浇水习惯", "每天一次")

        # 不要每天浇水
        for neg in ['不要', '别', '不能']:
            neg_idx = user_message.find(neg)
            if neg_idx != -1:
                after_neg = user_message[neg_idx + len(neg):]
                for day_word in self.water_day_words:
                    if day_word in after_neg[:6]:
                        if '浇水' in after_neg or '浇' in after_neg:
                            return ("浇水习惯", "不要每天浇水")

        # 光照偏好 - 充足直射光
        for prefix in self.preference_prefixes:
            prefix_idx = user_message.find(prefix)
            if prefix_idx == -1:
                continue
            after_prefix = user_message[prefix_idx + len(prefix):]
            for strong_word in self.light_strong_words:
                if strong_word in after_prefix[:6]:
                    for light_word in self.light_target_words:
                        if light_word in after_prefix[:12]:
                            return ("光照偏好", "充足直射光")

        # 光照偏好 - 散射光/半阴
        for prefix in self.preference_prefixes:
            prefix_idx = user_message.find(prefix)
            if prefix_idx == -1:
                continue
            after_prefix = user_message[prefix_idx + len(prefix):]
            for weak_word in self.light_weak_words:
                if weak_word in after_prefix[:6]:
                    for light_word in self.light_target_words:
                        if light_word in after_prefix[:12]:
                            return ("光照偏好", "散射光/半阴")

        return None

    def detect_weather_intent(self, user_message: str) -> bool:
        """检测用户是否在询问天气/空气质量"""
        # 模式: "今天/现在/当前/目前" + "天气/气温/温度/气候"
        for time_word in self.weather_time_words:
            if time_word in user_message:
                for topic_word in self.weather_topic_words:
                    if topic_word in user_message:
                        return True

        # 模式: "天气/气温/温度/气候" + "怎么样/如何/好吗/怎样"
        for topic_word in self.weather_topic_words:
            topic_idx = user_message.find(topic_word)
            if topic_idx == -1:
                continue
            after_topic = user_message[topic_idx + len(topic_word):]
            for q_word in self.weather_question_words:
                if q_word in after_topic[:6]:
                    return True

        # 模式: "外面/户外/室外" + "天气/温度/气温"
        for place_word in self.weather_place_words:
            if place_word in user_message:
                for topic_word in self.weather_topic_words:
                    if topic_word in user_message:
                        return True

        # 模式: 空气质量相关
        for aq_word in self.air_quality_words:
            if aq_word in user_message:
                for quality_word in ['质量', '指数', '情况']:
                    if quality_word in user_message:
                        return True

        # 模式: "要不要/需不需要/该不该" + "浇水/施肥/遮阴/保暖/通风"
        for question_prefix in ['要不要', '需不需要', '该不该']:
            qp_idx = user_message.find(question_prefix)
            if qp_idx != -1:
                after_qp = user_message[qp_idx + len(question_prefix):]
                for action_word in self.weather_action_words:
                    if action_word in after_qp[:10]:
                        return True

        # 模式: "适合/适不适合" + "浇水/施肥/换盆/出门"
        for suit_word in ['适合', '适不适合']:
            suit_idx = user_message.find(suit_word)
            if suit_idx != -1:
                after_suit = user_message[suit_idx + len(suit_word):]
                for action_word in self.weather_suit_actions:
                    if action_word in after_suit[:10]:
                        return True

        return False

    # ==================== 新增：纠正内容提取 ====================

    def extract_correction_content(
        self, user_message: str, llm_response: str
    ) -> Optional[Dict[str, str]]:
        """
        提取纠正内容，用于反馈记忆的 Rule + Why + How to apply
        参考 PPT 幻灯片22-25：反馈记忆三部分

        Returns:
            {"rule": ..., "why": ..., "how_to_apply": ...} 或 None
        """
        if not self.detect_user_correction(user_message):
            return None

        # 提取规则（用户纠正的核心内容）
        rule = user_message[:100]

        # 构建Why（结合LLM之前的建议和用户的纠正）
        why = f"用户纠正了AI的建议：{user_message[:80]}"
        # 如果LLM回复中有相关建议，补充到Why
        if llm_response:
            # 取LLM回复中与纠正相关的部分
            for care_word in ['浇水', '施肥', '光照', '换盆', '修剪']:
                if care_word in user_message and care_word in llm_response:
                    why += f"（AI之前建议了关于{care_word}的内容）"
                    break

        # 构建How to apply
        how_to_apply = "当类似问题出现时，参考用户的纠正意见，优先使用用户确认的做法"

        # 检测否定频率模式，生成更具体的How to apply
        for neg in self.correction_negation_prefixes:
            neg_idx = user_message.find(neg)
            if neg_idx != -1:
                after_neg = user_message[neg_idx + len(neg):]
                for freq in self.correction_freq_words:
                    if freq in after_neg[:6]:
                        how_to_apply = f"当建议{after_neg[:10]}时，应避免，因为用户已纠正"
                        break

        return {
            "rule": rule,
            "why": why,
            "how_to_apply": how_to_apply,
        }

    # ==================== 新增：养护环境提取 ====================

    def extract_care_environment(self, user_message: str) -> Optional[Tuple[str, str]]:
        """
        从用户消息中提取养护环境信息
        返回 (key, value) 如 ("养护环境", "阳台")
        """
        environment_keywords = {
            "阳台": ["阳台", "露台", "balcony"],
            "室内": ["室内", "屋里", "房间", "客厅", "卧室", "书房"],
            "花园": ["花园", "院子", "庭院", "garden"],
            "办公室": ["办公室", "办公桌", "工位", "公司"],
            "温室": ["温室", "花房", "大棚"],
        }

        for env_name, keywords in environment_keywords.items():
            for keyword in keywords:
                if keyword in user_message:
                    return ("养护环境", env_name)

        return None

    # ==================== 新增：用户采纳建议检测 ====================

    def detect_follow_advice(
        self, user_message: str, llm_response: str
    ) -> bool:
        """
        检测用户是否采纳了AI的建议
        参考 PPT 幻灯片24：默认认可机制
        """
        # 明确的采纳信号
        follow_words = [
            '好的我试试', '我试试', '照你说的做', '按你说的来',
            '我去浇水', '我去施肥', '已经浇了', '已经施了',
            '照做了', '按你说的', '听你的',
        ]
        for word in follow_words:
            if word in user_message:
                return True

        # 养护操作记录 = 采纳建议的强信号
        if self.extract_care_action(user_message) is not None:
            return True

        return False

    # ==================== 新增：植物名称提取 ====================

    def extract_plant_name(self, user_message: str) -> Optional[str]:
        """从用户消息中提取植物名称"""
        common_plants = [
            '绿萝', '吊兰', '多肉', '仙人掌', '月季', '玫瑰', '兰花',
            '君子兰', '发财树', '富贵竹', '文竹', '芦荟', '虎皮兰',
            '龟背竹', '常春藤', '橡皮树', '茉莉花', '栀子花', '仙客来',
            '长寿花', '铜钱草', '白掌', '红掌', '蝴蝶兰', '杜鹃',
            '茶花', '桂花', '含羞草', '碰碰香', '薄荷', '罗勒',
        ]
        for plant in common_plants:
            if plant in user_message:
                return plant
        return None

    # ==================== 新增：对话中日程调整意图识别 ====================

    def detect_schedule_adjustment_intent(self, user_message: str) -> Optional[Dict[str, Any]]:
        """
        从用户对话消息中识别日程调整意图，返回操作指令
        
        支持的意图：
        - confirm: 确认调整（"确认"/"同意调整"/"推迟吧"等）
        - postpone: 推迟浇水（"推迟浇水"/"延后浇水"/"晚点再浇"等）
        - dismiss: 保持原样/忽略（"保持原样"/"不用调整"/"按原计划"等）
        - skip: 跳过本次（"跳过"/"这次不浇"/"先不浇水"等）
        
        Returns:
            {"action": "confirm"|"postpone"|"dismiss"|"skip", "target": "water"|None, "detail": str} 或 None
        """
        msg = user_message.strip()

        confirm_patterns = [
            '确认', '同意调整', '确认调整', '好的调整', '推迟吧',
            '延后吧', '同意推迟', '确认推迟', '按建议来', '照建议调整',
        ]
        for p in confirm_patterns:
            if p in msg:
                target = self._extract_schedule_target(msg)
                return {"action": "confirm", "target": target, "detail": msg[:60]}

        postpone_patterns = [
            '推迟浇水', '延后浇水', '晚点再浇', '推迟浇', '延后浇',
            '晚点浇水', '明天再浇', '后天再浇', '改天再浇',
        ]
        for p in postpone_patterns:
            if p in msg:
                return {"action": "postpone", "target": "water", "detail": msg[:60]}

        postpone_fertilize_patterns = [
            '推迟施肥', '延后施肥', '晚点再施肥', '暂停施肥',
        ]
        for p in postpone_fertilize_patterns:
            if p in msg:
                return {"action": "postpone", "target": "fertilize", "detail": msg[:60]}

        dismiss_patterns = [
            '保持原样', '不用调整', '按原计划', '不调整', '不需要调整',
            '不用推迟', '不用延后', '按原来的', '照常', '照旧',
        ]
        for p in dismiss_patterns:
            if p in msg:
                return {"action": "dismiss", "target": None, "detail": msg[:60]}

        skip_patterns = [
            '跳过', '这次不浇', '先不浇', '不浇水了', '跳过浇水',
            '这次算了', '先算了', '这次跳过',
        ]
        for p in skip_patterns:
            if p in msg:
                target = "water" if '浇' in p or '水' in p else None
                return {"action": "skip", "target": target, "detail": msg[:60]}

        return None

    def _extract_schedule_target(self, msg: str) -> Optional[str]:
        """从消息中提取日程操作的目标类型"""
        if any(w in msg for w in ['浇水', '浇', '水']):
            return "water"
        if any(w in msg for w in ['施肥', '肥']):
            return "fertilize"
        if any(w in msg for w in ['换盆', '盆']):
            return "repot"
        return None
