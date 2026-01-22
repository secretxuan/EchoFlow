"""
数据捕获服务
处理截图上传、元数据存储
"""
from datetime import datetime
from typing import Optional
from uuid import UUID
import hashlib

from app.core.exceptions import BadRequestException, NotFoundException
from app.domain.models import Event
from app.infrastructure.repositories import EventRepository
from app.infrastructure.storage import MinIOStorage


class CaptureService:
    """数据捕获服务"""
    
    def __init__(
        self,
        event_repo: EventRepository,
        storage: MinIOStorage
    ):
        self.event_repo = event_repo
        self.storage = storage
    
    async def upload_frame(
        self,
        user_id: UUID,
        image_data: bytes,
        timestamp: datetime,
        app_name: Optional[str] = None,
        app_bundle_id: Optional[str] = None,
        window_title: Optional[str] = None,
        ocr_text: Optional[str] = None,
        is_sensitive: bool = False,
        p_hash: Optional[str] = None,
        event_metadata: Optional[dict] = None
    ) -> Event:
        """
        上传帧/截图
        包含智能去重逻辑
        """
        # 如果提供了 pHash，检查是否重复
        if p_hash:
            existing = await self.event_repo.find_by_phash(user_id, p_hash)
            if existing:
                # 画面相似，跳过上传
                return existing
        
        # 生成文件路径
        date_path = timestamp.strftime("%Y/%m/%d")
        file_name = f"{timestamp.strftime('%H%M%S')}_{hashlib.md5(image_data[:1000]).hexdigest()[:8]}.webp"
        image_path = f"users/{user_id}/frames/{date_path}/{file_name}"
        thumb_path = f"users/{user_id}/thumbs/{date_path}/{file_name}"
        
        # 上传图片和缩略图
        screenshot_url, thumbnail_url = await self.storage.upload_with_thumbnail(
            file_data=image_data,
            path=image_path,
            thumbnail_path=thumb_path,
            content_type="image/webp"
        )
        
        # 生成 OCR 摘要
        ocr_summary = None
        if ocr_text:
            ocr_summary = ocr_text[:200] if len(ocr_text) > 200 else ocr_text
        
        # 确定隐私级别
        privacy_level = 2 if is_sensitive else 0
        
        # 创建事件记录
        event = Event(
            user_id=user_id,
            timestamp=timestamp,
            app_name=app_name,
            app_bundle_id=app_bundle_id,
            window_title=window_title,
            ocr_text=ocr_text,
            ocr_summary=ocr_summary,
            screenshot_url=screenshot_url,
            thumbnail_url=thumbnail_url,
            p_hash=p_hash,
            privacy_level=privacy_level,
            event_metadata=event_metadata
        )
        
        return await self.event_repo.save(event)
    
    async def get_event(self, event_id: UUID, user_id: UUID) -> Event:
        """获取事件详情"""
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise NotFoundException("Event", str(event_id))
        
        # 验证所有权
        if event.user_id != user_id:
            raise NotFoundException("Event", str(event_id))
        
        return event
    
    async def delete_event(self, event_id: UUID, user_id: UUID) -> bool:
        """删除事件"""
        event = await self.get_event(event_id, user_id)
        
        # 删除存储的文件
        if event.screenshot_url:
            path = self._url_to_path(event.screenshot_url)
            await self.storage.delete(path)
        
        if event.thumbnail_url:
            path = self._url_to_path(event.thumbnail_url)
            await self.storage.delete(path)
        
        # 删除数据库记录
        return await self.event_repo.delete(event_id)
    
    async def delete_time_range(
        self,
        user_id: UUID,
        start: datetime,
        end: datetime
    ) -> int:
        """删除时间范围内的所有事件"""
        # 获取所有事件
        events = await self.event_repo.find_by_time_range(
            user_id, start, end, limit=10000
        )
        
        # 删除文件
        for event in events:
            if event.screenshot_url:
                path = self._url_to_path(event.screenshot_url)
                await self.storage.delete(path)
            if event.thumbnail_url:
                path = self._url_to_path(event.thumbnail_url)
                await self.storage.delete(path)
        
        # 批量删除数据库记录
        return await self.event_repo.delete_by_time_range(user_id, start, end)
    
    def _url_to_path(self, url: str) -> str:
        """从 URL 提取存储路径"""
        # URL 格式: http://endpoint/bucket/path
        parts = url.split('/')
        # 跳过 protocol://endpoint/bucket
        return '/'.join(parts[4:])

