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
    print(f"[Search API] POST /search - User: {user_id}, Query: '{data.query}', top_k: {data.top_k}")
    
    try:
        result = await search_service.semantic_search(
            user_id=UUID(user_id),
            query=data.query,
            start_time=data.start_time,
            end_time=data.end_time,
            top_k=data.top_k
        )
        
        print(f"[Search API] Results: {result['total']} total, returning {len(result['results'])} results")
        
        response = SearchResponse(
            query=result["query"],
            results=result["results"],
            total=result["total"]
        )
        
        # 验证返回的数据结构
        if result["results"]:
            first_result = result["results"][0]
            print(f"[Search API] First result structure: event_id={first_result.event.id if hasattr(first_result, 'event') else 'N/A'}, score={first_result.score if hasattr(first_result, 'score') else 'N/A'}")
        
        return response
    except Exception as e:
        print(f"[Search API] ERROR: {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        raise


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
    AI 问答（流式响应 - 增强版）
    使用 SearchAgent.search_with_stream 进行智能检索，实时输出思考过程和答案
    
    SSE 消息格式:
    - data: {"type":"thought","step":"intent_analysis","content":{...}}
    - data: {"type":"data","step":"retrieval","content":{...}}
    - data: {"type":"answer","content":"..."}
    - data: {"type":"related_events","content":[...]}
    - data: {"type":"done"}
    """
    import json
    
    # 自定义 JSON 编码器，处理 UUID 等特殊类型
    class CustomEncoder(json.JSONEncoder):
        def default(self, obj):
            if isinstance(obj, UUID):
                return str(obj)
            if hasattr(obj, 'isoformat'):  # datetime
                return obj.isoformat()
            return super().default(obj)
    
    event_repo = EventRepository(db)
    llm_factory = LLMProviderFactory()
    search_agent = SearchAgent(event_repo=event_repo, llm_factory=llm_factory)
    
    async def generate():
        try:
            # 使用增强版流式搜索
            async for message in search_agent.search_with_stream(
                user_id=UUID(user_id),
                question=data.question,
                top_k=20
            ):
                # 将消息转为 SSE 格式，使用自定义编码器
                json_str = json.dumps(message, ensure_ascii=False, cls=CustomEncoder)
                yield f"data: {json_str}\n\n"
                
        except Exception as e:
            print(f"[Stream API] Error: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            
            # 发送错误消息
            error_msg = {
                "type": "error",
                "content": {"message": f"搜索失败: {str(e)}"},
                "timestamp": __import__('time').time()
            }
            yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\n\n"
            yield "data: {\"type\":\"done\"}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"  # 禁用 nginx 缓冲
        }
    )


