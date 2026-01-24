"""
智能对话Agent
支持多轮对话，自动判断是否需要检索屏幕记录
"""
import asyncio
import json
import time
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any, AsyncGenerator
from uuid import UUID
from zoneinfo import ZoneInfo

from app.domain.models import Event, ChatMessage
from app.domain.schemas import EventResponse
from app.infrastructure.repositories import EventRepository, ChatRepository
from app.infrastructure.llm import LLMProviderFactory
from app.interfaces.llm import LLMMessage

# 使用上海时区
SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")


class ChatAgent:
    """
    智能对话Agent
    
    核心能力:
    1. 自动判断用户意图（闲聊 vs 需要检索）
    2. 维护多轮对话上下文
    3. 根据需要调用检索工具
    4. 流式输出回答
    """
    
    def __init__(
        self,
        event_repo: EventRepository,
        chat_repo: ChatRepository,
        llm_factory: LLMProviderFactory
    ):
        self.event_repo = event_repo
        self.chat_repo = chat_repo
        self.llm_factory = llm_factory
    
    async def chat_stream(
        self,
        user_id: UUID,
        session_id: UUID,
        message: str
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式对话
        
        Yields:
            SSE 格式的消息:
            - type="thought": 思考步骤
            - type="retrieval": 检索信息
            - type="answer": 答案内容(流式)
            - type="related_events": 相关事件
            - type="done": 完成标记
        """
        print(f"[ChatAgent] New message in session {session_id}: {message[:50]}...")
        
        # 1. 获取历史消息作为上下文
        history = await self.chat_repo.get_recent_messages(session_id, limit=10)
        history_context = self._build_history_context(history)
        
        # 2. 分析用户意图
        yield {
            "type": "thought",
            "step": "intent_analysis",
            "content": {"message": "正在理解你的问题..."},
            "timestamp": time.time()
        }
        
        intent = await self._analyze_intent(message, history_context)
        
        yield {
            "type": "thought",
            "step": "intent_analysis",
            "content": {
                "message": "✓ 意图识别完成",
                "needs_retrieval": intent.get("needs_retrieval", False),
                "intent_type": intent.get("type", "chat"),
                "reasoning": intent.get("reasoning", "")
            },
            "timestamp": time.time()
        }
        
        related_events = []
        retrieval_context = ""
        
        # 3. 如果需要检索
        if intent.get("needs_retrieval", False):
            yield {
                "type": "thought",
                "step": "retrieval",
                "content": {"message": "正在检索相关记录..."},
                "timestamp": time.time()
            }
            
            # 执行检索
            retrieval_result = await self._retrieve_events(
                user_id=user_id,
                query=message,
                intent=intent,
                history_context=history_context
            )
            
            related_events = retrieval_result.get("events", [])
            retrieval_context = retrieval_result.get("context", "")
            
            yield {
                "type": "thought",
                "step": "retrieval",
                "content": {
                    "message": f"✓ 检索完成，找到 {len(related_events)} 条相关记录",
                    "event_count": len(related_events),
                    "keywords": intent.get("keywords", []),
                    "time_range": intent.get("time_range")
                },
                "timestamp": time.time()
            }
        
        # 4. 生成回答
        answer_content = ""
        skip_generation = False
        
        if intent.get("needs_retrieval", False) and len(related_events) == 0:
            no_record_msg = "抱歉，没有找到与您问题相关的屏幕记录。请尝试更具体的关键词或调整时间范围。"
            answer_content = no_record_msg
            yield {
                "type": "answer",
                "content": no_record_msg,
                "timestamp": time.time()
            }
            skip_generation = True
        
        if not skip_generation:
            yield {
                "type": "thought",
                "step": "generation",
                "content": {"message": "正在生成回答..."},
                "timestamp": time.time()
            }
            
            async for chunk in self._generate_response_stream(
                message=message,
                history_context=history_context,
                retrieval_context=retrieval_context,
                intent=intent
            ):
                answer_content += chunk.get("content", "")
                yield chunk
        
        # 5. 保存消息到数据库
        # 保存用户消息
        await self.chat_repo.add_message(
            session_id=session_id,
            role="user",
            content=message
        )
        
        # 保存助手消息
        extra_data = {
            "intent": intent,
            "related_event_ids": [str(e.id) for e in related_events[:5]] if related_events else []
        }
        await self.chat_repo.add_message(
            session_id=session_id,
            role="assistant",
            content=answer_content,
            extra_data=extra_data
        )
        
        # 6. 如果是新会话的第一条消息，自动生成标题
        message_count = await self.chat_repo.get_message_count(session_id)
        if message_count <= 2:  # 第一轮对话
            title = await self._generate_session_title(message, answer_content)
            await self.chat_repo.update_session_title(session_id, user_id, title)
        
        # 7. 返回相关事件
        if related_events:
            yield {
                "type": "related_events",
                "content": [EventResponse.model_validate(e).model_dump(mode='json') for e in related_events[:10]],
                "timestamp": time.time()
            }
        
        yield {
            "type": "done",
            "session_id": str(session_id),
            "timestamp": time.time()
        }
    
    async def _analyze_intent(
        self, 
        message: str, 
        history_context: str
    ) -> Dict[str, Any]:
        """
        分析用户意图，判断是否需要检索
        
        Returns:
            {
                "type": "retrieval" | "chat" | "followup",
                "needs_retrieval": bool,
                "keywords": List[str],
                "time_range": Optional[dict],
                "reasoning": str
            }
        """
        llm = self.llm_factory.get_provider()
        
        now = datetime.now(SHANGHAI_TZ)
        current_info = f"{now.strftime('%Y-%m-%d %H:%M')} {['周一','周二','周三','周四','周五','周六','周日'][now.weekday()]}"
        
        messages = [
            LLMMessage(
                role="system",
                content=f"""你是一个意图分析助手。分析用户消息，判断是否需要检索屏幕记录。

当前时间: {current_info} (北京时间)

**需要检索的情况**:
1. 用户询问自己做过什么、看过什么、用过什么应用
2. 用户想找某个文件、网页、对话内容
3. 用户询问某个时间段的活动
4. 用户提到"那个"、"之前"、"上次"等指代历史内容的词
5. 需要基于屏幕记录回答的问题

**不需要检索的情况**:
1. 纯闲聊、打招呼
2. 询问通用知识（非用户个人历史）
3. 对之前回答的追问/澄清（且不需要更多数据）
4. 用户明确说"不用查"或类似表述

输出JSON格式:
{{
    "type": "retrieval" | "chat" | "followup",
    "needs_retrieval": true | false,
    "keywords": ["关键词1", "关键词2"],
    "time_range": {{"type": "relative", "value": "today"}} | null,
    "reasoning": "简短说明判断依据"
}}

**关键词提取规则**:
- 只在 needs_retrieval=true 时提取关键词
- 提取2-4个字的核心词，不要整句话
- 忽略虚词: 的、在、我、什么、哪个、需要、查找
- 示例: "我昨天看的那个前端文章" -> ["前端", "文章"]

**时间解析**:
- "今天/今日" -> {{"type":"relative","value":"today"}}
- "昨天/昨日" -> {{"type":"relative","value":"yesterday"}}
- "这周/本周" -> {{"type":"relative","value":"this_week"}}
- "上周" -> {{"type":"relative","value":"last_week"}}
- "过去/最近一小时"、"1小时内"、"最近60分钟" -> {{"type":"relative","value":"past_1h"}}
- "过去/最近两小时"、"2小时内"、"最近120分钟" -> {{"type":"relative","value":"past_2h"}}
- "过去/最近24小时"、"一天内" -> {{"type":"relative","value":"past_24h"}}
- 无时间词 -> null

只输出JSON，不要其他内容。"""
            ),
            LLMMessage(
                role="user",
                content=f"""历史对话:
{history_context if history_context else "(新对话，无历史)"}

---
用户新消息: {message}

分析意图:"""
            )
        ]
        
        try:
            response = await llm.generate_text(messages, temperature=0.1, max_tokens=500)
            content = response.content.strip()
            
            # 清理markdown
            if "```" in content:
                parts = content.split("```")
                for part in parts:
                    part = part.strip()
                    if part.startswith("json"):
                        part = part[4:].strip()
                    if part.startswith("{"):
                        content = part
                        break
            
            result = json.loads(content)
            
            # 确保必需字段
            if "needs_retrieval" not in result:
                result["needs_retrieval"] = result.get("type") == "retrieval"
            if "keywords" not in result:
                result["keywords"] = []
            
            # 兜底强化：小时级时间短语强制检索并补齐 time_range
            lowered_msg = message.lower()
            time_range = result.get("time_range")
            one_hour_keys = ["过去一个小时", "过去一小时", "最近一个小时", "最近一小时", "最近1小时", "1小时内", "一个小时内", "一小时内", "近一小时", "这一小时", "这一个小时", "过去60分钟", "最近60分钟", "60分钟内", "past hour", "last hour", "past 1 hour", "last 1 hour"]
            two_hour_keys = ["过去两小时", "过去2小时", "最近两小时", "最近2小时", "2小时内", "两个小时内", "两小时内", "120分钟", "past 2 hours", "last 2 hours"]
            day_keys = ["过去24小时", "最近24小时", "24小时内", "一天内", "past 24 hours", "last 24 hours"]
            
            def set_time_range_if_empty(value: str):
                nonlocal time_range
                if not time_range:
                    time_range = {"type": "relative", "value": value}
                    result["time_range"] = time_range
            
            if any(key in lowered_msg for key in one_hour_keys):
                set_time_range_if_empty("past_1h")
            elif any(key in lowered_msg for key in two_hour_keys):
                set_time_range_if_empty("past_2h")
            elif any(key in lowered_msg for key in day_keys):
                set_time_range_if_empty("past_24h")
            
            # 有时间范围就一定需要检索
            if time_range:
                result["needs_retrieval"] = True
                result["type"] = "retrieval"
            
            print(f"[ChatAgent] Intent analysis: {result}")
            return result
            
        except Exception as e:
            print(f"[ChatAgent] Intent analysis failed: {e}")
            # 降级：简单规则判断
            return self._fallback_intent_analysis(message)
    
    def _fallback_intent_analysis(self, message: str) -> Dict[str, Any]:
        """降级意图分析"""
        # 检索触发词
        retrieval_triggers = [
            "做了什么", "做了啥", "干了什么", "干了啥",
            "在做什么", "在干什么", "看了什么", "看了啥",
            "用过", "打开过", "那个", "之前", "上次",
            "找", "搜", "查", "哪个", "什么时候",
            "今天", "昨天", "上周", "本周", "最近",
            "一小时", "1小时", "两小时", "2小时", "小时内", "60分钟", "120分钟",
            "微信", "浏览器", "VSCode", "代码", "文档",
            "会议", "邮件", "聊天"
        ]
        
        needs_retrieval = any(trigger in message for trigger in retrieval_triggers)
        
        # 简单时间检测
        time_range = None
        lowered = message.lower()
        one_hour_keys = ["过去一个小时", "过去一小时", "最近一个小时", "最近一小时", "最近1小时", "1小时内", "一个小时内", "一小时内", "近一小时", "这一小时", "这一个小时", "过去60分钟", "最近60分钟", "60分钟内", "past hour", "last hour", "past 1 hour", "last 1 hour"]
        two_hour_keys = ["过去两小时", "过去2小时", "最近两小时", "最近2小时", "2小时内", "两个小时内", "两小时内", "120分钟", "past 2 hours", "last 2 hours"]
        day_keys = ["过去24小时", "最近24小时", "24小时内", "一天内", "past 24 hours", "last 24 hours"]
        
        if "今天" in message or "今日" in message:
            time_range = {"type": "relative", "value": "today"}
        elif "昨天" in message or "昨日" in message:
            time_range = {"type": "relative", "value": "yesterday"}
        elif "本周" in message or "这周" in message:
            time_range = {"type": "relative", "value": "this_week"}
        elif "上周" in message:
            time_range = {"type": "relative", "value": "last_week"}
        elif any(key in lowered for key in one_hour_keys):
            time_range = {"type": "relative", "value": "past_1h"}
        elif any(key in lowered for key in two_hour_keys):
            time_range = {"type": "relative", "value": "past_2h"}
        elif any(key in lowered for key in day_keys):
            time_range = {"type": "relative", "value": "past_24h"}
        
        # 只要识别出时间范围就强制检索
        if time_range:
            needs_retrieval = True
        
        return {
            "type": "retrieval" if needs_retrieval else "chat",
            "needs_retrieval": needs_retrieval,
            "keywords": [],
            "time_range": time_range,
            "reasoning": "规则匹配(LLM不可用)"
        }
    
    async def _retrieve_events(
        self,
        user_id: UUID,
        query: str,
        intent: Dict[str, Any],
        history_context: str
    ) -> Dict[str, Any]:
        """
        执行检索
        """
        keywords = intent.get("keywords", []) or []
        time_range = intent.get("time_range")

        # 兜底时间解析：LLM 未识别时，补充过去1小时/若干小时的规则
        if not time_range:
            lowered_query = query.lower()
            one_hour_keys = ["过去一个小时", "过去一小时", "最近一个小时", "最近一小时", "最近1小时", "1小时内", "一个小时内", "一小时内", "近一小时", "这一小时", "这一个小时", "过去60分钟", "最近60分钟", "60分钟内", "past hour", "last hour", "past 1 hour", "last 1 hour"]
            two_hour_keys = ["过去两小时", "过去2小时", "最近两小时", "最近2小时", "2小时内", "两个小时内", "两小时内", "120分钟", "past 2 hours", "last 2 hours"]
            day_keys = ["过去24小时", "最近24小时", "24小时内", "一天内", "past 24 hours", "last 24 hours"]
            if any(key in lowered_query for key in one_hour_keys):
                time_range = {"type": "relative", "value": "past_1h"}
            elif any(key in lowered_query for key in two_hour_keys):
                time_range = {"type": "relative", "value": "past_2h"}
            elif any(key in lowered_query for key in day_keys):
                time_range = {"type": "relative", "value": "past_24h"}

        # 如果没有关键词，直接用完整问题做向量检索
        if not keywords:
            keywords = [query]
        
        # 解析时间范围
        start_time, end_time = self._parse_time_range(time_range)
        
        events = []
        
        # 策略1: 如果有关键词，用向量检索
        if keywords:
            try:
                embedding_provider = self.llm_factory.get_embedding_provider()
                
                for kw in keywords[:3]:
                    query_embedding = await embedding_provider.generate_embedding(kw)
                    
                    results = await self.event_repo.vector_search(
                        user_id=user_id,
                        query_vector=query_embedding.embedding,
                        top_k=10,
                        start_time=start_time,
                        end_time=end_time
                    )
                    
                    for event, score in results:
                        if event not in events:
                            events.append(event)
            except Exception as e:
                print(f"[ChatAgent] Vector search failed: {e}")
        
        # 策略2: 时间范围检索（如果结果太少或无关键词）
        if len(events) < 5 and (start_time or end_time):
            try:
                time_events = await self.event_repo.find_by_time_range(
                    user_id=user_id,
                    start=start_time,
                    end=end_time,
                    limit=50
                )
                
                for event in time_events:
                    if event not in events:
                        events.append(event)
            except Exception as e:
                print(f"[ChatAgent] Time range search failed: {e}")
        
        # 构建上下文
        context = self._build_events_context(events[:20])
        
        return {
            "events": events[:20],
            "context": context
        }
    
    def _parse_time_range(self, time_range: Optional[dict]) -> tuple:
        """解析时间范围"""
        if not time_range or not time_range.get("value"):
            return None, None
        
        now = datetime.now(SHANGHAI_TZ)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        value = time_range.get("value", "").lower()
        
        time_mappings = {
            "today": (today_start, now),
            "yesterday": (today_start - timedelta(days=1), today_start - timedelta(seconds=1)),
            "this_week": (today_start - timedelta(days=now.weekday()), now),
            "last_week": (
                today_start - timedelta(days=now.weekday() + 7),
                today_start - timedelta(days=now.weekday()) - timedelta(seconds=1)
            ),
            "past_1h": (now - timedelta(hours=1), now),
            "past_2h": (now - timedelta(hours=2), now),
            "past_24h": (now - timedelta(hours=24), now),
        }
        
        result = time_mappings.get(value)
        if result:
            start, end = result
            # 转换为UTC
            start_utc = start.astimezone(timezone.utc).replace(tzinfo=None)
            end_utc = end.astimezone(timezone.utc).replace(tzinfo=None)
            return start_utc, end_utc
        
        return None, None
    
    async def _generate_response_stream(
        self,
        message: str,
        history_context: str,
        retrieval_context: str,
        intent: Dict[str, Any]
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """流式生成回答"""
        llm = self.llm_factory.get_provider()
        
        # 构建系统提示
        if intent.get("needs_retrieval"):
            system_content = """你是 EchoFlow 的智能助手，帮助用户回忆和分析他们的屏幕活动历史。

你可以访问用户的屏幕记录，包括应用使用、网页浏览、文档编辑等。

回答要求:
1. 基于检索到的记录回答，不要编造
2. 如果记录中有具体时间、应用、内容，要明确指出
3. 如果信息不足或未检索到任何记录，要诚实说明“未找到相关记录”，不要猜测
4. 友好、简洁、自然地对话
5. 使用中文回答"""
        else:
            system_content = """你是 EchoFlow 的智能助手，一个帮助用户管理和回顾屏幕历史的AI伴侣。

当用户不需要查询历史记录时，你可以:
1. 友好地闲聊
2. 回答通用问题
3. 帮助用户理解如何使用 EchoFlow
4. 引导用户描述他们想找的内容

保持友好、自然的对话风格。使用中文回答。"""
        
        # 构建用户消息
        user_content_parts = []
        
        if history_context:
            user_content_parts.append(f"历史对话:\n{history_context}\n---")
        
        if retrieval_context:
            user_content_parts.append(f"检索到的屏幕记录:\n{retrieval_context}\n---")
        elif intent.get("needs_retrieval"):
            user_content_parts.append("检索到的屏幕记录: （未找到相关记录）\n---")
        
        user_content_parts.append(f"用户: {message}")
        
        messages = [
            LLMMessage(role="system", content=system_content),
            LLMMessage(role="user", content="\n\n".join(user_content_parts))
        ]
        
        # 流式生成
        CHARS_PER_CHUNK = 3
        DELAY_MS = 15
        temperature = 0.35 if intent.get("needs_retrieval") else 0.7
        
        async def simulate_typing(text: str):
            for i in range(0, len(text), CHARS_PER_CHUNK):
                chunk = text[i:i + CHARS_PER_CHUNK]
                yield {
                    "type": "answer",
                    "content": chunk,
                    "timestamp": time.time()
                }
                await asyncio.sleep(DELAY_MS / 1000)
        
        try:
            async for chunk in llm.generate_text_stream(messages, temperature=temperature, max_tokens=2000):
                if not chunk:
                    continue
                
                if len(chunk) > CHARS_PER_CHUNK:
                    async for small_chunk in simulate_typing(chunk):
                        yield small_chunk
                else:
                    yield {
                        "type": "answer",
                        "content": chunk,
                        "timestamp": time.time()
                    }
                    await asyncio.sleep(0)
                    
        except Exception as e:
            print(f"[ChatAgent] Stream generation failed: {e}")
            # 降级到非流式
            try:
                response = await llm.generate_text(messages, temperature=temperature, max_tokens=2000)
                async for small_chunk in simulate_typing(response.content):
                    yield small_chunk
            except Exception as e2:
                print(f"[ChatAgent] Fallback also failed: {e2}")
                yield {
                    "type": "answer",
                    "content": "抱歉，生成回答时出错了。请重试。",
                    "timestamp": time.time()
                }
    
    async def _generate_session_title(self, user_message: str, assistant_response: str) -> str:
        """生成会话标题"""
        llm = self.llm_factory.get_provider()
        
        try:
            messages = [
                LLMMessage(
                    role="system",
                    content="根据对话生成一个简短的标题（不超过15个字）。只输出标题，不要引号或其他内容。"
                ),
                LLMMessage(
                    role="user",
                    content=f"用户: {user_message[:100]}\n助手: {assistant_response[:100]}"
                )
            ]
            
            response = await llm.generate_text(messages, temperature=0.3, max_tokens=30)
            title = response.content.strip().strip('"\'')
            
            # 限制长度
            if len(title) > 20:
                title = title[:17] + "..."
            
            return title or "新对话"
            
        except Exception as e:
            print(f"[ChatAgent] Title generation failed: {e}")
            # 降级：取用户消息前几个字
            return user_message[:15] + "..." if len(user_message) > 15 else user_message
    
    def _build_history_context(self, messages: List[ChatMessage]) -> str:
        """构建历史对话上下文"""
        if not messages:
            return ""
        
        parts = []
        for msg in messages:
            role_name = "用户" if msg.role == "user" else "助手"
            # 截断过长的消息
            content = msg.content
            if len(content) > 300:
                content = content[:300] + "..."
            parts.append(f"{role_name}: {content}")
        
        return "\n".join(parts)
    
    def _build_events_context(self, events: List[Event]) -> str:
        """构建事件上下文"""
        if not events:
            return ""
        
        parts = []
        for i, event in enumerate(events[:15], 1):
            # 转换时间
            utc_time = event.timestamp.replace(tzinfo=timezone.utc) if event.timestamp.tzinfo is None else event.timestamp
            local_time = utc_time.astimezone(SHANGHAI_TZ)
            
            lines = [f"[{i}] {local_time.strftime('%Y-%m-%d %H:%M')}"]
            
            if event.app_name:
                lines.append(f"    应用: {event.app_name}")
            
            if event.window_title:
                title = event.window_title[:60] + "..." if len(event.window_title) > 60 else event.window_title
                lines.append(f"    窗口: {title}")
            
            if event.ocr_summary:
                lines.append(f"    描述: {event.ocr_summary}")
            elif event.ocr_text:
                ocr = event.ocr_text[:150] + "..." if len(event.ocr_text) > 150 else event.ocr_text
                lines.append(f"    内容: {ocr}")
            
            parts.append("\n".join(lines))
        
        return "\n\n".join(parts)
