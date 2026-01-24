"""
事件/帧仓储实现
"""
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, delete, update, func, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import Event
from app.interfaces.repositories import IEventRepository


class EventRepository(IEventRepository):
    """事件仓储实现"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def save(self, event: Event) -> Event:
        self.session.add(event)
        await self.session.flush()
        await self.session.refresh(event)
        return event
    
    async def get_by_id(self, event_id: UUID) -> Optional[Event]:
        result = await self.session.execute(
            select(Event).where(Event.id == event_id)
        )
        return result.scalar_one_or_none()
    
    async def find_by_time_range(
        self,
        user_id: UUID,
        start: datetime,
        end: datetime,
        limit: int = 100,
        offset: int = 0
    ) -> List[Event]:
        result = await self.session.execute(
            select(Event)
            .where(Event.user_id == user_id)
            .where(Event.timestamp >= start)
            .where(Event.timestamp <= end)
            .order_by(Event.timestamp.asc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())
    
    async def count_by_time_range(
        self,
        user_id: UUID,
        start: datetime,
        end: datetime
    ) -> int:
        result = await self.session.execute(
            select(func.count(Event.id))
            .where(Event.user_id == user_id)
            .where(Event.timestamp >= start)
            .where(Event.timestamp <= end)
        )
        return result.scalar() or 0
    
    async def vector_search(
        self,
        user_id: UUID,
        query_vector: List[float],
        top_k: int = 10,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> List[tuple[Event, float]]:
        """
        使用 pgvector 进行余弦相似度搜索
        返回: List[(Event, similarity_score)]
        """
        # 构建向量字符串
        vector_str = f"[{','.join(map(str, query_vector))}]"
        
        # 构建查询
        query = f"""
            SELECT 
                e.*,
                1 - (e.embedding <=> '{vector_str}'::vector) as similarity
            FROM events e
            WHERE e.user_id = :user_id
            AND e.embedding IS NOT NULL
        """
        
        params = {"user_id": str(user_id)}
        
        if start_time:
            query += " AND e.timestamp >= :start_time"
            params["start_time"] = start_time
        
        if end_time:
            query += " AND e.timestamp <= :end_time"
            params["end_time"] = end_time
        
        query += f"""
            ORDER BY e.embedding <=> '{vector_str}'::vector
            LIMIT :top_k
        """
        params["top_k"] = top_k
        
        result = await self.session.execute(text(query), params)
        rows = result.fetchall()
        
        results = []
        for row in rows:
            # 创建 Event 对象
            event = Event(
                id=row.id,
                user_id=row.user_id,
                timestamp=row.timestamp,
                app_name=row.app_name,
                app_bundle_id=row.app_bundle_id,
                window_title=row.window_title,
                ocr_text=row.ocr_text,
                ocr_summary=row.ocr_summary,
                screenshot_url=row.screenshot_url,
                thumbnail_url=row.thumbnail_url,
                p_hash=row.p_hash,
                privacy_level=row.privacy_level,
                activity_type=row.activity_type,
                event_metadata=row.event_metadata,
                created_at=row.created_at
            )
            results.append((event, row.similarity))
        
        return results
    
    async def update_embedding(self, event_id: UUID, embedding: List[float]) -> bool:
        result = await self.session.execute(
            update(Event)
            .where(Event.id == event_id)
            .values(embedding=embedding)
        )
        return result.rowcount > 0
    
    async def delete(self, event_id: UUID) -> bool:
        result = await self.session.execute(
            delete(Event).where(Event.id == event_id)
        )
        return result.rowcount > 0
    
    async def delete_by_time_range(
        self,
        user_id: UUID,
        start: datetime,
        end: datetime
    ) -> int:
        result = await self.session.execute(
            delete(Event)
            .where(Event.user_id == user_id)
            .where(Event.timestamp >= start)
            .where(Event.timestamp <= end)
        )
        return result.rowcount
    
    async def find_by_phash(self, user_id: UUID, p_hash: str) -> Optional[Event]:
        result = await self.session.execute(
            select(Event)
            .where(Event.user_id == user_id)
            .where(Event.p_hash == p_hash)
            .order_by(Event.timestamp.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def find_similar_phash(
        self,
        user_id: UUID,
        p_hash: str,
        max_distance: int = 8,
        lookback_minutes: int = 10,
        limit: int = 200
    ) -> Optional[Event]:
        """按汉明距离查找相似 pHash，用于模糊去重"""
        cutoff = datetime.utcnow() - timedelta(minutes=lookback_minutes)

        result = await self.session.execute(
            select(Event)
            .where(Event.user_id == user_id)
            .where(Event.p_hash.is_not(None))
            .where(Event.timestamp >= cutoff)
            .order_by(Event.timestamp.desc())
            .limit(limit)
        )
        candidates = list(result.scalars().all())

        def _hamming(a: str, b: str) -> int:
            try:
                return bin(int(a, 16) ^ int(b, 16)).count("1")
            except Exception:
                # 如果不是 hex，退回按字符位比较
                max_len = max(len(a), len(b))
                a_padded = a.ljust(max_len, "0")
                b_padded = b.ljust(max_len, "0")
                return sum(ch1 != ch2 for ch1, ch2 in zip(a_padded, b_padded))

        best_match = None
        best_distance = None

        for event in candidates:
            if not event.p_hash:
                continue
            dist = _hamming(p_hash, event.p_hash)
            if dist <= max_distance and (best_distance is None or dist < best_distance):
                best_match = event
                best_distance = dist

        return best_match
    
    async def keyword_search(
        self,
        user_id: UUID,
        query: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 10
    ) -> List[Event]:
        """关键词搜索（在 OCR 文本、窗口标题、应用名中搜索）"""
        from sqlalchemy import or_
        
        conditions = [
            Event.user_id == user_id,
            or_(
                Event.ocr_text.ilike(f"%{query}%"),
                Event.window_title.ilike(f"%{query}%"),
                Event.app_name.ilike(f"%{query}%"),
                Event.ocr_summary.ilike(f"%{query}%")
            )
        ]
        
        if start_time:
            conditions.append(Event.timestamp >= start_time)
        if end_time:
            conditions.append(Event.timestamp <= end_time)
        
        result = await self.session.execute(
            select(Event)
            .where(*conditions)
            .order_by(Event.timestamp.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

