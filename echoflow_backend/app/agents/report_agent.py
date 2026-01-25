"""
AI 日报生成 Agent
使用 Map-Reduce 策略处理大量数据
"""
import asyncio
import json
from datetime import datetime, timedelta
from typing import List, Optional, AsyncGenerator, Dict, Any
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
    
    async def generate_report_stream(
        self,
        user_id: UUID,
        report_date: datetime,
        regenerate: bool = False
    ) -> AsyncGenerator[Dict[str, Any], None]:
        """
        流式生成每日报告
        Yields SSE 格式的消息：
        - {"type": "stage", "stage": "loading", "message": "...", "progress": 0.1}
        - {"type": "stage", "stage": "analyzing", "message": "...", "progress": 0.3}
        - {"type": "stage", "stage": "summarizing", "message": "...", "progress": 0.6}
        - {"type": "stage", "stage": "finalizing", "message": "...", "progress": 0.8}
        - {"type": "report", "content": "..."}
        - {"type": "done", "report_id": "..."}
        - {"type": "error", "message": "..."}
        """
        try:
            # 阶段 1: 检查现有报告
            yield {
                "type": "stage",
                "stage": "loading",
                "message": "正在检查现有日报...",
                "progress": 0.05
            }
            
            existing = await self.report_repo.get_by_date(user_id, report_date)
            if existing and not regenerate:
                # 已存在报告且不强制重新生成,直接返回
                yield {
                    "type": "report",
                    "content": existing.content
                }
                yield {
                    "type": "done",
                    "report_id": str(existing.id),
                    "report": {
                        "id": str(existing.id),
                        "executive_summary": existing.executive_summary,
                        "productivity_score": existing.productivity_score
                    }
                }
                return
            
            # 阶段 2: 加载数据
            yield {
                "type": "stage",
                "stage": "loading",
                "message": "正在加载今日活动数据...",
                "progress": 0.1
            }
            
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
                empty_report = await self._create_empty_report(user_id, report_date)
                # 🔥 关键修复: 立即提交事务
                await self.report_repo.session.commit()
                yield {
                    "type": "report",
                    "content": empty_report.content
                }
                yield {
                    "type": "done",
                    "report_id": str(empty_report.id),
                    "report": {
                        "id": str(empty_report.id),
                        "executive_summary": empty_report.executive_summary,
                        "productivity_score": None
                    }
                }
                return
            
            yield {
                "type": "stage",
                "stage": "loading",
                "message": f"已加载 {len(events)} 条活动记录",
                "progress": 0.15
            }
            
            # 获取 LLM provider
            llm = self.llm_factory.get_provider()
            
            # 阶段 3: 按小时分块并分析
            chunks = self._chunk_events_by_hour(events)
            valid_chunks = [c for c in chunks if c]
            total_chunks = len(valid_chunks)
            
            yield {
                "type": "stage",
                "stage": "analyzing",
                "message": f"开始分析 {total_chunks} 个时段的数据...",
                "progress": 0.2
            }
            
            # Map 阶段 - 逐个处理并报告进度
            chunk_summaries = []
            for i, chunk in enumerate(valid_chunks):
                time_range = f"{chunk[0].timestamp.strftime('%H:%M')} - {chunk[-1].timestamp.strftime('%H:%M')}"
                yield {
                    "type": "stage",
                    "stage": "analyzing",
                    "message": f"正在分析 {time_range} 时段数据... ({i+1}/{total_chunks})",
                    "progress": 0.2 + (0.4 * (i + 1) / total_chunks)
                }
                
                summary = await self._map_summarize_chunk(chunk, llm)
                if summary:
                    chunk_summaries.append(summary)
            
            if not chunk_summaries:
                yield {
                    "type": "error",
                    "message": "分析数据失败，未能生成有效摘要"
                }
                return
            
            # 阶段 4: 生成最终报告
            yield {
                "type": "stage",
                "stage": "summarizing",
                "message": "正在汇总各时段摘要...",
                "progress": 0.65
            }
            
            yield {
                "type": "stage",
                "stage": "finalizing",
                "message": "正在生成最终日报...",
                "progress": 0.75
            }
            
            final_report = await self._reduce_generate_final(chunk_summaries, llm)
            
            yield {
                "type": "stage",
                "stage": "finalizing",
                "message": "正在解析报告结构...",
                "progress": 0.9
            }
            
            # 解析结构化数据
            structured_data = await self._parse_report_structure(final_report, llm)
            
            # 保存报告
            yield {
                "type": "stage",
                "stage": "finalizing",
                "message": "正在保存日报...",
                "progress": 0.95
            }
            
            if existing:
                existing.content = final_report
                existing.executive_summary = structured_data.get("executive_summary")
                existing.key_achievements = structured_data.get("key_achievements")
                existing.time_distribution = structured_data.get("time_distribution")
                existing.productivity_score = structured_data.get("productivity_score")
                existing.focus_curve = structured_data.get("focus_curve")
                existing.status = "draft"
                saved_report = await self.report_repo.update(existing)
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
                saved_report = await self.report_repo.create(report)
            
            # 🔥 关键修复: 立即提交事务,确保report_id可查询
            await self.report_repo.session.commit()
            
            # 返回完整报告
            yield {
                "type": "report",
                "content": final_report
            }
            
            yield {
                "type": "done",
                "report_id": str(saved_report.id),
                "report": {
                    "id": str(saved_report.id),
                    "executive_summary": structured_data.get("executive_summary"),
                    "productivity_score": structured_data.get("productivity_score"),
                    "key_achievements": structured_data.get("key_achievements"),
                    "time_distribution": structured_data.get("time_distribution")
                }
            }
            
        except Exception as e:
            yield {
                "type": "error",
                "message": f"生成日报时发生错误: {str(e)}"
            }
    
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
        增强容错性，确保返回符合数据库 schema 的数据
        """
        messages = [
            LLMMessage(
                role="system",
                content="""从 Markdown 日报中提取结构化数据，返回 JSON 格式。
