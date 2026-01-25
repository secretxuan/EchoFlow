"""
时间轴服务
处理帧列表、时间轴查询
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from app.domain.models import Event
from app.domain.schemas import TimelineFrame
from app.infrastructure.repositories import EventRepository
from app.core.config import settings


def fix_minio_url(url: Optional[str]) -> Optional[str]:
    """修复 MinIO URL，将内部地址替换为外部可访问地址"""
    if not url:
        return url
    # 如果配置了公共 URL，使用它替换内部地址
    if settings.MINIO_PUBLIC_URL:
        # 替换 http://minio:9000 为配置的公共 URL
        internal_patterns = [
            f"http://minio:9000",
            f"http://{settings.MINIO_ENDPOINT}",
        ]
        for pattern in internal_patterns:
            if pattern in url:
                return url.replace(pattern, settings.MINIO_PUBLIC_URL.rstrip('/'))
    return url


class TimelineService:
    """时间轴服务"""
    
    def __init__(self, event_repo: EventRepository):
        self.event_repo = event_repo
    
    async def get_frames(
        self,
        user_id: UUID,
        start_time: datetime,
        end_time: datetime,
        app_filter: Optional[str] = None,
        activity_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0
    ) -> dict:
        """
        获取时间范围内的帧列表
        返回: {"frames": List[TimelineFrame], "total": int}
        """
        # 获取事件
        events = await self.event_repo.find_by_time_range(
            user_id=user_id,
            start=start_time,
            end=end_time,
            limit=limit,
            offset=offset
        )
        
        # 获取总数
        total = await self.event_repo.count_by_time_range(
            user_id=user_id,
            start=start_time,
            end=end_time
        )
        
        # 应用过滤器
        if app_filter:
            events = [e for e in events if e.app_name and app_filter.lower() in e.app_name.lower()]
        
        if activity_type:
            events = [e for e in events if e.activity_type == activity_type]
        
        # 转换为响应格式
        frames = []
        for event in events:
            # 构建上下文信息
            context = self._build_context(event)
            
            frames.append(TimelineFrame(
                id=str(event.id),
                time=event.timestamp,
                img_url=fix_minio_url(event.screenshot_url) or "",
                thumbnail_url=fix_minio_url(event.thumbnail_url),
                context=context,
                activity_type=event.activity_type
            ))
        
        return {
            "frames": frames,
            "total": total
        }
    
    async def get_daily_summary(
        self,
        user_id: UUID,
        date: datetime
    ) -> dict:
        """
        获取某一天的活动摘要
        用于首页展示
        """
        # 获取当天开始和结束时间
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        # 获取所有事件
        events = await self.event_repo.find_by_time_range(
            user_id=user_id,
            start=start_of_day,
            end=end_of_day,
            limit=10000  # 获取全部
        )
        
        if not events:
            return {
                "total_events": 0,
                "total_captures": 0,
                "active_hours": 0.0,
                "top_apps": [],
                "app_distribution": {},
                "activity_distribution": {},
                "key_frames": [],
                "time_range": None
            }
        
        # 统计应用分布
        app_counts = {}
        activity_counts = {}
        
        for event in events:
            if event.app_name:
                app_counts[event.app_name] = app_counts.get(event.app_name, 0) + 1
            if event.activity_type:
                activity_counts[event.activity_type] = activity_counts.get(event.activity_type, 0) + 1
        
        # 计算活跃小时数 (假设平均截图间隔为 5 秒)
        AVERAGE_INTERVAL_SECONDS = 5
        active_seconds = len(events) * AVERAGE_INTERVAL_SECONDS
        active_hours = round(active_seconds / 3600, 2)
        
        # 计算 top_apps (带时长，按使用时长排序)
        top_apps = [
            {
                "app": app_name,
                "duration": count * AVERAGE_INTERVAL_SECONDS  # 秒为单位
            }
            for app_name, count in sorted(
                app_counts.items(), 
                key=lambda x: x[1], 
                reverse=True
            )
        ]
        
        # 选择关键帧（每小时选一帧）
        key_frames = self._select_key_frames(events, interval_minutes=60)
        
        return {
            "total_events": len(events),
            "total_captures": len(events),  # Desktop 端兼容字段
            "active_hours": active_hours,
            "top_apps": top_apps,
            "app_distribution": app_counts,
            "activity_distribution": activity_counts,
            "key_frames": [
                TimelineFrame(
                    id=str(e.id),
                    time=e.timestamp,
                    img_url=fix_minio_url(e.screenshot_url) or "",
                    thumbnail_url=fix_minio_url(e.thumbnail_url),
                    context=self._build_context(e),
                    activity_type=e.activity_type
                ) for e in key_frames
            ],
            "time_range": {
                "start": events[0].timestamp if events else None,
                "end": events[-1].timestamp if events else None
            }
        }
    
    # 活动类型中文映射
    _ACTIVITY_TYPE_MAP = {
        "coding": "编写代码",
        "browsing": "浏览网页",
        "chatting": "进行沟通",
        "meeting": "参加会议",
        "reading": "阅读文档",
        "writing": "撰写文档",
        "designing": "设计工作",
        "gaming": "游戏娱乐",
        "video": "观看视频",
        "music": "听音乐",
        "email": "处理邮件",
        "file_management": "管理文件",
        "terminal": "使用终端",
        "unknown": "进行操作",
    }
    
    def _build_context(self, event: Event) -> str:
        """
        构建事件上下文描述
        生成 20-50 字的自然语言描述
        """
        # 获取活动类型的中文描述
        activity = self._ACTIVITY_TYPE_MAP.get(
            event.activity_type.lower() if event.activity_type else "unknown",
            "进行操作"
        )
        
        # 处理应用名称
        app_name = event.app_name or "应用程序"
        
        # 处理窗口标题，提取有意义的部分
        title_part = ""
        if event.window_title:
            # 清理标题，移除常见的分隔符后缀
            title = event.window_title.strip()
            # 截取合适长度（优先保留标题前半部分）
            if len(title) > 40:
                title = title[:40] + "..."
            title_part = title
        
        # 根据不同场景组合描述
        if event.activity_type and event.activity_type.lower() == "coding":
            if title_part:
                return f"在 {app_name} 中{activity}，正在编辑 '{title_part}'"
            return f"在 {app_name} 中{activity}"
        
        elif event.activity_type and event.activity_type.lower() == "browsing":
            if title_part:
                return f"使用 {app_name} {activity}，查看 '{title_part}'"
            return f"使用 {app_name} {activity}"
        
        elif event.activity_type and event.activity_type.lower() in ("chatting", "meeting"):
            if title_part:
                return f"在 {app_name} 中{activity}，当前窗口为 '{title_part}'"
            return f"在 {app_name} 中{activity}"
        
        else:
            # 通用模板
            if title_part:
                return f"在 {app_name} 中{activity}，'{title_part}'"
            elif event.app_name:
                return f"在 {app_name} 中{activity}"
            else:
                return "未知活动"
    
    def _select_key_frames(
        self, 
        events: List[Event], 
        interval_minutes: int = 60
    ) -> List[Event]:
        """选择关键帧（每隔 interval_minutes 选一帧）"""
        if not events:
            return []
        
        key_frames = []
        last_selected_time = None
        
        for event in events:
            if last_selected_time is None:
                key_frames.append(event)
                last_selected_time = event.timestamp
            else:
                time_diff = (event.timestamp - last_selected_time).total_seconds() / 60
                if time_diff >= interval_minutes:
                    key_frames.append(event)
                    last_selected_time = event.timestamp
        
        return key_frames[:10]  # 最多返回 10 帧

