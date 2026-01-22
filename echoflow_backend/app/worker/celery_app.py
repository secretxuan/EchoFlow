"""
Celery 应用配置
"""
from celery import Celery
from celery.schedules import crontab

from app.core.config import settings

# 创建 Celery 应用
celery_app = Celery(
    "echoflow",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.worker.tasks"
    ]
)

# Celery 配置
celery_app.conf.update(
    # 任务序列化
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    
    # 时区
    timezone=settings.REPORT_TIMEZONE,
    enable_utc=True,
    
    # 任务配置
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 分钟超时
    
    # 结果配置
    result_expires=3600,  # 结果保留 1 小时
    
    # Worker 配置
    worker_prefetch_multiplier=1,
    worker_concurrency=2,
    
    # 定时任务
    beat_schedule={
        # 每天生成日报
        "generate-daily-reports": {
            "task": "app.worker.tasks.generate_all_daily_reports",
            "schedule": crontab(hour=settings.REPORT_GENERATION_HOUR, minute=0),
        },
        # 清理过期 OTP
        "cleanup-expired-otp": {
            "task": "app.worker.tasks.cleanup_expired_otp",
            "schedule": crontab(hour=3, minute=0),  # 每天凌晨 3 点
        },
    }
)

