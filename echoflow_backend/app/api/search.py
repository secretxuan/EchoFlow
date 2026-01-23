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
from app.agents import SearchAgent

router = APIRouter(prefix="/search")


def get_search_service(db: DBSession) -> SearchService:
    """获取搜索服务实例"""
    return SearchService(
        event_repo=EventRepository(db),
        llm_factory=LLMProviderFactory()
    )


def get_search_agent(db: DBSession) -> SearchAgent:
    """获取搜索Agent实例"""
    return SearchAgent(
        event_repo=EventRepository(db),
        llm_factory=LLMProviderFactory()
    )


@router.post("", response_model=SearchResponse)
async def semantic_search(
    data: SearchQuery,
    user_id: CurrentUserId,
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
    user_id: CurrentUserId,
    search_service: SearchService = Depends(get_search_service),
    q: str = Query(..., min_length=1, max_length=500, description="搜索关键词"),
    start_time: Optional[datetime] = Query(None),
    end_time: Optional[datetime] = Query(None),
    top_k: int = Query(10, ge=1, le=50)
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
    user_id: CurrentUserId,
    search_agent: SearchAgent = Depends(get_search_agent)
):
    """
    AI 问答（使用智能搜索Agent）
    1. 分析用户问题，提取关键词和时间范围
    2. 多关键词并行检索
    3. 聚合结果，生成回答
    """
    result = await search_agent.search(
        user_id=UUID(user_id),
        question=data.question,
        top_k=20
    )
    
    return AskResponse(
        question=result["question"],
        answer=result["answer"],
        related_events=result["related_events"],
        confidence=None  # TODO: 可以基于 search_info 计算
    )


@router.post("/ask/stream")
async def ask_question_stream(
    data: AskQuestion,
    user_id: CurrentUserId,
    db: DBSession
):
    """
    AI 问答（流式响应）
    使用SearchAgent进行智能检索，流式生成回答
    """
    from app.interfaces.llm import LLMMessage
    import json
    
    event_repo = EventRepository(db)
    llm_factory = LLMProviderFactory()
    search_agent = SearchAgent(event_repo=event_repo, llm_factory=llm_factory)
    
    # 使用SearchAgent分析问题并检索（复用分析和检索逻辑）
    analysis = await search_agent._analyze_question(data.question)
    keywords = analysis.get("keywords", [data.question])
    time_range = analysis.get("time_range")
    
    start_time, end_time = search_agent._parse_time_range(time_range)
    
    # 多关键词检索
    all_events = await search_agent._multi_keyword_search(
        user_id=UUID(user_id),
        keywords=keywords,
        start_time=start_time,
        end_time=end_time,
        top_k_per_keyword=5
    )
    
    unique_events = search_agent._deduplicate_and_rank(all_events, keywords)[:10]
    
    # 构建上下文
    context = search_agent._build_rich_context(unique_events)
    
    # 流式生成
    llm = llm_factory.get_provider()
    
    messages = [
        LLMMessage(
            role="system",
            content="""你是 EchoFlow 的智能助手，帮助用户回忆屏幕活动历史。
基于提供的上下文回答问题。回答要简洁准确。如果信息不足，诚实说明。"""
        ),
        LLMMessage(
            role="user",
            content=f"""相关屏幕记录（共{len(unique_events)}条，通过关键词 {keywords} 检索）：

{context}

---
问题：{data.question}"""
        )
    ]
    
    async def generate():
        # 先发送检索信息
        search_info = {
            "type": "search_info",
            "keywords": keywords,
            "results_count": len(unique_events)
        }
        yield f"data: {json.dumps(search_info, ensure_ascii=False)}\n\n"
        
        # 流式生成回答
        async for chunk in llm.generate_text_stream(messages):
            yield f"data: {chunk}\n\n"
        yield "data: [DONE]\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream"
    )

