"""
搜索服务
处理语义搜索和 AI 问答
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from app.domain.models import Event
from app.domain.schemas import SearchResult, EventResponse
from app.infrastructure.repositories import EventRepository
from app.infrastructure.llm import LLMProviderFactory
from app.interfaces.llm import LLMMessage


class SearchService:
    """搜索服务"""
    
    def __init__(
        self,
        event_repo: EventRepository,
        llm_factory: LLMProviderFactory
    ):
        self.event_repo = event_repo
        self.llm_factory = llm_factory
    
    async def semantic_search(
        self,
        user_id: UUID,
        query: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        top_k: int = 10
    ) -> dict:
        """
        语义搜索
        尝试使用向量相似度搜索，如果不可用则降级为关键词搜索
        """
        print(f"[SearchService] semantic_search called: user={user_id}, query='{query}', top_k={top_k}")
        search_results = []
        search_method = "none"
        
        # Step 1: 尝试向量搜索
        try:
            print(f"[SearchService] Attempting vector search...")
            embedding_provider = self.llm_factory.get_embedding_provider()
            query_embedding = await embedding_provider.generate_embedding(query)
            
            print(f"[SearchService] Embedding generated, dimension: {len(query_embedding.embedding)}")
            
            results = await self.event_repo.vector_search(
                user_id=user_id,
                query_vector=query_embedding.embedding,
                top_k=top_k,
                start_time=start_time,
                end_time=end_time
            )
            
            print(f"[SearchService] Vector search returned {len(results)} results")
            search_method = "vector"
            
            for event, score in results:
                search_results.append(SearchResult(
                    event=EventResponse.model_validate(event),
                    score=score,
                    highlight=self._generate_highlight(event, query)
                ))
        except Exception as e:
            print(f"[SearchService] Vector search FAILED: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
        
        # Step 2: 如果向量搜索失败或无结果，尝试关键词搜索
        if not search_results:
            try:
                print(f"[SearchService] Trying keyword search...")
                results = await self._keyword_search(
                    user_id=user_id,
                    query=query,
                    start_time=start_time,
                    end_time=end_time,
                    limit=top_k
                )
                
                print(f"[SearchService] Keyword search returned {len(results)} results")
                search_method = "keyword" if results else search_method
                
                for event in results:
                    search_results.append(SearchResult(
                        event=EventResponse.model_validate(event),
                        score=0.8,
                        highlight=self._generate_highlight(event, query)
                    ))
            except Exception as e:
                print(f"[SearchService] Keyword search FAILED: {type(e).__name__}: {e}")
        
        print(f"[SearchService] Returning {len(search_results)} results (method: {search_method})")
        
        return {
            "query": query,
            "results": search_results,
            "total": len(search_results)
        }
    
    async def _keyword_search(
        self,
        user_id: UUID,
        query: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 10
    ) -> List[Event]:
        """关键词搜索（降级方案）"""
        return await self.event_repo.keyword_search(
            user_id=user_id,
            query=query,
            start_time=start_time,
            end_time=end_time,
            limit=limit
        )
    
    async def ask_question(
        self,
        user_id: UUID,
        question: str,
        context_event_id: Optional[UUID] = None,
        include_history: bool = True
    ) -> dict:
        """
        AI 问答
        基于历史数据回答用户问题
        """
        # 如果指定了特定事件，获取它
        context_events = []
        
        if context_event_id:
            event = await self.event_repo.get_by_id(context_event_id)
            if event and event.user_id == user_id:
                context_events.append(event)
        
        # 如果包含历史，进行搜索（语义或关键词）
        if include_history:
            try:
                search_result = await self.semantic_search(
                    user_id=user_id,
                    query=question,
                    top_k=5
                )
                for item in search_result["results"]:
                    event = await self.event_repo.get_by_id(item.event.id)
                    if event and event not in context_events:
                        context_events.append(event)
            except Exception as e:
                print(f"Search failed in ask_question: {e}")
        
        # 构建上下文
        context = self._build_context_for_qa(context_events)
        
        # 调用 LLM 生成回答
        llm_provider = self.llm_factory.get_provider()
        
        messages = [
            LLMMessage(
                role="system",
                content="""你是 EchoFlow 的智能助手，帮助用户回忆和分析他们的屏幕活动历史。
基于提供的屏幕记录上下文，回答用户的问题。
如果上下文中没有相关信息，诚实地告诉用户。
回答要简洁、准确、有帮助。"""
            ),
            LLMMessage(
                role="user",
                content=f"""基于以下屏幕活动记录回答问题:

{context}

问题: {question}

请根据上述记录提供准确的回答。如果记录中没有相关信息，请说明。"""
            )
        ]
        
        response = await llm_provider.generate_text(messages)
        
        return {
            "question": question,
            "answer": response.content,
            "related_events": [EventResponse.model_validate(e) for e in context_events[:5]],
            "confidence": None  # TODO: 计算置信度
        }
    
    def _generate_highlight(self, event: Event, query: str) -> Optional[str]:
        """生成搜索结果高亮"""
        if not event.ocr_text:
            return None
        
        # 简单的关键词匹配高亮
        query_words = query.lower().split()
        text = event.ocr_text
        
        for word in query_words:
            if word in text.lower():
                # 找到包含关键词的片段
                idx = text.lower().find(word)
                start = max(0, idx - 50)
                end = min(len(text), idx + len(word) + 50)
                snippet = text[start:end]
                if start > 0:
                    snippet = "..." + snippet
                if end < len(text):
                    snippet = snippet + "..."
                return snippet
        
        # 返回前 100 字符
        return text[:100] + "..." if len(text) > 100 else text
    
    def _build_context_for_qa(self, events: List[Event]) -> str:
        """构建 QA 上下文"""
        if not events:
            return "没有找到相关的屏幕记录。"
        
        context_parts = []
        for i, event in enumerate(events, 1):
            parts = [f"记录 {i}:"]
            parts.append(f"  时间: {event.timestamp.strftime('%Y-%m-%d %H:%M:%S')}")
            
            if event.app_name:
                parts.append(f"  应用: {event.app_name}")
            
            if event.window_title:
                parts.append(f"  窗口: {event.window_title}")
            
            if event.ocr_text:
                # 截断过长的文本
                ocr = event.ocr_text[:500] + "..." if len(event.ocr_text) > 500 else event.ocr_text
                parts.append(f"  内容: {ocr}")
            
            context_parts.append("\n".join(parts))
        
        return "\n\n".join(context_parts)

