"""
日报服务
处理日报 CRUD 操作
"""
from datetime import datetime
from typing import List, Optional
from uuid import UUID
import secrets

from app.core.exceptions import NotFoundException, ForbiddenException
from app.domain.models import DailyReport
from app.domain.schemas import ReportUpdate
from app.infrastructure.repositories import ReportRepository


class ReportService:
    """日报服务"""
    
    def __init__(self, report_repo: ReportRepository):
        self.report_repo = report_repo
    
    async def get_report(self, report_id: UUID, user_id: UUID) -> DailyReport:
        """获取日报"""
        report = await self.report_repo.get_by_id(report_id)
        if not report:
            raise NotFoundException("Report", str(report_id))
        
        if report.user_id != user_id:
            raise ForbiddenException("You don't have permission to access this report")
        
        return report
    
    async def get_report_by_date(self, user_id: UUID, date: datetime) -> Optional[DailyReport]:
        """获取某天的日报"""
        return await self.report_repo.get_by_date(user_id, date)
    
    async def get_shared_report(self, share_token: str) -> DailyReport:
        """通过分享链接获取日报"""
        report = await self.report_repo.get_by_share_token(share_token)
        if not report:
            raise NotFoundException("Report")
        
        return report
    
    async def list_reports(
        self,
        user_id: UUID,
        limit: int = 30,
        offset: int = 0
    ) -> dict:
        """获取日报列表"""
        reports = await self.report_repo.find_by_user(user_id, limit, offset)
        return {
            "items": reports,
            "total": len(reports)  # TODO: 实现精确计数
        }
    
    async def update_report(
        self,
        report_id: UUID,
        user_id: UUID,
        update_data: ReportUpdate
    ) -> DailyReport:
        """更新日报"""
        report = await self.get_report(report_id, user_id)
        
        # 更新字段
        if update_data.content is not None:
            report.content = update_data.content
        if update_data.executive_summary is not None:
            report.executive_summary = update_data.executive_summary
        if update_data.key_achievements is not None:
            report.key_achievements = update_data.key_achievements
        if update_data.status is not None:
            report.status = update_data.status
        
        return await self.report_repo.update(report)
    
    async def share_report(self, report_id: UUID, user_id: UUID) -> str:
        """分享日报，返回分享链接"""
        report = await self.get_report(report_id, user_id)
        
        # 生成分享令牌
        if not report.share_token:
            report.share_token = secrets.token_urlsafe(32)
        
        report.is_shared = True
        await self.report_repo.update(report)
        
        return report.share_token
    
    async def unshare_report(self, report_id: UUID, user_id: UUID) -> bool:
        """取消分享"""
        report = await self.get_report(report_id, user_id)
        report.is_shared = False
        await self.report_repo.update(report)
        return True
    
    async def delete_report(self, report_id: UUID, user_id: UUID) -> bool:
        """删除日报（软删除）"""
        report = await self.get_report(report_id, user_id)
        report.status = "deleted"
        await self.report_repo.update(report)
        return True

