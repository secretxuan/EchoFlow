"""
搜索Agent
智能分析用户问题，提取关键词，多维度检索后聚合结果
"""
import asyncio
import json
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any
from uuid import UUID
from zoneinfo import ZoneInfo

from app.domain.models import Event
from app.domain.schemas import EventResponse
from app.infrastructure.repositories import EventRepository
from app.infrastructure.llm import LLMProviderFactory
from app.interfaces.llm import LLMMessage

# 使用上海时区
SHANGHAI_TZ = ZoneInfo("Asia/Shanghai")


class SearchAgent:
    """
    搜索Agent
    
    工作流程:
    1. 分析用户问题，提取搜索意图和关键词
    2. 解析时间表达式（如"昨天"、"上周"）
    3. 对每个关键词进行检索（向量搜索 + 关键词搜索）
    4. 聚合去重结果
    5. 基于检索结果，用LLM生成回答
    """
    
    def __init__(
        self,
        event_repo: EventRepository,
        llm_factory: LLMProviderFactory
    ):
        self.event_repo = event_repo
        self.llm_factory = llm_factory
    
    async def search(
        self,
        user_id: UUID,
        question: str,
        top_k: int = 20
    ) -> Dict[str, Any]:
        """
        执行智能搜索
        
        Returns:
            {
                "question": str,
                "answer": str,
                "related_events": List[EventResponse],
                "search_info": {
                    "keywords": List[str],
                    "time_range": Optional[dict],
                    "total_searched": int
                }
            }
        """
        print(f"[SearchAgent] Starting search for user {user_id}, question: '{question}', top_k: {top_k}")
        
        # Step 1: 分析用户问题
        analysis = await self._analyze_question(question)
        print(f"[SearchAgent] Question analysis: {analysis}")
        
        keywords = analysis.get("keywords", [])
        time_range = analysis.get("time_range")
        search_intent = analysis.get("intent", "general")
        
        # 如果没有提取到关键词，使用原始问题
        if not keywords:
            keywords = [question]
        
        # Step 2: 解析时间范围
        start_time, end_time = self._parse_time_range(time_range)
        
        # Step 3: 并行检索每个关键词
        print(f"[SearchAgent] Searching with keywords: {keywords}, time_range: {start_time} to {end_time}")
        all_events = await self._multi_keyword_search(
            user_id=user_id,
            keywords=keywords,
            start_time=start_time,
            end_time=end_time,
            top_k_per_keyword=max(5, top_k // len(keywords))
        )
        
        print(f"[SearchAgent] Multi-keyword search returned {len(all_events)} total results")
        
        # Step 4: 去重并按相关性排序
        unique_events = self._deduplicate_and_rank(all_events, keywords)
        final_events = unique_events[:top_k]
        
        print(f"[SearchAgent] After deduplication: {len(unique_events)} unique, returning top {len(final_events)}")
        
        # Step 5: 生成回答
        answer = await self._generate_answer(
            question=question,
            events=final_events,
            search_intent=search_intent
        )
        
        return {
            "question": question,
            "answer": answer,
            "related_events": [EventResponse.model_validate(e) for e in final_events],
            "search_info": {
                "keywords": keywords,
                "time_range": {
                    "start": start_time.isoformat() if start_time else None,
                    "end": end_time.isoformat() if end_time else None
                },
                "total_searched": len(all_events),
                "unique_results": len(unique_events)
            }
        }
    
    async def search_with_stream(
        self,
        user_id: UUID,
        question: str,
        top_k: int = 20
    ):
        """
        流式智能搜索 - 多轮迭代分析架构
        
        当数据量大时，采用多轮分析策略：
        1. 第一轮：分批摘要/提取关键信息
        2. 第二轮：基于摘要做最终综合分析
        
        Yields:
            SSE 格式的消息:
            - type="thought": 思考步骤
            - type="data": 数据统计
            - type="answer": 答案内容(流式)
            - type="done": 完成标记
        """
        import time
        
        # 配置参数
        BATCH_SIZE = 15  # 每批处理的事件数
        MULTI_ROUND_THRESHOLD = 25  # 超过此数量启用多轮分析
        
        print(f"[SearchAgent] Starting STREAM search for user {user_id}, question: '{question}'")
        
        # Step 1: 分析问题
        yield {
            "type": "thought",
            "step": "intent_analysis",
            "content": {"message": "正在分析问题意图..."},
            "timestamp": time.time()
        }
        
        analysis = await self._analyze_question(question)
        
        yield {
            "type": "thought",
            "step": "intent_analysis",
            "content": {
                "message": "✓ 意图识别完成",
                "query_type": analysis.get("query_type", "unknown"),
                "requires_full_scan": analysis.get("requires_full_scan", False),
                "keywords": analysis.get("keywords", []),
                "time_range": analysis.get("time_range"),
                "confidence": analysis.get("intent_confidence", 0),
                "reasoning": analysis.get("reasoning", "")
            },
            "timestamp": time.time()
        }
        
        # Step 2: 决定检索策略
        yield {
            "type": "thought",
            "step": "strategy",
            "content": {"message": "正在制定检索策略..."},
            "timestamp": time.time()
        }
        
        strategy = self._determine_search_strategy(analysis)
        
        yield {
            "type": "thought",
            "step": "strategy",
            "content": {
                "message": "✓ 检索策略确定",
                "mode": strategy["mode"],
                "use_keywords": strategy["use_keywords"],
                "limit": strategy["limit"],
                "reasoning": strategy["reasoning"]
            },
            "timestamp": time.time()
        }
        
        # Step 3: 执行检索
        yield {
            "type": "thought",
            "step": "retrieval",
            "content": {"message": "正在检索数据..."},
            "timestamp": time.time()
        }
        
        keywords = analysis.get("keywords", [])
        time_range = analysis.get("time_range")
        start_time, end_time = self._parse_time_range(time_range)
        
        # 根据策略选择检索方法
        if strategy["mode"] == "full_scan":
            # 全量检索
            events_list = await self._full_scan_search(
                user_id=user_id,
                start_time=start_time,
                end_time=end_time,
                keywords=keywords if strategy["use_keywords"] else None,
                limit=strategy["limit"]
            )
            # 转换格式以兼容后续处理
            all_events = [(event, 1.0, "full_scan") for event in events_list]
        else:
            # 关键词检索
            if not keywords:
                keywords = [question]
            
            all_events = await self._multi_keyword_search(
                user_id=user_id,
                keywords=keywords,
                start_time=start_time,
                end_time=end_time,
                top_k_per_keyword=max(5, strategy["limit"] // len(keywords))
            )
        
        # 去重排序
        unique_events = self._deduplicate_and_rank(all_events, keywords)
        
        # 统计应用分布（基于全部去重结果）
        app_stats = {}
        for event in unique_events:
            app = event.app_name or "未知应用"
            app_stats[app] = app_stats.get(app, 0) + 1
        top_apps = sorted(app_stats.items(), key=lambda x: x[1], reverse=True)[:5]
        
        # 判断是否需要多轮分析
        need_multi_round = len(unique_events) > MULTI_ROUND_THRESHOLD
        
        yield {
            "type": "data",
            "step": "retrieval",
            "content": {
                "message": f"✓ 检索完成",
                "found_total": len(all_events),
                "unique_count": len(unique_events),
                "analysis_mode": "多轮迭代分析" if need_multi_round else "单轮分析",
                "time_range": {
                    "start": start_time.strftime("%Y-%m-%d %H:%M") if start_time else None,
                    "end": end_time.strftime("%Y-%m-%d %H:%M") if end_time else None
                },
                "top_apps": [{"app": app, "count": count} for app, count in top_apps]
            },
            "timestamp": time.time()
        }
        
        # Step 4: 生成答案（根据数据量选择策略）
        if not unique_events:
            yield {
                "type": "answer",
                "content": "抱歉，没有找到与您问题相关的屏幕记录。请尝试使用不同的关键词或时间范围。",
                "timestamp": time.time()
            }
        elif need_multi_round:
            # 多轮迭代分析
            async for msg in self._multi_round_analysis(
                question=question,
                events=unique_events,
                analysis=analysis,
                batch_size=BATCH_SIZE
            ):
                yield msg
        else:
            # 单轮分析（数据量小）
            yield {
                "type": "thought",
                "step": "generation",
                "content": {"message": "正在生成回答..."},
                "timestamp": time.time()
            }
            
            final_events = unique_events[:top_k]
            context = self._build_rich_context(final_events)
            search_intent = analysis.get("intent", "general")
            
            async for msg in self._generate_answer_stream(
                question=question,
                context=context,
                search_intent=search_intent,
                event_count=len(final_events)
            ):
                yield msg
        
        # Step 5: 发送相关事件和完成标记
        # 返回最相关的事件（最多 top_k 条）
        final_events = unique_events[:top_k]
        yield {
            "type": "related_events",
            "content": [EventResponse.model_validate(e).model_dump(mode='json') for e in final_events],
            "timestamp": time.time()
        }
        
        yield {
            "type": "done",
            "timestamp": time.time()
        }
    
    async def _multi_round_analysis(
        self,
        question: str,
        events: List[Event],
        analysis: Dict[str, Any],
        batch_size: int = 15
    ):
        """
        多轮迭代分析
        
        策略：
        1. 将事件分批，每批让 LLM 提取与问题相关的关键信息
        2. 汇总所有批次的摘要
        3. 基于汇总做最终综合分析
        """
        import time
        import math
        
        llm = self.llm_factory.get_provider()
        search_intent = analysis.get("intent", "general")
        
        # 计算批次数
        total_batches = math.ceil(len(events) / batch_size)
        
        yield {
            "type": "thought",
            "step": "multi_round",
            "content": {
                "message": f"数据量较大（{len(events)}条），启动多轮迭代分析...",
                "total_events": len(events),
                "batch_size": batch_size,
                "total_batches": total_batches
            },
            "timestamp": time.time()
        }
        
        # 第一轮：分批提取关键信息
        batch_summaries = []
        
        for batch_idx in range(total_batches):
            start_idx = batch_idx * batch_size
            end_idx = min(start_idx + batch_size, len(events))
            batch_events = events[start_idx:end_idx]
            
            yield {
                "type": "thought",
                "step": "batch_analysis",
                "content": {
                    "message": f"正在分析第 {batch_idx + 1}/{total_batches} 批数据...",
                    "batch": batch_idx + 1,
                    "events_in_batch": len(batch_events)
                },
                "timestamp": time.time()
            }
            
            # 构建批次上下文
            batch_context = self._build_rich_context(batch_events)
            
            # 让 LLM 提取这批数据中与问题相关的关键信息
            extract_messages = [
                LLMMessage(
                    role="system",
                    content=f"""你是一个信息提取助手。从屏幕记录中提取与用户问题相关的关键信息。

任务：分析以下屏幕记录，提取与问题相关的关键信息点。

要求：
1. 只提取与问题直接相关的信息
2. 保留具体的时间、应用名、关键内容
3. 以简洁的要点形式输出
4. 如果这批记录与问题无关，输出"无相关信息"
5. 不要编造信息，只基于记录内容"""
                ),
                LLMMessage(
                    role="user",
                    content=f"""用户问题：{question}

屏幕记录（第 {batch_idx + 1} 批，共 {len(batch_events)} 条）：

{batch_context}

请提取与问题相关的关键信息："""
                )
            ]
            
            try:
                response = await llm.generate_text(extract_messages, temperature=0.3, max_tokens=1000)
                batch_summary = response.content.strip()
                
                if batch_summary and "无相关信息" not in batch_summary:
                    batch_summaries.append({
                        "batch": batch_idx + 1,
                        "summary": batch_summary,
                        "time_range": f"{batch_events[-1].timestamp.strftime('%H:%M')} - {batch_events[0].timestamp.strftime('%H:%M')}"
                    })
                
                yield {
                    "type": "thought",
                    "step": "batch_analysis",
                    "content": {
                        "message": f"✓ 第 {batch_idx + 1} 批分析完成",
                        "batch": batch_idx + 1,
                        "found_relevant": "无相关信息" not in batch_summary
                    },
                    "timestamp": time.time()
                }
                
            except Exception as e:
                print(f"[SearchAgent] Batch {batch_idx + 1} analysis failed: {e}")
                continue
        
        # 第二轮：基于汇总做最终分析
        yield {
            "type": "thought",
            "step": "synthesis",
            "content": {
                "message": f"正在综合 {len(batch_summaries)} 批次的分析结果...",
                "relevant_batches": len(batch_summaries)
            },
            "timestamp": time.time()
        }
        
        if not batch_summaries:
            yield {
                "type": "answer",
                "content": "分析完所有记录后，没有找到与您问题直接相关的信息。请尝试使用更具体的关键词。",
                "timestamp": time.time()
            }
            return
        
        # 构建汇总上下文
        synthesis_context = "\n\n".join([
            f"【批次 {s['batch']}】时间段: {s['time_range']}\n{s['summary']}"
            for s in batch_summaries
        ])
        
        yield {
            "type": "thought",
            "step": "generation",
            "content": {"message": "正在生成最终回答..."},
            "timestamp": time.time()
        }
        
        # 生成最终答案
        async for msg in self._generate_answer_stream(
            question=question,
            context=synthesis_context,
            search_intent=search_intent,
            event_count=len(events),
            is_synthesized=True
        ):
            yield msg
    
    async def _generate_answer_stream(
        self,
        question: str,
        context: str,
        search_intent: str,
        event_count: int,
        is_synthesized: bool = False
    ):
        """
        流式生成最终答案 - 模拟真正的打字机效果
        
        由于代理服务返回的 chunk 可能很大（不是逐字符的），
        我们在这里做二次拆分，模拟真正的流式输出。
        """
        import time
        import asyncio
        
        llm = self.llm_factory.get_provider()
        
        intent_prompts = {
            "find_activity": "请基于记录，准确描述用户在做什么活动。",
            "find_content": "请找出记录中与问题相关的具体内容。",
            "find_app": "请列出相关的应用程序及使用情况。",
            "summarize": "请对这段时间的活动进行概括总结。",
            "general": "请根据记录回答用户的问题。"
        }
        
        intent_instruction = intent_prompts.get(search_intent, intent_prompts["general"])
        
        if is_synthesized:
            system_content = f"""你是 EchoFlow 的智能助手，帮助用户回忆和分析他们的屏幕活动历史。

以下是从 {event_count} 条屏幕记录中分批提取的关键信息汇总。

{intent_instruction}

回答要求：
1. 综合所有批次的信息，给出完整的回答
2. 如果有具体的时间、应用、内容，要明确指出
3. 按时间顺序或重要性组织回答
4. 使用中文回答"""
        else:
            system_content = f"""你是 EchoFlow 的智能助手，帮助用户回忆和分析他们的屏幕活动历史。

{intent_instruction}

回答要求：
1. 简洁准确，直接回答问题
2. 如果有具体的时间、应用、内容，要明确指出
3. 如果信息不足以完全回答，诚实说明并给出已知信息
4. 使用中文回答"""
        
        messages = [
            LLMMessage(role="system", content=system_content),
            LLMMessage(
                role="user",
                content=f"""{"汇总信息" if is_synthesized else "相关屏幕记录"}（基于 {event_count} 条记录）：

{context}

---
问题：{question}

请回答："""
            )
        ]
        
        # 模拟流式的配置
        SIMULATE_STREAM = True  # 是否模拟逐字流式
        CHARS_PER_CHUNK = 3     # 每次发送的字符数（中文3字符约等于一个词）
        DELAY_MS = 15           # 每个小块之间的延迟（毫秒）
        
        async def simulate_typing(text: str):
            """模拟打字机效果，将大块文本拆分成小块逐个发送"""
            for i in range(0, len(text), CHARS_PER_CHUNK):
                chunk = text[i:i + CHARS_PER_CHUNK]
                yield {
                    "type": "answer",
                    "content": chunk,
                    "timestamp": time.time()
                }
                await asyncio.sleep(DELAY_MS / 1000)  # 转换为秒
        
        try:
            total_chunks = 0
            async for chunk in llm.generate_text_stream(messages, temperature=0.5, max_tokens=2000):
                if not chunk:
                    continue
                    
                if SIMULATE_STREAM and len(chunk) > CHARS_PER_CHUNK:
                    # 大块文本需要拆分
                    async for small_chunk in simulate_typing(chunk):
                        total_chunks += 1
                        yield small_chunk
                else:
                    # 小块直接发送
                    total_chunks += 1
                    yield {
                        "type": "answer",
                        "content": chunk,
                        "timestamp": time.time()
                    }
                    await asyncio.sleep(0)
                    
            print(f"[SearchAgent] Stream complete: {total_chunks} chunks sent to client")
            
        except Exception as e:
            print(f"[SearchAgent] Stream generation failed: {e}")
            # 降级到非流式，但仍然模拟流式输出
            try:
                response = await llm.generate_text(messages, temperature=0.5, max_tokens=2000)
                async for small_chunk in simulate_typing(response.content):
                    yield small_chunk
            except Exception as e2:
                print(f"[SearchAgent] Fallback generation also failed: {e2}")
                yield {
                    "type": "answer",
                    "content": f"分析了 {event_count} 条记录，但生成回答时出错。请重试。",
                    "timestamp": time.time()
                }
    
    async def _analyze_question(self, question: str) -> Dict[str, Any]:
        """
        使用LLM分析用户问题，提取关键词和时间范围（增强版）
        新增: query_type(问题类型), requires_full_scan(是否全量检索), intent_confidence(置信度)
        """
        llm = self.llm_factory.get_provider()
        
        now = datetime.now(SHANGHAI_TZ)
        current_date = now.strftime("%Y-%m-%d")
        current_time = now.strftime("%H:%M")
        current_weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.weekday()]
        
        messages = [
            LLMMessage(
                role="system",
                content=f"""你是一个智能搜索查询分析助手。深度分析用户问题，提取关键信息并判断检索策略。

当前时间: {current_date} {current_time} {current_weekday} (北京时间)

输出JSON格式:
{{
    "query_type": "summary" | "review" | "specific_query" | "comparison" | "statistics",
    "requires_full_scan": true | false,
    "keywords": ["关键词1", "关键词2", ...],
    "time_range": {{
        "type": "relative" | "absolute" | null,
        "value": "today" | "yesterday" | "this_week" | "last_week" | "this_month" | "last_month" | "2024-01-15" | null
    }},
    "intent": "find_activity" | "find_content" | "find_app" | "summarize" | "general",
    "intent_confidence": 0.0-1.0,
    "reasoning": "简短说明分析依据"
}}

**核心判断规则**:

1. **query_type 分类**:
   - `summary`: 总结类问题,如"我今天/昨天/本周做了什么"、"最近在忙什么"
   - `review`: 时间回顾类,如"上周二的会议"、"前天看的那篇文章"
   - `specific_query`: 具体查询,如"关于项目X的讨论"、"那个红色按钮的截图"
   - `comparison`: 对比分析,如"今天和昨天的工作对比"
   - `statistics`: 统计类,如"本周用了多少次VSCode"

2. **requires_full_scan 判断**:
   - `true`: summary/statistics类问题,或没有明确关键词的时间范围查询
   - `false`: specific_query/review类问题,有明确的查询目标

3. **关键词提取策略（核心）**:
   - 必须把用户问题拆分成2-5个独立的核心关键词
   - 每个关键词应该是2-4个字的词语，不是整句话
   - 示例: "微信的聊天记录" -> ["微信", "聊天", "记录"]
   - 示例: "今天关于前端的讨论" -> ["前端", "讨论"]
   - 忽略虚词: 的、在、是、我、什么、做、了、啥、呢、所有、关于、需要、检索

4. **时间解析规则**:
   - "今天/今日" -> today
   - "昨天/昨日" -> yesterday
   - "这周/本周/这星期" -> this_week
   - "上周/上星期" -> last_week
   - "这个月/本月" -> this_month
   - "上个月/上月" -> last_month
   - "最近" -> this_week (默认)
   - 具体日期 -> 对应的 YYYY-MM-DD

**示例**:

问题: "我昨天做了什么"
→ {{"query_type":"summary","requires_full_scan":true,"keywords":[],"time_range":{{"type":"relative","value":"yesterday"}},"intent":"summarize","intent_confidence":0.95,"reasoning":"总结类问题,需要查询昨天的所有记录"}}

问题: "关于前端设计的讨论"
→ {{"query_type":"specific_query","requires_full_scan":false,"keywords":["前端","设计","讨论"],"time_range":null,"intent":"find_content","intent_confidence":0.9,"reasoning":"具体查询问题,使用关键词检索"}}

问题: "我现在需要检索我今天做了所有关于微信的事情"
→ {{"query_type":"specific_query","requires_full_scan":false,"keywords":["微信"],"time_range":{{"type":"relative","value":"today"}},"intent":"find_app","intent_confidence":0.9,"reasoning":"查找今天与微信相关的所有记录"}}

只输出JSON，不要其他内容。"""
            ),
            LLMMessage(
                role="user",
                content=question
            )
        ]
        
        try:
            response = await llm.generate_text(messages, temperature=0.1, max_tokens=4096)
            content = response.content.strip()
            print(f"[SearchAgent] Raw LLM response: {content[:300]}...")
            
            # 清理可能的markdown代码块
            if "```" in content:
                # 提取代码块内容
                parts = content.split("```")
                for part in parts:
                    part = part.strip()
                    if part.startswith("json"):
                        part = part[4:].strip()
                    if part.startswith("{"):
                        content = part
                        break
            content = content.strip()
            
            # 尝试解析JSON
            result = json.loads(content)
            
            # 验证必需字段
            if "query_type" not in result:
                result["query_type"] = "specific_query"
            if "requires_full_scan" not in result:
                result["requires_full_scan"] = False
            if "intent_confidence" not in result:
                result["intent_confidence"] = 0.7
            
            # 验证关键词是否被正确拆分（关键检查）
            keywords = result.get("keywords", [])
            if keywords and len(keywords) == 1 and len(keywords[0]) > 10:
                # 单个关键词超过10字符，可能是整句话，需要手动拆分
                print(f"[SearchAgent] Warning: keyword too long, re-extracting: {keywords}")
                result["keywords"] = self._extract_keywords_from_text(keywords[0])
            
            print(f"[SearchAgent] Enhanced analysis: query_type={result.get('query_type')}, "
                  f"requires_full_scan={result.get('requires_full_scan')}, "
                  f"keywords={result.get('keywords')}")
            
            return result
        except json.JSONDecodeError as e:
            print(f"[SearchAgent] JSON parse failed: {e}, content: {content[:100]}")
            # 降级：智能分词
            return self._fallback_analyze(question)
        except Exception as e:
            print(f"[SearchAgent] Question analysis failed: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            # 降级：智能分词
            return self._fallback_analyze(question)
    
    def _fallback_analyze(self, question: str) -> Dict[str, Any]:
        """
        降级分析方法：不依赖LLM，使用规则提取关键词和时间
        """
        print(f"[SearchAgent] Using fallback analysis for: {question}")
        
        # 1. 时间词检测（扩展版）
        time_range = None
        time_patterns = {
            "today": ["今天", "今日", "当天", "一天", "这一天"],
            "yesterday": ["昨天", "昨日"],
            "this_week": ["本周", "这周", "这星期", "最近", "近期"],
            "last_week": ["上周", "上星期"],
            "this_month": ["本月", "这个月"],
            "last_month": ["上月", "上个月"]
        }
        
        for value, patterns in time_patterns.items():
            for pattern in patterns:
                if pattern in question:
                    time_range = {"type": "relative", "value": value}
                    break
            if time_range:
                break
        
        # 2. 问题类型检测（扩展版）
        summary_patterns = ["做了什么", "做了啥", "干了什么", "干了啥", "在忙什么", "在做什么", 
                           "所有", "全部", "一天", "汇总", "总结", "列出"]
        is_summary = any(p in question for p in summary_patterns)
        
        # 3. 关键词提取
        keywords = self._extract_keywords_from_text(question)
        
        # 4. 判断是否需要全量扫描
        # 如果有时间范围且有关键词，使用关键词检索
        # 如果是总结类问题或没有关键词，使用全量扫描
        requires_full_scan = is_summary or (time_range is not None and len(keywords) == 0)
        
        # 5. 如果没有时间范围但问的是"一天"，默认今天
        if time_range is None and ("一天" in question or "今天" in question):
            time_range = {"type": "relative", "value": "today"}
        
        result = {
            "query_type": "summary" if is_summary else "specific_query",
            "requires_full_scan": requires_full_scan,
            "keywords": keywords,
            "time_range": time_range,
            "intent": "summarize" if is_summary else "find_content",
            "intent_confidence": 0.6,
            "reasoning": "使用规则分析(LLM不可用)"
        }
        
        print(f"[SearchAgent] Fallback analysis result: {result}")
        return result
    
    def _extract_keywords_from_text(self, text: str) -> List[str]:
        """
        从文本中提取关键词（核心方法）
        使用中文分词 + 应用名/产品名识别 + 技术词汇识别
        """
        import re
        
        # 常见应用名和产品名（直接匹配）
        known_apps = [
            "微信", "WeChat", "QQ", "钉钉", "飞书", "Slack", "Discord",
            "Chrome", "Safari", "Firefox", "Edge",
            "VSCode", "VS Code", "PyCharm", "IntelliJ", "Xcode", "Cursor",
            "Figma", "Sketch", "Photoshop", "PS",
            "Word", "Excel", "PowerPoint", "PPT", "WPS",
            "Notion", "Obsidian", "Typora",
            "Terminal", "iTerm", "终端",
            "GitHub", "GitLab", "Git",
            "Docker", "Kubernetes", "K8s",
            "YouTube", "Bilibili", "B站", "抖音", "快手",
            "淘宝", "京东", "拼多多", "美团", "饿了么",
            "Spotify", "网易云音乐", "QQ音乐",
            "Zoom", "腾讯会议", "Teams"
        ]
        
        # 技术相关关键词（高价值词）
        tech_keywords = [
            "代码", "编程", "开发", "调试", "测试", "部署", "发布",
            "前端", "后端", "全栈", "数据库", "接口", "API",
            "设计", "UI", "UX", "原型", "产品",
            "文档", "报告", "会议", "邮件", "消息",
            "视频", "图片", "文件", "下载", "上传",
            "登录", "注册", "账号", "密码",
            "搜索", "浏览", "阅读", "写作",
            "Python", "JavaScript", "TypeScript", "Java", "Go", "Rust", "C++",
            "React", "Vue", "Angular", "Node", "Django", "Flask", "FastAPI",
            "SQL", "Redis", "MongoDB", "PostgreSQL", "MySQL"
        ]
        
        found_keywords = []
        text_lower = text.lower()
        
        # 1. 匹配已知应用名
        for app in known_apps:
            if app.lower() in text_lower:
                found_keywords.append(app)
        
        # 2. 匹配技术关键词
        for kw in tech_keywords:
            if kw.lower() in text_lower:
                found_keywords.append(kw)
        
        # 3. 如果没找到任何关键词，尝试更通用的提取
        if not found_keywords:
            # 停用词列表（扩展版）
            stopwords = {
                "的", "在", "是", "我", "你", "他", "她", "它", "们",
                "什么", "哪个", "哪些", "怎么", "如何", "为什么", "为啥",
                "了", "过", "着", "和", "与", "或", "吗", "呢", "吧", "啊",
                "有", "这", "那", "也", "都", "就", "还", "只", "而", "但",
                "所有", "关于", "需要", "检索", "查找", "搜索", "查询",
                "做", "干", "看", "用", "去", "来", "要", "想", "会",
                "今天", "昨天", "明天", "本周", "上周", "这周", "本月",
                "事情", "东西", "内容", "记录", "历史", "相关",
                "给出", "一天", "一个", "一些", "全部", "显示", "列出"
            }
            
            # 提取2-4字的中文词（更短更精准）
            words = re.findall(r'[\u4e00-\u9fa5]{2,4}', text)
            
            # 过滤停用词
            for w in words:
                if w not in stopwords and len(w) >= 2:
                    # 再次检查是否包含停用词子串
                    is_valid = True
                    for sw in ["所有", "关于", "需要", "相关", "内容", "一天", "给出"]:
                        if sw in w:
                            is_valid = False
                            break
                    if is_valid:
                        found_keywords.append(w)
        
        # 去重并限制数量
        unique_keywords = list(dict.fromkeys(found_keywords))  # 保持顺序去重
        
        print(f"[SearchAgent] Extracted keywords from '{text}': {unique_keywords[:5]}")
        return unique_keywords[:5] if unique_keywords else []
    
    def _parse_time_range(self, time_range: Optional[dict]) -> tuple[Optional[datetime], Optional[datetime]]:
        """
        解析时间范围（使用上海时区，转换为 UTC 供数据库查询）
        数据库存储的是 UTC 时间，所以需要转换
        """
        if not time_range or not time_range.get("value"):
            return None, None
        
        now = datetime.now(SHANGHAI_TZ)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        value = time_range.get("value", "").lower()
        range_type = time_range.get("type", "relative")
        
        print(f"[SearchAgent] Parsing time range: {time_range}, now(Shanghai)={now.strftime('%Y-%m-%d %H:%M:%S')}")
        
        if range_type == "absolute":
            # 绝对日期
            try:
                date = datetime.fromisoformat(value)
                if date.tzinfo is None:
                    date = date.replace(tzinfo=SHANGHAI_TZ)
                start = date.replace(hour=0, minute=0, second=0)
                end = date.replace(hour=23, minute=59, second=59)
                # 转换为 UTC
                start_utc = start.astimezone(timezone.utc).replace(tzinfo=None)
                end_utc = end.astimezone(timezone.utc).replace(tzinfo=None)
                return start_utc, end_utc
            except:
                return None, None
        
        # 相对时间
        time_mappings = {
            "today": (today_start, now),
            "yesterday": (today_start - timedelta(days=1), today_start - timedelta(seconds=1)),
            "this_week": (today_start - timedelta(days=now.weekday()), now),
            "last_week": (
                today_start - timedelta(days=now.weekday() + 7),
                today_start - timedelta(days=now.weekday()) - timedelta(seconds=1)
            ),
            "this_month": (today_start.replace(day=1), now),
            "last_month": (
                (today_start.replace(day=1) - timedelta(days=1)).replace(day=1),
                today_start.replace(day=1) - timedelta(seconds=1)
            )
        }
        
        result = time_mappings.get(value)
        if result:
            start_shanghai, end_shanghai = result
            # 转换为 UTC（数据库存储的是 UTC）
            start_utc = start_shanghai.astimezone(timezone.utc).replace(tzinfo=None)
            end_utc = end_shanghai.astimezone(timezone.utc).replace(tzinfo=None)
            print(f"[SearchAgent] Time range: Shanghai {start_shanghai.strftime('%Y-%m-%d %H:%M')} to {end_shanghai.strftime('%H:%M')} -> UTC {start_utc.strftime('%Y-%m-%d %H:%M')} to {end_utc.strftime('%H:%M')}")
            return start_utc, end_utc
        
        return None, None
    
    def _determine_search_strategy(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        根据意图分析结果,决定检索策略
        
        Returns:
            {
                "mode": "full_scan" | "keyword_search" | "hybrid",
                "use_keywords": bool,
                "limit": int,
                "reasoning": str
            }
        """
        query_type = analysis.get("query_type", "specific_query")
        requires_full_scan = analysis.get("requires_full_scan", False)
        has_time_range = analysis.get("time_range") is not None
        keywords = analysis.get("keywords", [])
        
        # 策略1: 总结类或统计类问题 → 全量检索
        if query_type in ["summary", "statistics"]:
            return {
                "mode": "full_scan",
                "use_keywords": False,
                "limit": 200,  # 扩大限制
                "reasoning": f"{query_type}类问题需要查询时间范围内的所有记录进行统计分析"
            }
        
        # 策略2: 明确要求全量扫描 → 全量检索
        if requires_full_scan:
            return {
                "mode": "full_scan",
                "use_keywords": len(keywords) > 0,  # 如果有关键词可以作为筛选条件
                "limit": 200,
                "reasoning": "问题要求全量扫描时间范围"
            }
        
        # 策略3: 有时间范围但无关键词 → 时间过滤全量检索
        if has_time_range and not keywords:
            return {
                "mode": "full_scan",
                "use_keywords": False,
                "limit": 150,
                "reasoning": "有时间范围但无具体关键词,查询该时间段所有记录"
            }
        
        # 策略4: 具体查询且有关键词 → 关键词向量检索
        if keywords:
            return {
                "mode": "keyword_search",
                "use_keywords": True,
                "limit": 20,
                "reasoning": f"具体查询问题,使用关键词 {keywords} 进行向量检索"
            }
        
        # 默认策略: 混合模式
        return {
            "mode": "hybrid",
            "use_keywords": True,
            "limit": 50,
            "reasoning": "使用混合检索策略"
        }
    
    async def _full_scan_search(
        self,
        user_id: UUID,
        start_time: Optional[datetime],
        end_time: Optional[datetime],
        keywords: Optional[List[str]] = None,
        limit: int = 200
    ) -> List[Event]:
        """
        全量扫描检索: 查询时间范围内的所有记录
        策略: 先获取时间范围内的所有数据，然后可选地用关键词过滤
        
        Returns:
            按时间降序排列的 Event 列表
        """
        print(f"[SearchAgent] Full scan search: time_range={start_time} to {end_time}, "
              f"keywords={keywords}, limit={limit}")
        
        try:
            events = []
            
            # 1. 先获取时间范围内的所有记录
            if start_time and end_time:
                events = await self.event_repo.find_by_time_range(
                    user_id=user_id,
                    start=start_time,
                    end=end_time,
                    limit=limit * 2,  # 多取一些，后面可能要过滤
                    offset=0
                )
                print(f"[SearchAgent] Time range query returned {len(events)} events")
            else:
                # 没有时间范围，查询最近的记录
                from sqlalchemy import select
                from app.domain.models import Event as EventModel
                
                stmt = (
                    select(EventModel)
                    .where(EventModel.user_id == user_id)
                    .order_by(EventModel.timestamp.desc())
                    .limit(limit * 2)
                )
                
                result = await self.event_repo.session.execute(stmt)
                events = list(result.scalars().all())
                print(f"[SearchAgent] Recent query returned {len(events)} events")
            
            # 2. 如果有关键词，在内存中过滤（而不是用SQL）
            if keywords and events:
                print(f"[SearchAgent] Filtering with keywords: {keywords}")
                filtered_events = []
                keywords_lower = [kw.lower() for kw in keywords]
                
                for event in events:
                    # 构建可搜索的文本
                    searchable_text = ""
                    if event.ocr_text:
                        searchable_text += event.ocr_text.lower()
                    if event.ocr_summary:
                        searchable_text += " " + event.ocr_summary.lower()
                    if event.window_title:
                        searchable_text += " " + event.window_title.lower()
                    if event.app_name:
                        searchable_text += " " + event.app_name.lower()
                    
                    # 检查是否包含任一关键词
                    for kw in keywords_lower:
                        if kw in searchable_text:
                            filtered_events.append(event)
                            break
                
                print(f"[SearchAgent] After keyword filter: {len(filtered_events)} events")
                
                # 如果过滤后没结果，返回原始结果（让LLM判断）
                if filtered_events:
                    events = filtered_events
                else:
                    print(f"[SearchAgent] Keyword filter returned 0, using all {len(events)} events")
            
            # 限制返回数量
            result = events[:limit]
            print(f"[SearchAgent] Full scan returning {len(result)} events")
            return result
                
        except Exception as e:
            print(f"[SearchAgent] Full scan search FAILED: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            return []
    
    async def _multi_keyword_search(
        self,
        user_id: UUID,
        keywords: List[str],
        start_time: Optional[datetime],
        end_time: Optional[datetime],
        top_k_per_keyword: int
    ) -> List[tuple[Event, float, str]]:
        """
        并行对多个关键词进行检索
        返回: List[(event, score, matched_keyword)]
        """
        async def search_single_keyword(keyword: str) -> List[tuple[Event, float, str]]:
            results = []
            print(f"[SearchAgent] Searching keyword: '{keyword}'")
            
            # 尝试向量搜索
            try:
                embedding_provider = self.llm_factory.get_embedding_provider()
                query_embedding = await embedding_provider.generate_embedding(keyword)
                
                vector_results = await self.event_repo.vector_search(
                    user_id=user_id,
                    query_vector=query_embedding.embedding,
                    top_k=top_k_per_keyword,
                    start_time=start_time,
                    end_time=end_time
                )
                
                print(f"[SearchAgent] Vector search for '{keyword}': {len(vector_results)} results")
                
                for event, score in vector_results:
                    results.append((event, score, keyword))
            except Exception as e:
                print(f"[SearchAgent] Vector search FAILED for '{keyword}': {type(e).__name__}: {e}")
            
            # 关键词搜索（补充）
            try:
                keyword_results = await self.event_repo.keyword_search(
                    user_id=user_id,
                    query=keyword,
                    start_time=start_time,
                    end_time=end_time,
                    limit=top_k_per_keyword
                )
                
                print(f"[SearchAgent] Keyword search for '{keyword}': {len(keyword_results)} results")
                
                # 关键词匹配的分数设为0.5
                for event in keyword_results:
                    results.append((event, 0.5, keyword))
            except Exception as e:
                print(f"[SearchAgent] Keyword search FAILED for '{keyword}': {type(e).__name__}: {e}")
            
            print(f"[SearchAgent] Total results for '{keyword}': {len(results)}")
            return results
        
        # 并行执行所有关键词搜索
        tasks = [search_single_keyword(kw) for kw in keywords]
        all_results = await asyncio.gather(*tasks)
        
        # 扁平化结果
        flat_results = []
        for results in all_results:
            flat_results.extend(results)
        
        return flat_results
    
    def _deduplicate_and_rank(
        self, 
        results: List[tuple[Event, float, str]],
        keywords: List[str]
    ) -> List[Event]:
        """
        去重并按综合得分排序
        - 同一事件被多个关键词命中，得分更高
        - 向量相似度越高，得分越高
        """
        event_scores: Dict[UUID, tuple[Event, float, int]] = {}
        
        for event, score, keyword in results:
            if event.id in event_scores:
                existing_event, existing_score, hit_count = event_scores[event.id]
                # 累加得分和命中次数
                event_scores[event.id] = (existing_event, existing_score + score, hit_count + 1)
            else:
                event_scores[event.id] = (event, score, 1)
        
        # 计算最终得分：基础分 + 多关键词命中加成
        ranked = []
        for event_id, (event, total_score, hit_count) in event_scores.items():
            # 多关键词命中有额外加成
            final_score = total_score * (1 + 0.2 * (hit_count - 1))
            ranked.append((event, final_score))
        
        # 按得分降序排序
        ranked.sort(key=lambda x: x[1], reverse=True)
        
        return [event for event, score in ranked]
    
    async def _generate_answer(
        self,
        question: str,
        events: List[Event],
        search_intent: str
    ) -> str:
        """基于检索结果生成回答"""
        
        if not events:
            return "抱歉，没有找到与您问题相关的屏幕记录。请尝试使用不同的关键词或时间范围。"
        
        # 构建上下文
        context = self._build_rich_context(events)
        
        llm = self.llm_factory.get_provider()
        
        # 根据搜索意图调整 prompt
        intent_prompts = {
            "find_activity": "请基于记录，准确描述用户在做什么活动。",
            "find_content": "请找出记录中与问题相关的具体内容。",
            "find_app": "请列出相关的应用程序及使用情况。",
            "summarize": "请对这段时间的活动进行概括总结。",
            "general": "请根据记录回答用户的问题。"
        }
        
        intent_instruction = intent_prompts.get(search_intent, intent_prompts["general"])
        
        messages = [
            LLMMessage(
                role="system",
                content=f"""你是 EchoFlow 的智能助手，帮助用户回忆和分析他们的屏幕活动历史。

{intent_instruction}

回答要求：
1. 简洁准确，直接回答问题
2. 如果有具体的时间、应用、内容，要明确指出
3. 如果信息不足以完全回答，诚实说明并给出已知信息
4. 使用中文回答"""
            ),
            LLMMessage(
                role="user",
                content=f"""相关屏幕记录（共{len(events)}条）：

{context}

---
问题：{question}

请回答："""
            )
        ]
        
        try:
            response = await llm.generate_text(messages, temperature=0.5, max_tokens=1000)
            return response.content
        except Exception as e:
            print(f"Answer generation failed: {e}")
            # 降级：返回摘要
            return self._build_fallback_answer(events)
    
    def _build_rich_context(self, events: List[Event]) -> str:
        """构建丰富的上下文信息"""
        context_parts = []
        
        for i, event in enumerate(events[:15], 1):  # 最多15条
            # 将 UTC 时间转换为上海时区显示
            utc_time = event.timestamp.replace(tzinfo=timezone.utc) if event.timestamp.tzinfo is None else event.timestamp
            local_time = utc_time.astimezone(SHANGHAI_TZ)
            parts = [f"[{i}] {local_time.strftime('%Y-%m-%d %H:%M')}"]
            
            if event.app_name:
                parts.append(f"    应用: {event.app_name}")
            
            if event.window_title:
                title = event.window_title[:80] + "..." if len(event.window_title) > 80 else event.window_title
                parts.append(f"    窗口: {title}")
            
            if event.activity_type:
                parts.append(f"    活动: {event.activity_type}")
            
            # 优先使用 ocr_summary（AI 生成的描述）
            if event.ocr_summary:
                parts.append(f"    描述: {event.ocr_summary}")
            elif event.ocr_text:
                # 截取 OCR 文本
                ocr = event.ocr_text[:200] + "..." if len(event.ocr_text) > 200 else event.ocr_text
                parts.append(f"    内容: {ocr}")
            
            context_parts.append("\n".join(parts))
        
        return "\n\n".join(context_parts)
    
    def _build_fallback_answer(self, events: List[Event]) -> str:
        """降级回答"""
        if not events:
            return "没有找到相关记录。"
        
        # 统计应用使用
        apps = {}
        for e in events:
            if e.app_name:
                apps[e.app_name] = apps.get(e.app_name, 0) + 1
        
        top_apps = sorted(apps.items(), key=lambda x: x[1], reverse=True)[:3]
        
        # 将 UTC 时间转换为上海时区显示
        first_utc = events[-1].timestamp.replace(tzinfo=timezone.utc) if events[-1].timestamp.tzinfo is None else events[-1].timestamp
        last_utc = events[0].timestamp.replace(tzinfo=timezone.utc) if events[0].timestamp.tzinfo is None else events[0].timestamp
        first_local = first_utc.astimezone(SHANGHAI_TZ)
        last_local = last_utc.astimezone(SHANGHAI_TZ)
        time_range = f"{first_local.strftime('%H:%M')} - {last_local.strftime('%H:%M')}"
        
        answer = f"找到 {len(events)} 条相关记录。\n"
        answer += f"时间范围: {time_range}\n"
        if top_apps:
            answer += f"主要应用: {', '.join([f'{app}({count}次)' for app, count in top_apps])}"
        
        return answer
