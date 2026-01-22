"""
数据捕获 API 路由
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, UploadFile, File, Form
from pydantic import BaseModel

from app.core.deps import DBSession, CurrentUserId
from app.domain.schemas import EventResponse, FrameUploadResponse, BaseResponse
from app.services import CaptureService
from app.infrastructure.repositories import EventRepository
from app.infrastructure.storage import MinIOStorage
from app.infrastructure.llm import LLMProviderFactory
from app.worker.tasks import process_embedding

router = APIRouter(prefix="/capture")


def get_capture_service(db: DBSession) -> CaptureService:
    """获取数据捕获服务实例"""
    return CaptureService(
        event_repo=EventRepository(db),
        storage=MinIOStorage(),
        llm_factory=LLMProviderFactory()  # 添加 LLM 工厂用于视觉分析
    )


@router.post("/upload", response_model=FrameUploadResponse)
async def upload_frame(
    user_id: CurrentUserId,
    capture_service: CaptureService = Depends(get_capture_service),
    image: UploadFile = File(...),
    timestamp: datetime = Form(...),
    app_name: Optional[str] = Form(None),
    app_bundle_id: Optional[str] = Form(None),
    window_title: Optional[str] = Form(None),
    ocr_text: Optional[str] = Form(None),
    is_sensitive: bool = Form(False),
    p_hash: Optional[str] = Form(None)
):
    """
    上传截图帧
    桌面客户端调用此接口上传屏幕截图
    """
    # 读取图片数据
    image_data = await image.read()
    
    # 创建事件
    event = await capture_service.upload_frame(
        user_id=UUID(user_id),
        image_data=image_data,
        timestamp=timestamp,
        app_name=app_name,
        app_bundle_id=app_bundle_id,
        window_title=window_title,
        ocr_text=ocr_text,
        is_sensitive=is_sensitive,
        p_hash=p_hash
    )
    
    # 异步处理 embedding
    process_embedding.delay(str(event.id))
    
    return FrameUploadResponse(
        file_id=event.id,
        screenshot_url=event.screenshot_url,
        thumbnail_url=event.thumbnail_url
    )


@router.get("/events/{event_id}", response_model=EventResponse)
async def get_event(
    event_id: UUID,
    user_id: CurrentUserId,
    capture_service: CaptureService = Depends(get_capture_service)
):
    """获取事件详情"""
    event = await capture_service.get_event(event_id, UUID(user_id))
    return EventResponse.model_validate(event)


@router.delete("/events/{event_id}", response_model=BaseResponse)
async def delete_event(
    event_id: UUID,
    user_id: CurrentUserId,
    capture_service: CaptureService = Depends(get_capture_service)
):
    """删除单个事件"""
    await capture_service.delete_event(event_id, UUID(user_id))
    return BaseResponse(message="Event deleted successfully")


class DeleteTimeRangeRequest(BaseModel):
    start_time: datetime
    end_time: datetime


@router.post("/events/delete-range")
async def delete_time_range(
    data: DeleteTimeRangeRequest,
    user_id: CurrentUserId,
    capture_service: CaptureService = Depends(get_capture_service)
):
    """删除时间范围内的所有事件（隐私保护功能）"""
    deleted_count = await capture_service.delete_time_range(
        user_id=UUID(user_id),
        start=data.start_time,
        end=data.end_time
    )
    return {
        "message": f"Deleted {deleted_count} events",
        "deleted_count": deleted_count
    }

