"""
搜索Agent
智能分析用户问题，提取关键词，多维度检索后聚合结果
"""
import asyncio
import json
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from uuid import UUID

from app.domain.models import Event
from app.domain.schemas import EventResponse
from app.infrastructure.repositories import EventRepository
from app.infrastructure.llm import LLMProviderFactory
from app.interfaces.llm import LLMMessage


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
        # Step 1: 分析用户问题
        analysis = await self._analyze_question(question)
        
        keywords = analysis.get("keywords", [])
        time_range = analysis.get("time_range")
        search_intent = analysis.get("intent", "general")
        
        # 如果没有提取到关键词，使用原始问题
        if not keywords:
            keywords = [question]
        
        # Step 2: 解析时间范围
        start_time, end_time = self._parse_time_range(time_range)
        
        # Step 3: 并行检索每个关键词
        all_events = await self._multi_keyword_search(
            user_id=user_id,
            keywords=keywords,
            start_time=start_time,
            end_time=end_time,
            top_k_per_keyword=max(5, top_k // len(keywords))
        )
        
        # Step 4: 去重并按相关性排序
        unique_events = self._deduplicate_and_rank(all_events, keywords)
        final_events = unique_events[:top_k]
        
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
    
    async def _analyze_question(self, question: str) -> Dict[str, Any]:
        """
        使用LLM分析用户问题，提取关键词和时间范围
        """
        llm = self.llm_factory.get_provider()
        
        now = datetime.now()
        current_date = now.strftime("%Y-%m-%d")
        current_weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.weekday()]
        
        messages = [
            LLMMessage(
                role="system",
                content=f"""你是一个搜索查询分析助手。分析用户的问题，提取搜索关键词和时间范围。

当前时间: {current_date} {current_weekday}

输出JSON格式:
{{
    "keywords": ["关键词1", "关键词2", ...],  // 提取2-5个核心搜索关键词
    "time_range": {{
        "type": "relative" | "absolute" | null,
        "value": "today" | "yesterday" | "this_week" | "last_week" | "this_month" | "last_month" | "2024-01-15" | null
    }},
    "intent": "find_activity" | "find_content" | "find_app" | "summarize" | "general"
}}

关键词提取规则:
1. 提取用户想搜索的核心实体（软件名、网站名、文件类型、活动类型等）
2. 忽略虚词（的、在、是、我、什么等）
3. 同义词都提取（如"代码"和"编程"）
4. 如果问题太模糊，提取最可能的主题词

时间解析规则:
- "今天" -> today
- "昨天" -> yesterday  
- "这周/本周" -> this_week
- "上周" -> last_week
- "这个月" -> this_month
- "上个月" -> last_month
- 具体日期 -> 对应的 YYYY-MM-DD

只输出JSON，不要其他内容。"""
            ),
            LLMMessage(
                role="user",
                content=question
            )
        ]
        
        try:
            response = await llm.generate_text(messages, temperature=0.1, max_tokens=500)
            content = response.content.strip()
            
            # 清理可能的markdown代码块
            if content.startswith("```"):
                content = content.split("```")[1]
                if content.startswith("json"):
                    content = content[4:]
            content = content.strip()
            
            result = json.loads(content)
            return result
        except Exception as e:
            print(f"Question analysis failed: {e}")
            # 降级：简单分词
            return {
                "keywords": self._simple_tokenize(question),
                "time_range": None,
                "intent": "general"
            }
    
    def _simple_tokenize(self, text: str) -> List[str]:
        """简单分词（降级方案）"""
        import re
        # 移除常见停用词
        stopwords = {"的", "在", "是", "我", "你", "什么", "哪个", "哪些", "怎么", "如何", 
                     "了", "过", "着", "和", "与", "或", "吗", "呢", "吧", "啊", "有", "这", "那"}
        
        # 提取中文词和英文词
        words = re.findall(r'[\u4e00-\u9fa5]+|[a-zA-Z]+', text)
        
        # 过滤停用词和太短的词
        keywords = [w for w in words if w not in stopwords and len(w) >= 2]
        
        return keywords[:5] if keywords else [text]
    
    def _parse_time_range(self, time_range: Optional[dict]) -> tuple[Optional[datetime], Optional[datetime]]:
        """解析时间范围"""
        if not time_range or not time_range.get("value"):
            return None, None
        
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        value = time_range.get("value", "").lower()
        range_type = time_range.get("type", "relative")
        
        if range_type == "absolute":
            # 绝对日期
            try:
                date = datetime.fromisoformat(value)
                return date.replace(hour=0, minute=0, second=0), date.replace(hour=23, minute=59, second=59)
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
        
        return time_mappings.get(value, (None, None))
    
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
                
                for event, score in vector_results:
                    results.append((event, score, keyword))
            except Exception as e:
                print(f"Vector search failed for '{keyword}': {e}")
            
            # 关键词搜索（补充）
            try:
                keyword_results = await self.event_repo.keyword_search(
                    user_id=user_id,
                    query=keyword,
                    start_time=start_time,
                    end_time=end_time,
                    limit=top_k_per_keyword
                )
                
                # 关键词匹配的分数设为0.5
                for event in keyword_results:
                    results.append((event, 0.5, keyword))
            except Exception as e:
                print(f"Keyword search failed for '{keyword}': {e}")
            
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
            parts = [f"[{i}] {event.timestamp.strftime('%Y-%m-%d %H:%M')}"]
            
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
        
        time_range = f"{events[-1].timestamp.strftime('%H:%M')} - {events[0].timestamp.strftime('%H:%M')}"
        
        answer = f"找到 {len(events)} 条相关记录。\n"
        answer += f"时间范围: {time_range}\n"
        if top_apps:
            answer += f"主要应用: {', '.join([f'{app}({count}次)' for app, count in top_apps])}"
        
        return answer
