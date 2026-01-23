"""
时间轴 API 路由
"""
from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.deps import DBSession, CurrentUserId
from app.domain.schemas import TimelineResponse
from app.services import TimelineService
from app.infrastructure.repositories import EventRepository

router = APIRouter(prefix="/timeline")


def get_timeline_service(db: DBSession) -> TimelineService:
    """获取时间轴服务实例"""
    return TimelineService(event_repo=EventRepository(db))


@router.get("/frames", response_model=TimelineResponse)
async def get_frames(
    user_id: CurrentUserId,
    timeline_service: TimelineService = Depends(get_timeline_service),
    start_time: datetime = Query(..., description="开始时间"),
    end_time: datetime = Query(..., description="结束时间"),
    app_filter: Optional[str] = Query(None, description="应用名过滤"),
    activity_type: Optional[str] = Query(None, description="活动类型过滤"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0)
):
    """
    获取时间范围内的帧列表
    用于时间轴回放
    """
    result = await timeline_service.get_frames(
        user_id=UUID(user_id),
        start_time=start_time,
        end_time=end_time,
        app_filter=app_filter,
        activity_type=activity_type,
        limit=limit,
        offset=offset
    )
    
    return TimelineResponse(
        frames=result["frames"],
        total=result["total"]
    )


@router.get("/summary")
async def get_daily_summary(
    user_id: CurrentUserId,
    timeline_service: TimelineService = Depends(get_timeline_service),
    date: Optional[str] = Query(None, description="日期字符串，格式 YYYY-MM-DD，默认今天")
):
    """
    获取某天的活动摘要
    用于首页展示
    """
    if date:
        # 解析日期字符串
        try:
            parsed_date = datetime.strptime(date, "%Y-%m-%d")
        except ValueError:
            # 尝试解析 ISO 格式
            try:
                parsed_date = datetime.fromisoformat(date.replace('Z', '+00:00'))
            except:
                parsed_date = datetime.now()
    else:
        parsed_date = datetime.now()
    
    return await timeline_service.get_daily_summary(
        user_id=UUID(user_id),
        date=parsed_date
    )


@router.get("/stats")
async def get_timeline_stats(
    user_id: CurrentUserId,
    db: DBSession,
    start_time: datetime = Query(...),
    end_time: datetime = Query(...)
):
    """
    获取时间范围内的统计数据
    """
    event_repo = EventRepository(db)
    
    # 获取事件
    events = await event_repo.find_by_time_range(
        user_id=UUID(user_id),
        start=start_time,
        end=end_time,
        limit=10000
    )
    
    # 统计
    total_events = len(events)
    app_counts = {}
    activity_counts = {}
    hourly_counts = {}
    
    for event in events:
        # 应用统计
        if event.app_name:
            app_counts[event.app_name] = app_counts.get(event.app_name, 0) + 1
        
        # 活动类型统计
        if event.activity_type:
            activity_counts[event.activity_type] = activity_counts.get(event.activity_type, 0) + 1
        
        # 每小时统计
        hour = event.timestamp.hour
        hourly_counts[hour] = hourly_counts.get(hour, 0) + 1
    
    return {
        "total_events": total_events,
        "app_distribution": app_counts,
        "activity_distribution": activity_counts,
        "hourly_distribution": hourly_counts,
        "time_range": {
            "start": start_time.isoformat(),
            "end": end_time.isoformat()
        }
    }

