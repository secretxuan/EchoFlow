"""
Search Tools - 搜索相关工具
"""
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone, timedelta

from ..base import BaseTool, ToolParameter, ToolResult, ParameterType


class SearchEventsTool(BaseTool):
    """
    搜索事件工具 - 根据查询条件搜索用户活动事件
    """
    
    def __init__(self, event_searcher=None):
        """
        Args:
            event_searcher: 事件搜索器实例 (需要有search方法)
        """
        self._searcher = event_searcher
    
    @property
    def name(self) -> str:
        return "search_events"
    
    @property
    def description(self) -> str:
        return "搜索用户的活动事件。可以按关键词、时间范围、应用名称等条件筛选。"
    
    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="query",
                description="搜索关键词，用于匹配事件标题、内容或应用名称",
                param_type=ParameterType.STRING,
                required=False,
                default=""
            ),
            ToolParameter(
                name="start_time",
                description="搜索开始时间，ISO格式 (如: 2024-01-01T00:00:00)",
                param_type=ParameterType.STRING,
                required=False
            ),
            ToolParameter(
                name="end_time",
                description="搜索结束时间，ISO格式",
                param_type=ParameterType.STRING,
                required=False
            ),
            ToolParameter(
                name="app_name",
                description="应用名称筛选",
                param_type=ParameterType.STRING,
                required=False
            ),
            ToolParameter(
                name="event_type",
                description="事件类型筛选 (如: window_focus, clipboard, file_access)",
                param_type=ParameterType.STRING,
                required=False
            ),
            ToolParameter(
                name="limit",
                description="返回结果数量限制",
                param_type=ParameterType.INTEGER,
                required=False,
                default=50
            )
        ]
    
    def set_searcher(self, searcher) -> None:
        """设置事件搜索器"""
        self._searcher = searcher
    
    async def execute(self, **kwargs) -> ToolResult:
        if not self._searcher:
            return ToolResult.fail("事件搜索器未配置")
        
        try:
            # 构建搜索参数
            search_params = {
                "query": kwargs.get("query", ""),
                "limit": kwargs.get("limit", 50)
            }
            
            # 处理时间参数
            if kwargs.get("start_time"):
                search_params["start_time"] = datetime.fromisoformat(
                    kwargs["start_time"].replace("Z", "+00:00")
                )
            
            if kwargs.get("end_time"):
                search_params["end_time"] = datetime.fromisoformat(
                    kwargs["end_time"].replace("Z", "+00:00")
                )
            
            # 可选过滤器
            if kwargs.get("app_name"):
                search_params["app_name"] = kwargs["app_name"]
            
            if kwargs.get("event_type"):
                search_params["event_type"] = kwargs["event_type"]
            
            # 执行搜索
            results = await self._searcher.search(**search_params)
            
            return ToolResult.ok({
                "count": len(results),
                "events": results
            })
            
        except Exception as e:
            return ToolResult.fail(f"搜索失败: {str(e)}")


class GetEventDetailTool(BaseTool):
    """
    获取事件详情工具
    """
    
    def __init__(self, event_repository=None):
        self._repository = event_repository
    
    @property
    def name(self) -> str:
        return "get_event_detail"
    
    @property
    def description(self) -> str:
        return "获取特定事件的详细信息"
    
    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="event_id",
                description="事件ID",
                param_type=ParameterType.STRING,
                required=True
            )
        ]
    
    def set_repository(self, repository) -> None:
        self._repository = repository
    
    async def execute(self, **kwargs) -> ToolResult:
        if not self._repository:
            return ToolResult.fail("事件存储库未配置")
        
        event_id = kwargs.get("event_id")
        if not event_id:
            return ToolResult.fail("缺少event_id参数")
        
        try:
            event = await self._repository.get(event_id)
            if event:
                return ToolResult.ok(event)
            else:
                return ToolResult.fail(f"未找到事件: {event_id}")
        except Exception as e:
            return ToolResult.fail(f"获取详情失败: {str(e)}")


