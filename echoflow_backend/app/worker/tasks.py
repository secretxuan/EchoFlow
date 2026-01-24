"""
Celery 异步任务定义
"""
import asyncio
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from celery import shared_task

from app.worker.celery_app import celery_app
from app.infrastructure.database import get_async_session_context
from app.infrastructure.repositories import EventRepository, ReportRepository, UserRepository, OTPRepository
from app.infrastructure.llm import LLMProviderFactory
from app.core.exceptions import LLMProviderException
from app.infrastructure.storage import MinIOStorage
from app.agents import DailyReportGenerator


def run_async(coro):
    """运行异步函数的辅助函数 - 每次创建新的事件循环"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()
        asyncio.set_event_loop(None)


@celery_app.task(bind=True, name="app.worker.tasks.process_embedding")
def process_embedding(self, event_id: str):
    """
    处理事件的向量嵌入
    在上传截图后异步生成 embedding
    优先使用 AI 生成的摘要，因为它更有语义价值
    """
    async def _process():
        async with get_async_session_context() as session:
            event_repo = EventRepository(session)
            llm_factory = LLMProviderFactory()
            
            # 获取事件
            event = await event_repo.get_by_id(UUID(event_id))
            if not event:
                return {"status": "error", "message": "Event not found"}
            
            # 如果已有 embedding，跳过
            if event.embedding:
                return {"status": "skipped", "message": "Embedding already exists"}
            
            # 构建文本用于 embedding
            # 优先使用 ocr_summary（AI 生成的活动描述），因为它更有语义价值
            text_parts = []
            
            # 添加时间上下文
            if event.timestamp:
                weekday = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"][event.timestamp.weekday()]
                text_parts.append(f"时间: {event.timestamp.strftime('%Y-%m-%d %H:%M')} {weekday}")
            
            if event.app_name:
                text_parts.append(f"应用: {event.app_name}")
            
            if event.window_title:
                text_parts.append(f"窗口: {event.window_title}")
            
            if event.activity_type:
                text_parts.append(f"活动类型: {event.activity_type}")
            
            # 优先使用 AI 摘要
            if event.ocr_summary:
                text_parts.append(f"活动描述: {event.ocr_summary}")
            
            # 如果有 OCR 原文，添加关键内容
            if event.ocr_text:
                # 提取 OCR 文本（如果 ocr_text 包含 AI 描述，跳过描述部分）
                ocr_content = event.ocr_text
                if "--- OCR 原文 ---" in ocr_content:
                    ocr_content = ocr_content.split("--- OCR 原文 ---")[-1].strip()
                
                # 限制长度
                if len(ocr_content) > 1500:
                    ocr_content = ocr_content[:1500] + "..."
                
                if ocr_content:
                    text_parts.append(f"屏幕内容: {ocr_content}")
            
            if not text_parts:
                return {"status": "skipped", "message": "No text content"}
            
            text = "\n".join(text_parts)
            
            # 生成 embedding
            embedding_provider = llm_factory.get_embedding_provider()
            try:
                result = await embedding_provider.generate_embedding(text)
            except LLMProviderException as e:
                return {"status": "error", "message": str(e)}
            
            # 更新事件
            await event_repo.update_embedding(event.id, result.embedding)
            await session.commit()
            
            return {"status": "success", "event_id": event_id}
    
    return run_async(_process())


@celery_app.task(bind=True, name="app.worker.tasks.generate_daily_report")
def generate_daily_report(
    self, 
    user_id: str, 
    report_date: Optional[str] = None,
    regenerate: bool = False
):
    """
    为单个用户生成日报
    """
    async def _generate():
        async with get_async_session_context() as session:
            event_repo = EventRepository(session)
            report_repo = ReportRepository(session)
            llm_factory = LLMProviderFactory()
            
            generator = DailyReportGenerator(
                event_repo=event_repo,
                report_repo=report_repo,
                llm_factory=llm_factory
            )
            
            # 解析日期
            if report_date:
                date = datetime.fromisoformat(report_date)
            else:
                date = datetime.now(timezone.utc)
            
            # 生成报告
            report = await generator.generate_report(
                user_id=UUID(user_id),
                report_date=date,
                regenerate=regenerate
            )
            
            await session.commit()
            
            return {
                "status": "success",
                "report_id": str(report.id),
                "user_id": user_id
            }
    
    return run_async(_generate())


@celery_app.task(name="app.worker.tasks.generate_all_daily_reports")
def generate_all_daily_reports():
    """
    为所有活跃用户生成日报
    定时任务调用
    """
    async def _generate_all():
        async with get_async_session_context() as session:
            from sqlalchemy import select
            from app.domain.models import User
            
            # 获取所有活跃用户
            result = await session.execute(
                select(User).where(User.is_active == True)
            )
            users = result.scalars().all()
            
            # 为每个用户创建生成任务
            for user in users:
                generate_daily_report.delay(str(user.id))
            
            return {"status": "success", "users_count": len(users)}
    
    return run_async(_generate_all())


@celery_app.task(name="app.worker.tasks.cleanup_expired_otp")
def cleanup_expired_otp():
    """
    清理过期的 OTP 验证码
    """
    async def _cleanup():
        async with get_async_session_context() as session:
            otp_repo = OTPRepository(session)
            deleted_count = await otp_repo.delete_expired()
            await session.commit()
            
            return {"status": "success", "deleted_count": deleted_count}
    
    return run_async(_cleanup())


@celery_app.task(bind=True, name="app.worker.tasks.batch_process_embeddings")
def batch_process_embeddings(self, event_ids: list):
    """
    批量处理 embedding
    """
    results = []
    for event_id in event_ids:
        try:
            result = process_embedding(event_id)
            results.append(result)
        except Exception as e:
            results.append({"status": "error", "event_id": event_id, "message": str(e)})
    
    return {
        "status": "completed",
        "total": len(event_ids),
        "results": results
    }

