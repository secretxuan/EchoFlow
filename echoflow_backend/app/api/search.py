"""
搜索 API 路由
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import StreamingResponse

from app.core.deps import DBSession, CurrentUserId
from app.domain.schemas import (
    SearchQuery, SearchResponse, AskQuestion, AskResponse,
    ChatSessionResponse, ChatSessionDetail, ChatSessionListResponse,
    UpdateSessionTitle, ChatMessageResponse
)
from app.services import SearchService
from app.infrastructure.repositories import EventRepository, ChatRepository
from app.infrastructure.llm import LLMProviderFactory
from app.agents import SearchAgent
from app.agents.chat_agent import ChatAgent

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


def get_chat_agent(db: DBSession) -> ChatAgent:
    """获取聊天Agent实例"""
    return ChatAgent(
        event_repo=EventRepository(db),
        chat_repo=ChatRepository(db),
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


# ===== 会话管理 API =====

@router.get("/sessions", response_model=ChatSessionListResponse)
async def list_sessions(
    user_id: CurrentUserId,
    db: DBSession,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0)
):
    """获取用户的会话列表"""
    chat_repo = ChatRepository(db)
    sessions, total = await chat_repo.list_sessions(
        user_id=UUID(user_id),
        limit=limit,
        offset=offset
    )
    
    # 获取每个会话的消息数
    items = []
    for session in sessions:
        count = await chat_repo.get_message_count(session.id)
        items.append(ChatSessionResponse(
            id=session.id,
            title=session.title,
            is_active=session.is_active,
            created_at=session.created_at,
            updated_at=session.updated_at,
            message_count=count
        ))
    
    return ChatSessionListResponse(total=total, items=items)


@router.post("/sessions", response_model=ChatSessionResponse)
async def create_session(
    user_id: CurrentUserId,
    db: DBSession
):
    """创建新会话"""
    chat_repo = ChatRepository(db)
    session = await chat_repo.create_session(user_id=UUID(user_id))
    await db.commit()
    
    return ChatSessionResponse(
        id=session.id,
        title=session.title,
        is_active=session.is_active,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=0
    )


@router.get("/sessions/{session_id}", response_model=ChatSessionDetail)
async def get_session(
    session_id: UUID,
    user_id: CurrentUserId,
    db: DBSession
):
    """获取会话详情（含消息）"""
    chat_repo = ChatRepository(db)
    
    session = await chat_repo.get_session(session_id, UUID(user_id))
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    messages = await chat_repo.get_messages(session_id, limit=100)
    
    return ChatSessionDetail(
        id=session.id,
        title=session.title,
        is_active=session.is_active,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[ChatMessageResponse.model_validate(m) for m in messages]
    )


@router.patch("/sessions/{session_id}")
async def update_session(
    session_id: UUID,
    data: UpdateSessionTitle,
    user_id: CurrentUserId,
    db: DBSession
):
    """更新会话标题"""
    chat_repo = ChatRepository(db)
    
    success = await chat_repo.update_session_title(
        session_id=session_id,
        user_id=UUID(user_id),
        title=data.title
    )
    
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    
    await db.commit()
    return {"success": True}


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: UUID,
    user_id: CurrentUserId,
    db: DBSession
):
    """删除会话"""
    chat_repo = ChatRepository(db)
    
    success = await chat_repo.delete_session(session_id, UUID(user_id))
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    
    await db.commit()
    return {"success": True}


# ===== AI 问答 API =====

@router.post("/ask", response_model=AskResponse)
async def ask_question(
    data: AskQuestion,
    user_id: CurrentUserId,
    db: DBSession,
    search_agent: SearchAgent = Depends(get_search_agent)
):
    """
    AI 问答（使用智能搜索Agent）- 非流式版本
    """
    chat_repo = ChatRepository(db)
    
    # 获取或创建会话
    session_id = data.session_id
    if not session_id:
        session = await chat_repo.create_session(user_id=UUID(user_id))
        session_id = session.id
        await db.commit()
    
    result = await search_agent.search(
        user_id=UUID(user_id),
        question=data.question,
        top_k=20
    )
    
    return AskResponse(
        question=result["question"],
        answer=result["answer"],
        related_events=result["related_events"],
        session_id=session_id,
        confidence=None
    )


@router.post("/ask/stream")
async def ask_question_stream(
    data: AskQuestion,
    user_id: CurrentUserId,
    db: DBSession
):
    """
    AI 问答（流式响应 - 多轮对话版）
    
    SSE 消息格式:
    - data: {"type":"thought","step":"intent_analysis","content":{...}}
    - data: {"type":"retrieval","content":{...}}
    - data: {"type":"answer","content":"..."}
    - data: {"type":"related_events","content":[...]}
    - data: {"type":"done","session_id":"..."}
    """
    import json
    import asyncio
    
    # 自定义 JSON 编码器
    class CustomEncoder(json.JSONEncoder):
        def default(self, obj):
            if isinstance(obj, UUID):
                return str(obj)
            if hasattr(obj, 'isoformat'):
                return obj.isoformat()
            return super().default(obj)
    
    chat_repo = ChatRepository(db)
    
    # 获取或创建会话
    session_id = data.session_id
    if not session_id:
        session = await chat_repo.create_session(user_id=UUID(user_id))
        session_id = session.id
        await db.commit()
    else:
        # 验证会话归属
        session = await chat_repo.get_session(session_id, UUID(user_id))
        if not session:
            raise HTTPException(status_code=404, detail="Session not found")
    
    # 创建 ChatAgent
    chat_agent = ChatAgent(
        event_repo=EventRepository(db),
        chat_repo=chat_repo,
        llm_factory=LLMProviderFactory()
    )
    
    async def generate():
        try:
            async for message in chat_agent.chat_stream(
                user_id=UUID(user_id),
                session_id=session_id,
                message=data.question
            ):
                json_str = json.dumps(message, ensure_ascii=False, cls=CustomEncoder)
                yield f"data: {json_str}\n\n"
                await asyncio.sleep(0)
            
            # 提交数据库更改
            await db.commit()
                
        except Exception as e:
            print(f"[Stream API] Error: {type(e).__name__}: {e}")
            import traceback
            traceback.print_exc()
            
            error_msg = {
                "type": "error",
                "content": {"message": f"对话失败: {str(e)}"},
                "timestamp": __import__('time').time()
            }
            yield f"data: {json.dumps(error_msg, ensure_ascii=False)}\n\n"
            yield f"data: {{\"type\":\"done\",\"session_id\":\"{session_id}\"}}\n\n"
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
            "Content-Type": "text/event-stream; charset=utf-8"
        }
    )