class TimeRangeAnalysisTool(BaseTool):
    """
    时间范围分析工具 - 分析特定时间段内的活动统计
    """
    
    def __init__(self, event_searcher=None):
        self._searcher = event_searcher
    
    @property
    def name(self) -> str:
        return "analyze_time_range"
    
    @property
    def description(self) -> str:
        return "分析特定时间范围内的活动统计，包括应用使用时长、事件分布等"
    
    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="start_time",
                description="开始时间，ISO格式",
                param_type=ParameterType.STRING,
                required=True
            ),
            ToolParameter(
                name="end_time",
                description="结束时间，ISO格式",
                param_type=ParameterType.STRING,
                required=True
            ),
            ToolParameter(
                name="group_by",
                description="分组方式: hour/day/app/event_type",
                param_type=ParameterType.STRING,
                required=False,
                default="hour",
                enum=["hour", "day", "app", "event_type"]
            )
        ]
    
    def set_searcher(self, searcher) -> None:
        self._searcher = searcher
    
    async def execute(self, **kwargs) -> ToolResult:
        if not self._searcher:
            return ToolResult.fail("事件搜索器未配置")
        
        try:
            start_time = datetime.fromisoformat(
                kwargs["start_time"].replace("Z", "+00:00")
            )
            end_time = datetime.fromisoformat(
                kwargs["end_time"].replace("Z", "+00:00")
            )
            group_by = kwargs.get("group_by", "hour")
            
            # 获取时间范围内的所有事件
            events = await self._searcher.search(
                start_time=start_time,
                end_time=end_time,
                limit=1000  # 分析需要更多数据
            )
            
            # 统计分析
            stats = self._compute_stats(events, group_by)
            
            return ToolResult.ok({
                "time_range": {
                    "start": start_time.isoformat(),
                    "end": end_time.isoformat()
                },
                "total_events": len(events),
                "group_by": group_by,
                "statistics": stats
            })
            
        except Exception as e:
            return ToolResult.fail(f"分析失败: {str(e)}")
    
    def _compute_stats(self, events: List[Dict], group_by: str) -> Dict[str, Any]:
        """计算统计数据"""
        if not events:
            return {}
        
        stats = {}
        
        if group_by == "app":
            # 按应用分组
            for event in events:
                app = event.get("app_name", "unknown")
                if app not in stats:
                    stats[app] = {"count": 0, "duration": 0}
                stats[app]["count"] += 1
                stats[app]["duration"] += event.get("duration", 0)
                
        elif group_by == "event_type":
            # 按事件类型分组
            for event in events:
                etype = event.get("event_type", "unknown")
                if etype not in stats:
                    stats[etype] = {"count": 0}
                stats[etype]["count"] += 1
                
        elif group_by == "hour":
            # 按小时分组
            for event in events:
                ts = event.get("timestamp")
                if ts:
                    if isinstance(ts, str):
                        ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                    hour = ts.strftime("%Y-%m-%d %H:00")
                    if hour not in stats:
                        stats[hour] = {"count": 0}
                    stats[hour]["count"] += 1
                    
        elif group_by == "day":
            # 按天分组
            for event in events:
                ts = event.get("timestamp")
                if ts:
                    if isinstance(ts, str):
                        ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                    day = ts.strftime("%Y-%m-%d")
                    if day not in stats:
                        stats[day] = {"count": 0}
                    stats[day]["count"] += 1
        
        return stats


class SummarizeEventsTool(BaseTool):
    """
    事件摘要工具 - 使用LLM对事件列表进行摘要
    """
    
    def __init__(self, llm_caller=None):
        self._llm_caller = llm_caller
    
    @property
    def name(self) -> str:
        return "summarize_events"
    
    @property
    def description(self) -> str:
        return "对一组事件进行智能摘要，提取关键信息和模式"
    
    @property
    def parameters(self) -> List[ToolParameter]:
        return [
            ToolParameter(
                name="events",
                description="事件列表 (JSON数组)",
                param_type=ParameterType.ARRAY,
                required=True
            ),
            ToolParameter(
                name="focus",
                description="摘要重点: activity/productivity/timeline",
                param_type=ParameterType.STRING,
                required=False,
                default="activity",
                enum=["activity", "productivity", "timeline"]
            )
        ]
    
    def set_llm_caller(self, caller) -> None:
        self._llm_caller = caller
    
    async def execute(self, **kwargs) -> ToolResult:
        events = kwargs.get("events", [])
        if not events:
            return ToolResult.fail("没有事件可摘要")
        
        focus = kwargs.get("focus", "activity")
        
        # 如果没有LLM，使用简单摘要
        if not self._llm_caller:
            return ToolResult.ok(self._simple_summary(events, focus))
        
        try:
            # 使用LLM生成摘要
            summary = await self._llm_summary(events, focus)
            return ToolResult.ok(summary)
        except Exception as e:
            # 回退到简单摘要
            return ToolResult.ok(self._simple_summary(events, focus))
    
    def _simple_summary(self, events: List[Dict], focus: str) -> Dict[str, Any]:
        """简单摘要(无LLM)"""
        # 统计应用
        apps = {}
        for event in events:
            app = event.get("app_name", "unknown")
            apps[app] = apps.get(app, 0) + 1
        
        top_apps = sorted(apps.items(), key=lambda x: x[1], reverse=True)[:5]
        
        return {
            "event_count": len(events),
            "top_apps": dict(top_apps),
            "focus": focus
        }
    
    async def _llm_summary(self, events: List[Dict], focus: str) -> Dict[str, Any]:
        """使用LLM生成摘要"""
        # 准备事件描述
        event_desc = []
        for event in events[:50]:  # 限制数量
            desc = f"- {event.get('timestamp', '')}: {event.get('app_name', '')} - {event.get('title', '')}"
            event_desc.append(desc)
        
        prompt = f"""请对以下用户活动事件进行摘要，重点关注{focus}方面:

{chr(10).join(event_desc)}

请简洁总结:
"""
        
        messages = [
            {"role": "system", "content": "你是一个活动分析助手，擅长总结用户的工作活动。"},
            {"role": "user", "content": prompt}
        ]
        
        response = await self._llm_caller(messages=messages, max_tokens=500)
        
        content = response.get("content", "")
        if not content:
            choices = response.get("choices", [])
            if choices:
                content = choices[0].get("message", {}).get("content", "")
        
        return {
            "event_count": len(events),
            "summary": content,
            "focus": focus
        }
