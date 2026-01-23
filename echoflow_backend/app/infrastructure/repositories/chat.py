"""
聊天会话 Repository
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, update, delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.domain.models import ChatSession, ChatMessage


class ChatRepository:
    """聊天会话和消息的数据访问层"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    # ===== Session 操作 =====
    
    async def create_session(self, user_id: UUID, title: str = "新对话") -> ChatSession:
        """创建新会话"""
        session = ChatSession(
            user_id=user_id,
            title=title
        )
        self.session.add(session)
        await self.session.flush()
        return session
    
    async def get_session(self, session_id: UUID, user_id: UUID) -> Optional[ChatSession]:
        """获取会话（验证用户归属）"""
        result = await self.session.execute(
            select(ChatSession)
            .where(ChatSession.id == session_id)
            .where(ChatSession.user_id == user_id)
        )
        return result.scalar_one_or_none()
    
    async def get_session_with_messages(
        self, 
        session_id: UUID, 
        user_id: UUID,
        message_limit: int = 50
    ) -> Optional[ChatSession]:
        """获取会话及其消息"""
        result = await self.session.execute(
            select(ChatSession)
            .options(selectinload(ChatSession.messages))
            .where(ChatSession.id == session_id)
            .where(ChatSession.user_id == user_id)
        )
        session = result.scalar_one_or_none()
        return session
    
    async def list_sessions(
        self, 
        user_id: UUID, 
        limit: int = 20, 
        offset: int = 0
    ) -> tuple[List[ChatSession], int]:
        """获取用户的会话列表"""
        # 查询总数
        count_result = await self.session.execute(
            select(func.count(ChatSession.id))
            .where(ChatSession.user_id == user_id)
            .where(ChatSession.is_active == True)
        )
        total = count_result.scalar() or 0
        
        # 查询列表
        result = await self.session.execute(
            select(ChatSession)
            .where(ChatSession.user_id == user_id)
            .where(ChatSession.is_active == True)
            .order_by(ChatSession.updated_at.desc())
            .offset(offset)
            .limit(limit)
        )
        sessions = list(result.scalars().all())
        
        return sessions, total
    
    async def update_session_title(
        self, 
        session_id: UUID, 
        user_id: UUID, 
        title: str
    ) -> bool:
        """更新会话标题"""
        result = await self.session.execute(
            update(ChatSession)
            .where(ChatSession.id == session_id)
            .where(ChatSession.user_id == user_id)
            .values(title=title, updated_at=datetime.utcnow())
        )
        return result.rowcount > 0
    
    async def touch_session(self, session_id: UUID) -> None:
        """更新会话的 updated_at"""
        await self.session.execute(
            update(ChatSession)
            .where(ChatSession.id == session_id)
            .values(updated_at=datetime.utcnow())
        )
    
    async def delete_session(self, session_id: UUID, user_id: UUID) -> bool:
        """删除会话（软删除）"""
        result = await self.session.execute(
            update(ChatSession)
            .where(ChatSession.id == session_id)
            .where(ChatSession.user_id == user_id)
            .values(is_active=False)
        )
        return result.rowcount > 0
    
    async def hard_delete_session(self, session_id: UUID, user_id: UUID) -> bool:
        """彻底删除会话"""
        result = await self.session.execute(
            delete(ChatSession)
            .where(ChatSession.id == session_id)
            .where(ChatSession.user_id == user_id)
        )
        return result.rowcount > 0
    
    # ===== Message 操作 =====
    
    async def add_message(
        self, 
        session_id: UUID, 
        role: str, 
        content: str,
        extra_data: Optional[dict] = None
    ) -> ChatMessage:
        """添加消息到会话"""
        message = ChatMessage(
            session_id=session_id,
            role=role,
            content=content,
            extra_data=extra_data
        )
        self.session.add(message)
        
        # 更新会话时间
        await self.touch_session(session_id)
        
        await self.session.flush()
        return message
    
    async def get_messages(
        self, 
        session_id: UUID, 
        limit: int = 50,
        before_id: Optional[UUID] = None
    ) -> List[ChatMessage]:
        """获取会话的消息列表"""
        query = (
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc())
            .limit(limit)
        )
        
        if before_id:
            # 分页查询
            subquery = select(ChatMessage.created_at).where(ChatMessage.id == before_id)
            query = query.where(ChatMessage.created_at < subquery.scalar_subquery())
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def get_recent_messages(
        self, 
        session_id: UUID, 
        limit: int = 10
    ) -> List[ChatMessage]:
        """获取最近的N条消息（用于上下文）"""
        result = await self.session.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.desc())
            .limit(limit)
        )
        messages = list(result.scalars().all())
        # 反转为时间正序
        messages.reverse()
        return messages
    
    async def get_message_count(self, session_id: UUID) -> int:
        """获取会话消息数量"""
        result = await self.session.execute(
            select(func.count(ChatMessage.id))
            .where(ChatMessage.session_id == session_id)
        )
        return result.scalar() or 0