只返回 JSON，不要其他内容。

🔥 关键要求：
1. executive_summary 必须是纯字符串，不能是对象！
2. key_achievements 必须是字符串数组，不能是对象数组！
3. productivity_score 必须是 0-100 之间的单个数字，不能是对象！
4. time_distribution 的值必须是数字，不能是字符串！"""
            ),
            LLMMessage(
                role="user",
                content=f"""从以下日报中提取信息：

{report_content}

返回 JSON 格式（严格遵守类型）：
{{
    "executive_summary": "今日工作总结的一段文字描述",
    "key_achievements": ["成就1描述", "成就2描述"],
    "time_distribution": {{"编程": 40, "会议": 30, "浏览": 20}},
    "productivity_score": 85
}}

再次强调：
- executive_summary 是字符串，不是 {{"project":"xxx", "focus":"xxx"}}
- key_achievements 是 ["文本1", "文本2"]，不是 [{{"task":"xxx"}}]
- productivity_score 是数字 85，不是 {{"overall":85}}"""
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
            
            parsed = json.loads(content.strip())
            
            # 数据清洗和验证
            result = self._validate_and_clean_structure(parsed, report_content)
            return result
            
        except Exception as e:
            print(f"[ReportAgent] Failed to parse structure: {e}")
            # 解析失败，返回空结构
            return {
                "executive_summary": report_content[:200] if report_content else "",
                "key_achievements": [],
                "time_distribution": {},
                "productivity_score": None
            }
    
    def _validate_and_clean_structure(self, parsed: dict, report_content: str) -> dict:
        """
        验证和清洗解析的结构化数据，确保类型正确
        """
        result = {}
        
        # 1. executive_summary: 必须是字符串
        summary = parsed.get("executive_summary")
        if isinstance(summary, str):
            result["executive_summary"] = summary[:500]  # 限制长度
        elif isinstance(summary, dict):
            # 🔥 LLM可能返回dict结构,提取关键信息转为字符串
            summary_parts = []
            for key, value in summary.items():
                if isinstance(value, (str, int, float)):
                    summary_parts.append(f"{key}: {value}")
                elif isinstance(value, list):
                    summary_parts.append(f"{key}: {', '.join(map(str, value[:3]))}")
            result["executive_summary"] = "; ".join(summary_parts[:5])[:500]
        else:
            # 从报告内容提取第一段
            lines = report_content.split('\n') if report_content else []
            # 跳过标题和空行,找第一段实际内容
            for line in lines:
                line = line.strip()
                if line and not line.startswith('#') and len(line) > 20:
                    result["executive_summary"] = line[:500]
                    break
            else:
                result["executive_summary"] = report_content[:200] if report_content else ""
        
        # 2. key_achievements: 必须是字符串列表
        achievements = parsed.get("key_achievements", [])
        if isinstance(achievements, list):
            cleaned_achievements = []
            for item in achievements:
                if isinstance(item, str):
                    cleaned_achievements.append(item[:200])
                elif isinstance(item, dict):
                    # 🔥 如果是dict,提取title/name/task等字段
                    text = item.get('title') or item.get('name') or item.get('task') or str(item)
                    cleaned_achievements.append(str(text)[:200])
                elif item:
                    cleaned_achievements.append(str(item)[:200])
            result["key_achievements"] = cleaned_achievements[:10]  # 最多 10 项
        else:
            result["key_achievements"] = []
        
        # 3. time_distribution: 必须是 dict[str, number]
        time_dist = parsed.get("time_distribution", {})
        if isinstance(time_dist, dict):
            cleaned_dist = {}
            for key, value in time_dist.items():
                try:
                    # 确保值是数字
                    if isinstance(value, (int, float)):
                        cleaned_dist[str(key)] = float(value)
                    elif isinstance(value, str):
                        cleaned_dist[str(key)] = float(value)
                except (ValueError, TypeError):
                    pass
            result["time_distribution"] = cleaned_dist
        else:
            result["time_distribution"] = {}
        
        # 4. productivity_score: 必须是 float 或 None
        score = parsed.get("productivity_score")
        if isinstance(score, dict):
            # 如果是 dict，尝试提取数值字段
            # 常见情况：{"overall": 85, "attention_focus": 90, ...}
            if "overall" in score:
                score = score["overall"]
            elif "score" in score:
                score = score["score"]
            elif "total" in score:
                score = score["total"]
            else:
                # 取第一个数值
                for v in score.values():
                    if isinstance(v, (int, float)):
                        score = v
                        break
                else:
                    score = None
        
        try:
            if isinstance(score, (int, float)):
                # 确保在 0-100 范围内
                result["productivity_score"] = max(0.0, min(100.0, float(score)))
            elif isinstance(score, str):
                result["productivity_score"] = max(0.0, min(100.0, float(score)))
            else:
                result["productivity_score"] = None
        except (ValueError, TypeError):
            result["productivity_score"] = None
        
        return result
    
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

