"""
OTP 验证码仓储实现
"""
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select, delete, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import OTPCode
from app.interfaces.repositories import IOTPRepository


class OTPRepository(IOTPRepository):
    """OTP 仓储实现"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, otp: OTPCode) -> OTPCode:
        self.session.add(otp)
        await self.session.flush()
        await self.session.refresh(otp)
        return otp
    
    async def get_valid_code(
        self, 
        email: str, 
        code: str, 
        purpose: str
    ) -> Optional[OTPCode]:
        now = datetime.now(timezone.utc)
        
        result = await self.session.execute(
            select(OTPCode)
            .where(OTPCode.email == email.lower())
            .where(OTPCode.code == code)
            .where(OTPCode.purpose == purpose)
            .where(OTPCode.is_used == False)
            .where(OTPCode.expires_at > now)
            .order_by(OTPCode.created_at.desc())
            .limit(1)
        )
        return result.scalar_one_or_none()
    
    async def mark_as_used(self, otp_id: UUID) -> bool:
        result = await self.session.execute(
            update(OTPCode)
            .where(OTPCode.id == otp_id)
            .values(is_used=True)
        )
        return result.rowcount > 0
    
    async def delete_expired(self) -> int:
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            delete(OTPCode).where(OTPCode.expires_at < now)
        )
        return result.rowcount

