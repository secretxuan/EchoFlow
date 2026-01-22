"""
搜索 API 路由
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from app.core.deps import DBSession, CurrentUserId
from app.domain.schemas import SearchQuery, SearchResponse, AskQuestion, AskResponse
from app.services import SearchService
from app.infrastructure.repositories import EventRepository
from app.infrastructure.llm import LLMProviderFactory

router = APIRouter(prefix="/search")


def get_search_service(db: DBSession) -> SearchService:
    """获取搜索服务实例"""
    return SearchService(
        event_repo=EventRepository(db),
        llm_factory=LLMProviderFactory()
    )


@router.post("", response_model=SearchResponse)
async def semantic_search(
    data: SearchQuery,
    user_id: str = Depends(CurrentUserId),
    search_service: SearchService = Depends(get_search_service)
):
    """
    语义搜索
    使用向量相似度搜索历史记录
    """
    result = await search_service.semantic_search(
        user_id=UUID(user_id),
        query=data.query,
        start_time=data.start_time,
        end_time=data.end_time,
        top_k=data.top_k
    )
    
    return SearchResponse(
        query=result["query"],
        results=result["results"],
        total=result["total"]
    )


@router.get("")
async def quick_search(
    q: str = Query(..., min_length=1, max_length=500, description="搜索关键词"),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    top_k: int = Query(10, ge=1, le=50),
    user_id: str = Depends(CurrentUserId),
    search_service: SearchService = Depends(get_search_service)
):
    """快速搜索（GET 方法，方便调用）"""
    result = await search_service.semantic_search(
        user_id=UUID(user_id),
        query=q,
        start_time=start_time,
        end_time=end_time,
        top_k=top_k
    )
    
    return SearchResponse(
        query=result["query"],
        results=result["results"],
        total=result["total"]
    )


@router.post("/ask", response_model=AskResponse)
async def ask_question(
    data: AskQuestion,
    user_id: str = Depends(CurrentUserId),
    search_service: SearchService = Depends(get_search_service)
):
    """
    AI 问答
    基于历史数据回答问题
    """
    result = await search_service.ask_question(
        user_id=UUID(user_id),
        question=data.question,
        context_event_id=data.context_event_id,
        include_history=data.include_history
    )
    
    return AskResponse(
        question=result["question"],
        answer=result["answer"],
        related_events=result["related_events"],
        confidence=result.get("confidence")
    )


@router.post("/ask/stream")
async def ask_question_stream(
    data: AskQuestion,
    user_id: str = Depends(CurrentUserId),
    db: DBSession = Depends()
):
    """
    AI 问答（流式响应）
    """
    from app.interfaces.llm import LLMMessage
    
    event_repo = EventRepository(db)
    llm_factory = LLMProviderFactory()
    
    # 搜索相关事件
    embedding_provider = llm_factory.get_embedding_provider()
    query_embedding = await embedding_provider.generate_embedding(data.question)
    
    results = await event_repo.vector_search(
        user_id=UUID(user_id),
        query_vector=query_embedding.embedding,
        top_k=5
    )
    
    # 构建上下文
    context_parts = []
    for event, score in results:
        parts = [f"时间: {event.timestamp.strftime('%Y-%m-%d %H:%M:%S')}"]
        if event.app_name:
            parts.append(f"应用: {event.app_name}")
        if event.window_title:
            parts.append(f"窗口: {event.window_title}")
        if event.ocr_text:
            ocr = event.ocr_text[:300] + "..." if len(event.ocr_text) > 300 else event.ocr_text
            parts.append(f"内容: {ocr}")
        context_parts.append("\n".join(parts))
    
    context = "\n\n---\n\n".join(context_parts) if context_parts else "没有找到相关记录。"
    
    # 流式生成
    llm = llm_factory.get_provider()
    
    messages = [
        LLMMessage(
            role="system",
            content="""你是 EchoFlow 的智能助手，帮助用户回忆屏幕活动历史。
基于提供的上下文回答问题。如果信息不足，诚实说明。"""
        ),
        LLMMessage(
            role="user",
            content=f"""相关记录：
{context}

问题：{data.question}"""
        )
    ]
    
    async def generate():
        async for chunk in llm.generate_text_stream(messages):
            yield f"data: {chunk}\n\n"
        yield "data: [DONE]\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream"
    )

