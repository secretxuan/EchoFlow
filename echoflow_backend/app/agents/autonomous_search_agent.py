"""
Autonomous Search Agent - 基于新架构的自主搜索智能体

使用 ReAct 循环实现自主探索式搜索:
1. Observe: 观察用户问题
2. Orient: 分析意图，制定策略
3. Decide: 决定下一步动作（工具调用或回答）
4. Act: 执行动作
"""
import asyncio
import json
import time
from datetime import datetime, timedelta, timezone
from typing import Any, AsyncIterator, Dict, List, Optional
from uuid import UUID
from zoneinfo import ZoneInfo

from app.domain.models import Event
from app.domain.schemas import EventResponse
from app.infrastructure.repositories import EventRepository
from app.infrastructure.llm import LLMProviderFactory
from app.interfaces.llm import LLMMessage

# 导入核心架构
from app.core.agent import BaseAgent, AgentConfig, AgentContext, AgentState
from app.core.schema import Action, ActionType, Message, MessageRole, Observation
from app.core.tools import ToolRegistry, BaseTool, ToolParameter, ToolResult, ParameterType
from app.core.memory import ShortTermMemory, Scratchpad
from app.core.planning import Planner, Critic, Evaluation
from app.core.prompt import PromptBuilder, SEARCH_ASSISTANT

# 时区
SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")


# ==================== 工具定义 ====================

class AnalyzeQuestionTool(BaseTool):
    """分析用户问题，提取意图和关键词"""
    
    def __init__(self, llm_factory: LLMProviderFactory):
        self._llm_factory = llm_factory
    
    @property
    def name(self) -> str:
        return "analyze_question"
    
    @property
    def description(self) -> str:
        return "深度分析用户问题，提取搜索意图、关键词和时间范围"
    
    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="question",
                description="用户的原始问题",
                param_type=ParameterType.STRING,
                required=True
            )
        ]
    
    async def execute(self, **kwargs) -> ToolResult:
        question = kwargs.get("question", "")
        if not question:
            return ToolResult.fail("问题不能为空")
        
        llm = self._llm_factory.get_provider()
        now = datetime.now(SHANGHAI_TZ)
        
        messages = [
            LLMMessage(
                role="system",
                content=f"""你是搜索意图分析专家。分析用户问题并输出JSON。

当前时间: {now.strftime('%Y-%m-%d %H:%M')} (北京时间)

输出格式:
{{
    "query_type": "summary|specific|statistics",
    "intent": "find_activity|find_content|find_app|summarize|general",
    "keywords": ["关键词1", "关键词2"],
    "time_range": {{"type": "relative|absolute", "value": "today|yesterday|this_week|..."}},
    "requires_full_scan": true|false,
    "confidence": 0.0-1.0,
    "reasoning": "分析依据"
}}

关键词提取规则:
- 拆分为2-4字的独立词语
- 过滤虚词: 的、在、是、什么、做、了、关于

只输出JSON。"""
            ),
            LLMMessage(role="user", content=question)
        ]
        
        try:
            response = await llm.generate_text(messages, temperature=0.1, max_tokens=500)
            content = response.content.strip()
            
            # 清理markdown
            if "```" in content:
                for part in content.split("```"):
                    part = part.strip()
                    if part.startswith("json"):
                        part = part[4:].strip()
                    if part.startswith("{"):
                        content = part
                        break
            
            result = json.loads(content)
            return ToolResult.ok(result)
            
        except Exception as e:
            # 降级分析
            return ToolResult.ok(self._fallback_analyze(question))
    
    def _fallback_analyze(self, question: str) -> Dict[str, Any]:
        """规则降级分析"""
        time_range = None
        for value, patterns in {
            "today": ["今天", "今日"],
            "yesterday": ["昨天", "昨日"],
            "this_week": ["本周", "这周", "最近"],
        }.items():
            if any(p in question for p in patterns):
                time_range = {"type": "relative", "value": value}
                break
        
        is_summary = any(p in question for p in ["做了什么", "干了什么", "总结"])
        
        return {
            "query_type": "summary" if is_summary else "specific",
            "intent": "summarize" if is_summary else "general",
            "keywords": [],
            "time_range": time_range,
            "requires_full_scan": is_summary,
            "confidence": 0.5,
            "reasoning": "规则分析"
        }


