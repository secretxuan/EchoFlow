"""
用户设备仓储实现
"""
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID

from sqlalchemy import select, delete, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.dialects.postgresql import insert

from app.domain.models import UserDevice
from app.interfaces.repositories import IDeviceRepository


class DeviceRepository(IDeviceRepository):
    """设备仓储实现"""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create_or_update(self, device: UserDevice) -> UserDevice:
        """创建或更新设备（upsert）"""
        stmt = insert(UserDevice).values(
            id=device.id,
            user_id=device.user_id,
            device_id=device.device_id,
            device_name=device.device_name,
            device_type=device.device_type,
            os_info=device.os_info,
            is_trusted=device.is_trusted,
            last_used_at=datetime.now(timezone.utc)
        ).on_conflict_do_update(
            index_elements=['user_id', 'device_id'],
            set_={
                'device_name': device.device_name,
                'os_info': device.os_info,
                'last_used_at': datetime.now(timezone.utc)
            }
        )
        
        await self.session.execute(stmt)
        await self.session.flush()
        
        # 返回更新后的设备
        return await self.get_by_user_and_device(device.user_id, device.device_id)
    
    async def get_by_user_and_device(
        self, 
        user_id: UUID, 
        device_id: str
    ) -> Optional[UserDevice]:
        result = await self.session.execute(
            select(UserDevice)
            .where(UserDevice.user_id == user_id)
            .where(UserDevice.device_id == device_id)
        )
        return result.scalar_one_or_none()
    
    async def find_by_user(self, user_id: UUID) -> List[UserDevice]:
        result = await self.session.execute(
            select(UserDevice)
            .where(UserDevice.user_id == user_id)
            .order_by(UserDevice.last_used_at.desc())
        )
        return list(result.scalars().all())
    
    async def delete(self, device_id: UUID) -> bool:
        result = await self.session.execute(
            delete(UserDevice).where(UserDevice.id == device_id)
        )
        return result.rowcount > 0
    
    async def trust_device(self, device_id: UUID) -> bool:
        result = await self.session.execute(
            update(UserDevice)
            .where(UserDevice.id == device_id)
            .values(is_trusted=True)
        )
        return result.rowcount > 0

