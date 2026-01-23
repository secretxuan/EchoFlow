"""
AI 日报生成 Agent
使用 Map-Reduce 策略处理大量数据
"""
import asyncio
from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from app.domain.models import Event, DailyReport
from app.infrastructure.repositories import EventRepository, ReportRepository
from app.infrastructure.llm import LLMProviderFactory
from app.interfaces.llm import LLMMessage, ILLMProvider


class DailyReportGenerator:
    """
    每日报告生成器
    使用 Map-Reduce 策略处理长上下文
    """
    
    def __init__(
        self,
        event_repo: EventRepository,
        report_repo: ReportRepository,
        llm_factory: LLMProviderFactory
    ):
        self.event_repo = event_repo
        self.report_repo = report_repo
        self.llm_factory = llm_factory
    
    async def generate_report(
        self,
        user_id: UUID,
        report_date: datetime,
        regenerate: bool = False
    ) -> DailyReport:
        """
        生成每日报告
        如果已存在且不重新生成，则返回现有报告
        """
        # 检查是否已存在报告
        existing = await self.report_repo.get_by_date(user_id, report_date)
        if existing and not regenerate:
            return existing
        
        # 获取当天的所有事件
        start_of_day = report_date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = report_date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        events = await self.event_repo.find_by_time_range(
            user_id=user_id,
            start=start_of_day,
            end=end_of_day,
            limit=10000
        )
        
        if not events:
            # 没有数据，生成空报告
            return await self._create_empty_report(user_id, report_date)
        
        # 获取 LLM provider
        llm = self.llm_factory.get_provider()
        
        # 执行 Map-Reduce 工作流
        final_report = await self.execute_workflow(events, llm)
        
        # 解析结构化数据
        structured_data = await self._parse_report_structure(final_report, llm)
        
        # 创建或更新报告
        if existing:
            existing.content = final_report
            existing.executive_summary = structured_data.get("executive_summary")
            existing.key_achievements = structured_data.get("key_achievements")
            existing.time_distribution = structured_data.get("time_distribution")
            existing.productivity_score = structured_data.get("productivity_score")
            existing.focus_curve = structured_data.get("focus_curve")
            existing.status = "draft"
            return await self.report_repo.update(existing)
        else:
            report = DailyReport(
                user_id=user_id,
                report_date=report_date,
                content=final_report,
                executive_summary=structured_data.get("executive_summary"),
                key_achievements=structured_data.get("key_achievements"),
                time_distribution=structured_data.get("time_distribution"),
                productivity_score=structured_data.get("productivity_score"),
                focus_curve=structured_data.get("focus_curve"),
                status="draft"
            )
            return await self.report_repo.create(report)
    
    async def execute_workflow(
        self,
        all_events: List[Event],
        llm: ILLMProvider
    ) -> str:
        """
        执行 Map-Reduce 工作流
        1. 将事件按小时分块
        2. Map: 并行处理每个块，生成小摘要
        3. Reduce: 聚合所有摘要，生成最终报告
        """
        # 1. 按小时分块
        chunks = self._chunk_events_by_hour(all_events)
        
        # 2. Map 阶段 - 并行处理每个块
        chunk_summaries = await asyncio.gather(*[
            self._map_summarize_chunk(chunk, llm)
            for chunk in chunks
            if chunk  # 跳过空块
        ])
        
        # 过滤空结果
        chunk_summaries = [s for s in chunk_summaries if s]
        
        if not chunk_summaries:
            return "今天没有有效的活动记录。"
        
        # 3. Reduce 阶段 - 生成最终报告
        final_report = await self._reduce_generate_final(chunk_summaries, llm)
        
        return final_report
    
    async def _map_summarize_chunk(
        self,
        events: List[Event],
        llm: ILLMProvider
    ) -> str:
        """
        Map 阶段：处理 1 小时内的数据
        提取关键活动、应用使用情况
        """
        if not events:
            return ""
        
        # 构建上下文
        time_range = f"{events[0].timestamp.strftime('%H:%M')} - {events[-1].timestamp.strftime('%H:%M')}"
        
        context_lines = []
        for e in events:
            line = f"[{e.timestamp.strftime('%H:%M')}]"
            if e.app_name:
                line += f" {e.app_name}"
            if e.window_title:
                title = e.window_title[:100] + "..." if len(e.window_title) > 100 else e.window_title
                line += f" - {title}"
            if e.ocr_text:
                ocr = e.ocr_text[:150] + "..." if len(e.ocr_text) > 150 else e.ocr_text
                line += f" | 内容: {ocr}"
            context_lines.append(line)
        
        context_text = "\n".join(context_lines)
        
        messages = [
            LLMMessage(
                role="system",
                content="""你是一个数据分析师，负责分析用户的屏幕活动数据。
请分析提供的时间段数据，提取以下信息：
1. 主要活动/任务
2. 使用的应用程序
3. 工作/娱乐的判断
4. 关键成果（如果有）
简洁输出，使用中文。"""
            ),
            LLMMessage(
                role="user",
                content=f"""分析以下 {time_range} 时间段的活动数据：

{context_text}

请提供简洁的摘要（100-200字）。"""
            )
        ]
        
        response = await llm.generate_text(messages, max_tokens=2000)
        return f"【{time_range}】\n{response.content}"
    
    async def _reduce_generate_final(
        self,
        summaries: List[str],
        llm: ILLMProvider
    ) -> str:
        """
        Reduce 阶段：生成最终日报
        """
        combined_context = "\n\n---\n\n".join(summaries)
        
        messages = [
            LLMMessage(
                role="system",
                content="""你是 EchoFlow 的高级执行助理，负责为用户生成精美的每日工作报告。

请基于各时段的摘要，生成一份结构化的 Markdown 日报，包含：

# 📊 今日总结
（3-5句话概括今天的主要活动和成果）

## 🎯 关键成就
（列出 3-5 个具体的完成事项或成果）

## ⏱️ 时间分布
（分析各类活动占用的时间，如：编程、会议、浏览、休息等）

## 💡 效率洞察
（分析专注度变化，指出高效时段和可能的干扰）

## 📝 明日建议
（基于今日情况，给出1-2条建议）

---
报告要专业、有洞察力，但语言要亲切。使用中文。"""
            ),
            LLMMessage(
                role="user",
                content=f"""以下是今日各时段的活动摘要：

{combined_context}

请生成完整的每日报告。"""
            )
        ]
        
        response = await llm.generate_text(messages, max_tokens=8000)
        return response.content
    
    async def _parse_report_structure(
        self,
        report_content: str,
        llm: ILLMProvider
    ) -> dict:
        """
        解析报告内容，提取结构化数据
        """
        messages = [
            LLMMessage(
                role="system",
                content="""从 Markdown 日报中提取结构化数据，返回 JSON 格式。
只返回 JSON，不要其他内容。"""
            ),
            LLMMessage(
                role="user",
                content=f"""从以下日报中提取信息：

{report_content}

返回 JSON 格式：
{{
    "executive_summary": "今日总结的第一段文字",
    "key_achievements": ["成就1", "成就2", ...],
    "time_distribution": {{"编程": 40, "会议": 30, "浏览": 20, "其他": 10}},
    "productivity_score": 85
}}"""
            )
        ]
        
        try:
            response = await llm.generate_text(messages, max_tokens=2000)
            import json
            # 尝试提取 JSON
            content = response.content
            # 处理可能的 markdown 代码块
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            return json.loads(content.strip())
        except Exception:
            # 解析失败，返回空结构
            return {
                "executive_summary": report_content[:200] if report_content else "",
                "key_achievements": [],
                "time_distribution": {},
                "productivity_score": None
            }
    
    def _chunk_events_by_hour(self, events: List[Event]) -> List[List[Event]]:
        """
        将事件按小时分块
        返回 24 个列表，每个列表包含该小时的事件
        """
        if not events:
            return []
        
        # 按小时分组
        hourly_chunks = {}
        for event in events:
            hour = event.timestamp.hour
            if hour not in hourly_chunks:
                hourly_chunks[hour] = []
            hourly_chunks[hour].append(event)
        
        # 按小时顺序返回
        result = []
        for hour in sorted(hourly_chunks.keys()):
            result.append(hourly_chunks[hour])
        
        return result
    
    async def _create_empty_report(
        self,
        user_id: UUID,
        report_date: datetime
    ) -> DailyReport:
        """创建空报告"""
        content = """# 📊 今日总结

今天没有记录到任何屏幕活动数据。

可能的原因：
- 您今天没有使用电脑
- 桌面客户端未运行
- 客户端处于隐私模式

---
*EchoFlow - 您的智能记忆助手*
"""
        report = DailyReport(
            user_id=user_id,
            report_date=report_date,
            content=content,
            executive_summary="今天没有记录到任何活动数据。",
            status="draft"
        )
        return await self.report_repo.create(report)