class SearchEventsTool(BaseTool):
    """搜索用户活动事件"""
    
    def __init__(self, event_repo: EventRepository, llm_factory: LLMProviderFactory):
        self._event_repo = event_repo
        self._llm_factory = llm_factory
    
    @property
    def name(self) -> str:
        return "search_events"
    
    @property
    def description(self) -> str:
        return "搜索用户的屏幕活动记录，支持关键词和时间范围过滤"
    
    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(name="user_id", description="用户ID", required=True),
            ToolParameter(name="keywords", description="关键词列表(JSON数组)", param_type=ParameterType.STRING, required=False),
            ToolParameter(name="start_time", description="开始时间ISO格式", required=False),
            ToolParameter(name="end_time", description="结束时间ISO格式", required=False),
            ToolParameter(name="mode", description="搜索模式: keyword/full_scan", required=False, default="keyword"),
            ToolParameter(name="limit", description="结果数量限制", param_type=ParameterType.INTEGER, required=False, default=50)
        ]
    
    async def execute(self, **kwargs) -> ToolResult:
        user_id = kwargs.get("user_id")
        if not user_id:
            return ToolResult.fail("缺少user_id")
        
        try:
            user_id = UUID(str(user_id))
        except:
            return ToolResult.fail("无效的user_id")
        
        keywords_str = kwargs.get("keywords", "[]")
        try:
            keywords = json.loads(keywords_str) if isinstance(keywords_str, str) else keywords_str
        except:
            keywords = []
        
        start_time = self._parse_time(kwargs.get("start_time"))
        end_time = self._parse_time(kwargs.get("end_time"))
        mode = kwargs.get("mode", "keyword")
        limit = int(kwargs.get("limit", 50))
        
        try:
            if mode == "full_scan":
                events = await self._full_scan(user_id, start_time, end_time, keywords, limit)
            else:
                events = await self._keyword_search(user_id, keywords, start_time, end_time, limit)
            
            # 转换为可序列化格式
            event_data = []
            for event in events:
                utc_time = event.timestamp.replace(tzinfo=timezone.utc) if event.timestamp.tzinfo is None else event.timestamp
                local_time = utc_time.astimezone(SHANGHAI_TZ)
                
                event_data.append({
                    "id": str(event.id),
                    "timestamp": local_time.strftime("%Y-%m-%d %H:%M"),
                    "app_name": event.app_name,
                    "window_title": event.window_title[:80] if event.window_title else None,
                    "activity_type": event.activity_type,
                    "summary": event.ocr_summary or (event.ocr_text[:100] if event.ocr_text else None)
                })
            
            return ToolResult.ok({
                "count": len(event_data),
                "events": event_data,
                "mode": mode
            })
            
        except Exception as e:
            return ToolResult.fail(f"搜索失败: {str(e)}")
    
    def _parse_time(self, time_str: Optional[str]) -> Optional[datetime]:
        if not time_str:
            return None
        try:
            dt = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
            return dt.replace(tzinfo=None) if dt.tzinfo else dt
        except:
            return None
    
    async def _full_scan(self, user_id: UUID, start: Optional[datetime], end: Optional[datetime], 
                         keywords: List[str], limit: int) -> List[Event]:
        """全量扫描"""
        events = []
        if start and end:
            events = await self._event_repo.find_by_time_range(user_id, start, end, limit * 2, 0)
        else:
            from sqlalchemy import select
            from app.domain.models import Event as EventModel
            stmt = select(EventModel).where(EventModel.user_id == user_id).order_by(EventModel.timestamp.desc()).limit(limit * 2)
            result = await self._event_repo.session.execute(stmt)
            events = list(result.scalars().all())
        
        # 关键词过滤
        if keywords:
            keywords_lower = [kw.lower() for kw in keywords]
            filtered = []
            for event in events:
                text = f"{event.ocr_text or ''} {event.ocr_summary or ''} {event.window_title or ''} {event.app_name or ''}".lower()
                if any(kw in text for kw in keywords_lower):
                    filtered.append(event)
            events = filtered if filtered else events
        
        return events[:limit]
    
    async def _keyword_search(self, user_id: UUID, keywords: List[str], start: Optional[datetime],
                              end: Optional[datetime], limit: int) -> List[Event]:
        """关键词向量搜索"""
        if not keywords:
            return []
        
        all_results = []
        for kw in keywords[:3]:  # 最多3个关键词
            try:
                embedding = self._llm_factory.get_embedding_provider()
                query_vec = await embedding.generate_embedding(kw)
                
                results = await self._event_repo.vector_search(
                    user_id=user_id,
                    query_vector=query_vec.embedding,
                    top_k=limit // len(keywords),
                    start_time=start,
                    end_time=end
                )
                all_results.extend([e for e, _ in results])
            except:
                pass
        
        # 去重
        seen = set()
        unique = []
        for event in all_results:
            if event.id not in seen:
                seen.add(event.id)
                unique.append(event)
        
        return unique[:limit]


