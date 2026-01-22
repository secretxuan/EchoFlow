"""
Celery 异步任务定义
"""
import asyncio
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from celery import shared_task

from app.worker.celery_app import celery_app
from app.infrastructure.database import async_session_maker
from app.infrastructure.repositories import EventRepository, ReportRepository, UserRepository, OTPRepository
from app.infrastructure.llm import LLMProviderFactory
from app.infrastructure.storage import MinIOStorage
from app.agents import DailyReportGenerator


def run_async(coro):
    """运行异步函数的辅助函数"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, name="app.worker.tasks.process_embedding")
def process_embedding(self, event_id: str):
    """
    处理事件的向量嵌入
    在上传截图后异步生成 embedding
    """
    async def _process():
        async with async_session_maker() as session:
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
            text_parts = []
            if event.app_name:
                text_parts.append(f"Application: {event.app_name}")
            if event.window_title:
                text_parts.append(f"Window: {event.window_title}")
            if event.ocr_text:
                # 限制长度
                ocr = event.ocr_text[:2000] if len(event.ocr_text) > 2000 else event.ocr_text
                text_parts.append(f"Content: {ocr}")
            
            if not text_parts:
                return {"status": "skipped", "message": "No text content"}
            
            text = "\n".join(text_parts)
            
            # 生成 embedding
            embedding_provider = llm_factory.get_embedding_provider()
            result = await embedding_provider.generate_embedding(text)
            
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
        async with async_session_maker() as session:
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
        async with async_session_maker() as session:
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
        async with async_session_maker() as session:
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

