"""
Repository 抽象接口定义
符合依赖倒置原则：业务层依赖接口，而不是具体实现
"""
from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Optional
from uuid import UUID

from app.domain.models import User, Event, DailyReport, OTPCode, UserDevice


class IUserRepository(ABC):
    """用户仓储接口"""
    
    @abstractmethod
    async def create(self, user: User) -> User:
        """创建用户"""
        pass
    
    @abstractmethod
    async def get_by_id(self, user_id: UUID) -> Optional[User]:
        """根据 ID 获取用户"""
        pass
    
    @abstractmethod
    async def get_by_email(self, email: str) -> Optional[User]:
        """根据邮箱获取用户"""
        pass
    
    @abstractmethod
    async def update(self, user: User) -> User:
        """更新用户"""
        pass
    
    @abstractmethod
    async def delete(self, user_id: UUID) -> bool:
        """删除用户"""
        pass


class IEventRepository(ABC):
    """事件/帧仓储接口"""
    
    @abstractmethod
    async def save(self, event: Event) -> Event:
        """保存事件"""
        pass
    
    @abstractmethod
    async def get_by_id(self, event_id: UUID) -> Optional[Event]:
        """根据 ID 获取事件"""
        pass
    
    @abstractmethod
    async def find_by_time_range(
        self, 
        user_id: UUID, 
        start: datetime, 
        end: datetime,
        limit: int = 100,
        offset: int = 0
    ) -> List[Event]:
        """按时间范围查询事件"""
        pass
    
    @abstractmethod
    async def count_by_time_range(
        self, 
        user_id: UUID, 
        start: datetime, 
        end: datetime
    ) -> int:
        """统计时间范围内的事件数量"""
        pass
    
    @abstractmethod
    async def vector_search(
        self, 
        user_id: UUID, 
        query_vector: List[float], 
        top_k: int = 10,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> List[tuple[Event, float]]:
        """
        向量相似度搜索
        返回: List[(Event, similarity_score)]
        """
        pass
    
    @abstractmethod
    async def update_embedding(self, event_id: UUID, embedding: List[float]) -> bool:
        """更新事件的向量嵌入"""
        pass
    
    @abstractmethod
    async def delete(self, event_id: UUID) -> bool:
        """删除事件"""
        pass
    
    @abstractmethod
    async def delete_by_time_range(
        self, 
        user_id: UUID, 
        start: datetime, 
        end: datetime
    ) -> int:
        """删除时间范围内的事件，返回删除数量"""
        pass
    
    @abstractmethod
    async def find_by_phash(self, user_id: UUID, p_hash: str) -> Optional[Event]:
        """根据图片指纹查找事件（用于去重）"""
        pass

    @abstractmethod
    async def find_similar_phash(
        self,
        user_id: UUID,
        p_hash: str,
        max_distance: int = 8,
        lookback_minutes: int = 10,
        limit: int = 200
    ) -> Optional[Event]:
        """按汉明距离查找相似的 pHash 事件，用于模糊去重"""
        pass


class IReportRepository(ABC):
    """日报仓储接口"""
    
    @abstractmethod
    async def create(self, report: DailyReport) -> DailyReport:
        """创建日报"""
        pass
    
    @abstractmethod
    async def get_by_id(self, report_id: UUID) -> Optional[DailyReport]:
        """根据 ID 获取日报"""
        pass
    
    @abstractmethod
    async def get_by_date(self, user_id: UUID, date: datetime) -> Optional[DailyReport]:
        """根据日期获取用户日报"""
        pass
    
    @abstractmethod
    async def get_by_share_token(self, share_token: str) -> Optional[DailyReport]:
        """根据分享令牌获取日报"""
        pass
    
    @abstractmethod
    async def find_by_user(
        self, 
        user_id: UUID, 
        limit: int = 30,
        offset: int = 0
    ) -> List[DailyReport]:
        """获取用户的日报列表"""
        pass
    
    @abstractmethod
    async def update(self, report: DailyReport) -> DailyReport:
        """更新日报"""
        pass
    
    @abstractmethod
    async def delete(self, report_id: UUID) -> bool:
        """删除日报"""
        pass


class IOTPRepository(ABC):
    """OTP 验证码仓储接口"""
    
    @abstractmethod
    async def create(self, otp: OTPCode) -> OTPCode:
        """创建 OTP"""
        pass
    
    @abstractmethod
    async def get_valid_code(self, email: str, code: str, purpose: str) -> Optional[OTPCode]:
        """获取有效的 OTP 验证码"""
        pass
    
    @abstractmethod
    async def mark_as_used(self, otp_id: UUID) -> bool:
        """标记 OTP 为已使用"""
        pass
    
    @abstractmethod
    async def delete_expired(self) -> int:
        """删除过期的 OTP，返回删除数量"""
        pass


class IDeviceRepository(ABC):
    """用户设备仓储接口"""
    
    @abstractmethod
    async def create_or_update(self, device: UserDevice) -> UserDevice:
        """创建或更新设备"""
        pass
    
    @abstractmethod
    async def get_by_user_and_device(self, user_id: UUID, device_id: str) -> Optional[UserDevice]:
        """获取用户的特定设备"""
        pass
    
    @abstractmethod
    async def find_by_user(self, user_id: UUID) -> List[UserDevice]:
        """获取用户的所有设备"""
        pass
    
    @abstractmethod
    async def delete(self, device_id: UUID) -> bool:
        """删除设备"""
        pass
    
    @abstractmethod
    async def trust_device(self, device_id: UUID) -> bool:
        """设置设备为受信任"""
        pass