class SummarizeEventsTool(BaseTool):
    """摘要事件列表"""
    
    def __init__(self, llm_factory: LLMProviderFactory):
        self._llm_factory = llm_factory
    
    @property
    def name(self) -> str:
        return "summarize_events"
    
    @property
    def description(self) -> str:
        return "对一批事件进行摘要，提取与问题相关的关键信息"
    
    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(name="events", description="事件列表(JSON)", param_type=ParameterType.STRING, required=True),
            ToolParameter(name="question", description="用户问题", required=True),
            ToolParameter(name="batch_index", description="批次索引", param_type=ParameterType.INTEGER, required=False, default=1)
        ]
    
    async def execute(self, **kwargs) -> ToolResult:
        events_str = kwargs.get("events", "[]")
        question = kwargs.get("question", "")
        batch_index = kwargs.get("batch_index", 1)
        
        try:
            events = json.loads(events_str) if isinstance(events_str, str) else events_str
        except:
            return ToolResult.fail("无效的events格式")
        
        if not events:
            return ToolResult.ok({"summary": "无事件", "relevant": False})
        
        # 构建上下文
        context_lines = []
        for i, e in enumerate(events[:15], 1):
            line = f"[{i}] {e.get('timestamp', '')} | {e.get('app_name', '')} | {e.get('window_title', '')}"
            if e.get('summary'):
                line += f" | {e['summary'][:100]}"
            context_lines.append(line)
        
        llm = self._llm_factory.get_provider()
        messages = [
            LLMMessage(
                role="system",
                content="你是信息提取专家。从屏幕记录中提取与问题相关的关键信息。只输出要点，不要编造。如果无关输出'无相关信息'。"
            ),
            LLMMessage(
                role="user",
                content=f"问题: {question}\n\n记录(批次{batch_index}):\n" + "\n".join(context_lines) + "\n\n提取关键信息:"
            )
        ]
        
        try:
            response = await llm.generate_text(messages, temperature=0.3, max_tokens=800)
            summary = response.content.strip()
            
            return ToolResult.ok({
                "summary": summary,
                "relevant": "无相关信息" not in summary,
                "event_count": len(events),
                "batch_index": batch_index
            })
        except Exception as e:
            return ToolResult.fail(f"摘要失败: {str(e)}")


# ==================== 自主搜索智能体 ====================

class AutonomousSearchAgentConfig(AgentConfig):
    """搜索智能体配置"""
    name: str = "AutonomousSearchAgent"
    max_iterations: int = 8
    batch_size: int = 15
    multi_round_threshold: int = 25
    enable_critic: bool = True


