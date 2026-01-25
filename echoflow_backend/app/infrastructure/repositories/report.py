"""
日报仓储实现
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import DailyReport
from app.interfaces.repositories import IReportRepository


class ReportRepository(IReportRepository):
    """日报仓储实现"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, report: DailyReport) -> DailyReport:
        self.session.add(report)
        await self.session.flush()
        await self.session.refresh(report)
        return report
    
    async def get_by_id(self, report_id: UUID) -> Optional[DailyReport]:
        result = await self.session.execute(
            select(DailyReport)
            .where(DailyReport.id == report_id)
            .where(DailyReport.status != "deleted")
        )
        return result.scalar_one_or_none()
    
    async def get_by_date(self, user_id: UUID, date: datetime) -> Optional[DailyReport]:
        # 获取当天的日报（只比较日期部分，排除已删除的）
        start_of_day = date.replace(hour=0, minute=0, second=0, microsecond=0)
        end_of_day = date.replace(hour=23, minute=59, second=59, microsecond=999999)
        
        result = await self.session.execute(
            select(DailyReport)
            .where(DailyReport.user_id == user_id)
            .where(DailyReport.report_date >= start_of_day)
            .where(DailyReport.report_date <= end_of_day)
            .where(DailyReport.status != "deleted")
            .order_by(DailyReport.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
    
    async def get_by_share_token(self, share_token: str) -> Optional[DailyReport]:
        result = await self.session.execute(
            select(DailyReport)
            .where(DailyReport.share_token == share_token)
            .where(DailyReport.is_shared == True)
        )
        return result.scalar_one_or_none()
    
    async def find_by_user(
        self,
        user_id: UUID,
        limit: int = 30,
        offset: int = 0
    ) -> List[DailyReport]:
        result = await self.session.execute(
            select(DailyReport)
            .where(DailyReport.user_id == user_id)
            .where(DailyReport.status != "deleted")
            .order_by(DailyReport.report_date.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())
    
    async def update(self, report: DailyReport) -> DailyReport:
        await self.session.merge(report)
        await self.session.flush()
        return report
    
    async def delete(self, report_id: UUID) -> bool:
        result = await self.session.execute(
            delete(DailyReport).where(DailyReport.id == report_id)
        )
        return result.rowcount > 0