class AutonomousSearchAgent(BaseAgent):
    """
    自主搜索智能体
    
    实现 OODA 循环:
    - Observe: 观察问题和当前状态
    - Orient: 分析意图，决定策略
    - Decide: 选择下一步行动
    - Act: 执行并观察结果
    """
    
    def __init__(
        self,
        event_repo: EventRepository,
        llm_factory: LLMProviderFactory,
        config: Optional[AutonomousSearchAgentConfig] = None
    ):
        self._config = config or AutonomousSearchAgentConfig()
        
        # 初始化工具注册表
        tool_registry = ToolRegistry()
        tool_registry.register(AnalyzeQuestionTool(llm_factory), "analysis")
        tool_registry.register(SearchEventsTool(event_repo, llm_factory), "search")
        tool_registry.register(SummarizeEventsTool(llm_factory), "analysis")
        
        super().__init__(self._config, tool_registry)
        
        self.event_repo = event_repo
        self.llm_factory = llm_factory
        
        # 记忆系统
        self.short_term = ShortTermMemory(capacity=30)
        self.scratchpad = Scratchpad()
        
        # 规划与评估
        self.planner = Planner(llm_caller=self._llm_call)
        self.critic = Critic(llm_caller=self._llm_call) if self._config.enable_critic else None
    
    async def _llm_call(self, messages: List[Dict], **kwargs) -> Dict:
        """LLM调用适配器"""
        llm = self.llm_factory.get_provider()
        llm_messages = [LLMMessage(role=m["role"], content=m["content"]) for m in messages]
        response = await llm.generate_text(llm_messages, **kwargs)
        return {"content": response.content}
    
    async def search(self, user_id: UUID, question: str, top_k: int = 20) -> Dict[str, Any]:
        """执行搜索（非流式）"""
        result = {"question": question, "answer": "", "related_events": [], "search_info": {}}
        
        async for msg in self.search_stream(user_id, question, top_k):
            if msg.get("type") == "answer":
                result["answer"] += msg.get("content", "")
            elif msg.get("type") == "related_events":
                result["related_events"] = msg.get("content", [])
            elif msg.get("type") == "data":
                result["search_info"] = msg.get("content", {})
        
        return result
    
    async def search_stream(self, user_id: UUID, question: str, top_k: int = 20) -> AsyncIterator[Dict[str, Any]]:
        """
        流式搜索 - 核心 OODA 循环
        """
        self.scratchpad.clear()
        self.short_term.clear()
        
        # ===== OBSERVE: 观察问题 =====
        yield {"type": "thought", "step": "observe", "content": {"message": "正在分析问题..."}, "timestamp": time.time()}
        
        self.scratchpad.add_step(f"收到问题: {question}")
        
        # 分析问题
        analyze_result = await self.tools.execute("analyze_question", question=question)
        
        if not analyze_result.success:
            yield {"type": "error", "content": f"问题分析失败: {analyze_result.error}", "timestamp": time.time()}
            return
        
        analysis = analyze_result.data
        self.scratchpad.add_finding(f"意图分析: {json.dumps(analysis, ensure_ascii=False)}")
        
        yield {
            "type": "thought", 
            "step": "orient",
            "content": {
                "message": "✓ 意图识别完成",
                "query_type": analysis.get("query_type"),
                "intent": analysis.get("intent"),
                "keywords": analysis.get("keywords", []),
                "time_range": analysis.get("time_range"),
                "confidence": analysis.get("confidence", 0)
            },
            "timestamp": time.time()
        }
        
        # ===== ORIENT: 确定策略 =====
        yield {"type": "thought", "step": "strategy", "content": {"message": "正在制定检索策略..."}, "timestamp": time.time()}
        
        strategy = self._determine_strategy(analysis)
        self.scratchpad.add_step(f"策略: {strategy['mode']}, 限制: {strategy['limit']}")
        
        yield {
            "type": "thought",
            "step": "strategy",
            "content": {
                "message": "✓ 策略确定",
                "mode": strategy["mode"],
                "limit": strategy["limit"],
                "reasoning": strategy["reasoning"]
            },
            "timestamp": time.time()
        }
        
        # ===== DECIDE & ACT: 执行搜索 =====
        yield {"type": "thought", "step": "search", "content": {"message": "正在检索数据..."}, "timestamp": time.time()}
        
        # 解析时间范围
        start_time, end_time = self._parse_time_range(analysis.get("time_range"))
        
        search_result = await self.tools.execute(
            "search_events",
            user_id=str(user_id),
            keywords=json.dumps(analysis.get("keywords", [])),
            start_time=start_time.isoformat() if start_time else None,
            end_time=end_time.isoformat() if end_time else None,
            mode=strategy["mode"],
            limit=strategy["limit"]
        )
        
        if not search_result.success:
            yield {"type": "error", "content": f"搜索失败: {search_result.error}", "timestamp": time.time()}
            return
        
        events = search_result.data.get("events", [])
        event_count = len(events)
        
        self.scratchpad.add_finding(f"检索到 {event_count} 条记录")
        
        # 统计应用分布
        app_stats = {}
        for e in events:
            app = e.get("app_name", "未知")
            app_stats[app] = app_stats.get(app, 0) + 1
        top_apps = sorted(app_stats.items(), key=lambda x: x[1], reverse=True)[:5]
        
        need_multi_round = event_count > self._config.multi_round_threshold
        
        yield {
            "type": "data",
            "step": "retrieval",
            "content": {
                "message": "✓ 检索完成",
                "found_count": event_count,
                "analysis_mode": "多轮迭代" if need_multi_round else "单轮分析",
                "time_range": {
                    "start": start_time.strftime("%Y-%m-%d %H:%M") if start_time else None,
                    "end": end_time.strftime("%Y-%m-%d %H:%M") if end_time else None
                },
                "top_apps": [{"app": app, "count": cnt} for app, cnt in top_apps]
            },
            "timestamp": time.time()
        }
        
        # ===== 生成答案 =====
        if not events:
            yield {"type": "answer", "content": "抱歉，没有找到与您问题相关的屏幕记录。", "timestamp": time.time()}
        elif need_multi_round:
            # 多轮迭代分析
            async for msg in self._multi_round_analysis(question, events, analysis):
                yield msg
        else:
            # 单轮分析
            async for msg in self._single_round_analysis(question, events, analysis):
                yield msg
        
        # 返回相关事件
        yield {
            "type": "related_events",
            "content": events[:top_k],
            "timestamp": time.time()
        }
        
        yield {"type": "done", "timestamp": time.time()}
    
    def _determine_strategy(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """确定搜索策略"""
        query_type = analysis.get("query_type", "specific")
        requires_full = analysis.get("requires_full_scan", False)
        has_keywords = bool(analysis.get("keywords"))
        
        if query_type in ["summary", "statistics"] or requires_full:
            return {
                "mode": "full_scan",
                "limit": 200,
                "reasoning": f"{query_type}类问题需要全量扫描"
            }
        
        if has_keywords:
            return {
                "mode": "keyword",
                "limit": 50,
                "reasoning": f"使用关键词向量检索"
            }
        
        return {
            "mode": "full_scan",
            "limit": 100,
            "reasoning": "默认全量扫描"
        }
    
    def _parse_time_range(self, time_range: Optional[Dict]) -> tuple:
        """解析时间范围"""
        if not time_range or not time_range.get("value"):
            return None, None
        
        now = datetime.now(SHANGHAI_TZ)
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        value = time_range.get("value", "").lower()
        
        mappings = {
            "today": (today, now),
            "yesterday": (today - timedelta(days=1), today - timedelta(seconds=1)),
            "this_week": (today - timedelta(days=now.weekday()), now),
            "last_week": (today - timedelta(days=now.weekday() + 7), today - timedelta(days=now.weekday()) - timedelta(seconds=1)),
        }
        
        result = mappings.get(value)
        if result:
            start, end = result
            # 转UTC
            return start.astimezone(timezone.utc).replace(tzinfo=None), end.astimezone(timezone.utc).replace(tzinfo=None)
        
        return None, None
    
    async def _multi_round_analysis(self, question: str, events: List[Dict], analysis: Dict) -> AsyncIterator[Dict]:
        """多轮迭代分析"""
        import math
        
        batch_size = self._config.batch_size
        total_batches = math.ceil(len(events) / batch_size)
        
        yield {
            "type": "thought",
            "step": "multi_round",
            "content": {
                "message": f"数据量较大({len(events)}条)，启动多轮分析...",
                "total_batches": total_batches
            },
            "timestamp": time.time()
        }
        
        # 分批摘要
        summaries = []
        for batch_idx in range(total_batches):
            start_idx = batch_idx * batch_size
            batch_events = events[start_idx:start_idx + batch_size]
            
            yield {
                "type": "thought",
                "step": "batch",
                "content": {"message": f"分析第 {batch_idx + 1}/{total_batches} 批..."},
                "timestamp": time.time()
            }
            
            result = await self.tools.execute(
                "summarize_events",
                events=json.dumps(batch_events),
                question=question,
                batch_index=batch_idx + 1
            )
            
            if result.success and result.data.get("relevant"):
                summaries.append({
                    "batch": batch_idx + 1,
                    "summary": result.data.get("summary", ""),
                    "count": result.data.get("event_count", 0)
                })
            
            yield {
                "type": "thought",
                "step": "batch",
                "content": {"message": f"✓ 第 {batch_idx + 1} 批完成", "relevant": result.data.get("relevant", False) if result.success else False},
                "timestamp": time.time()
            }
        
        # 综合分析
        yield {"type": "thought", "step": "synthesis", "content": {"message": f"综合 {len(summaries)} 批结果..."}, "timestamp": time.time()}
        
        if not summaries:
            yield {"type": "answer", "content": "分析完所有记录后，没有找到与您问题直接相关的信息。", "timestamp": time.time()}
            return
        
        # 构建综合上下文
        synthesis_context = "\n\n".join([
            f"【批次 {s['batch']}】({s['count']}条)\n{s['summary']}"
            for s in summaries
        ])
        
        # 生成最终答案
        async for msg in self._generate_final_answer(question, synthesis_context, len(events), analysis, is_synthesized=True):
            yield msg
    
    async def _single_round_analysis(self, question: str, events: List[Dict], analysis: Dict) -> AsyncIterator[Dict]:
        """单轮分析"""
        yield {"type": "thought", "step": "generation", "content": {"message": "正在生成回答..."}, "timestamp": time.time()}
        
        # 构建上下文
        context_lines = []
        for i, e in enumerate(events[:20], 1):
            line = f"[{i}] {e.get('timestamp', '')} | {e.get('app_name', '')}"
            if e.get('window_title'):
                line += f" | {e['window_title']}"
            if e.get('summary'):
                line += f"\n    {e['summary']}"
            context_lines.append(line)
        
        context = "\n".join(context_lines)
        
        async for msg in self._generate_final_answer(question, context, len(events), analysis):
            yield msg
    
    async def _generate_final_answer(self, question: str, context: str, event_count: int, 
                                     analysis: Dict, is_synthesized: bool = False) -> AsyncIterator[Dict]:
        """生成最终答案"""
        llm = self.llm_factory.get_provider()
        intent = analysis.get("intent", "general")
        
        intent_prompts = {
            "find_activity": "准确描述用户在做什么活动",
            "find_content": "找出与问题相关的具体内容",
            "find_app": "列出相关应用及使用情况",
            "summarize": "概括总结这段时间的活动",
            "general": "根据记录回答问题"
        }
        
        system_prompt = f"""你是 EchoFlow 智能助手，帮助用户回忆屏幕活动历史。

任务: {intent_prompts.get(intent, intent_prompts['general'])}

要求:
1. 简洁准确，直接回答
2. 明确指出具体时间、应用、内容
3. 信息不足时诚实说明
4. 使用中文"""
        
        content_type = "汇总信息" if is_synthesized else "屏幕记录"
        
        messages = [
            LLMMessage(role="system", content=system_prompt),
            LLMMessage(role="user", content=f"{content_type}({event_count}条):\n\n{context}\n\n问题: {question}\n\n回答:")
        ]
        
        try:
            async for chunk in llm.generate_text_stream(messages, temperature=0.5, max_tokens=1500):
                yield {"type": "answer", "content": chunk, "timestamp": time.time()}
        except Exception as e:
            # 降级
            try:
                response = await llm.generate_text(messages, temperature=0.5, max_tokens=1500)
                yield {"type": "answer", "content": response.content, "timestamp": time.time()}
            except:
                yield {"type": "answer", "content": f"分析了 {event_count} 条记录，但生成回答时出错。", "timestamp": time.time()}
    
    # BaseAgent 必需实现
    async def _think(self, task: str, **kwargs) -> Action:
        """思考下一步动作"""
        # 这里简化实现，实际逻辑在 search_stream 中
        return Action.respond("思考完成")
