"""
EchoFlow 领域模型 - SQLAlchemy ORM 模型
"""
import uuid
from datetime import datetime
from typing import Optional, List

from sqlalchemy import String, Text, Integer, Boolean, Float, ForeignKey, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from pgvector.sqlalchemy import Vector

from app.infrastructure.database import Base
from app.core.config import settings

# 从配置读取 embedding 维度
EMBEDDING_DIM = settings.EMBEDDING_DIMENSION


class User(Base):
    """用户模型"""
    __tablename__ = "users"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    nickname: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    # 订阅状态
    subscription_tier: Mapped[str] = mapped_column(
        String(20), 
        default="free",  # free / pro
        nullable=False
    )
    subscription_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    
    # 设置
    timezone: Mapped[str] = mapped_column(String(50), default="Asia/Shanghai")
    report_time_hour: Mapped[int] = mapped_column(Integer, default=20)  # 日报生成时间
    privacy_settings: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)  # 隐私黑名单等
    
    # 2FA
    is_2fa_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    otp_secret: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    # 状态
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    
    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow, 
        onupdate=datetime.utcnow
    )
    
    # 关系
    events: Mapped[List["Event"]] = relationship("Event", back_populates="user", lazy="dynamic")
    reports: Mapped[List["DailyReport"]] = relationship("DailyReport", back_populates="user", lazy="dynamic")


class Event(Base):
    """
    事件/帧记录模型
    存储屏幕截图的元数据和向量嵌入
    """
    __tablename__ = "events"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # 时间戳
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        nullable=False, 
        index=True
    )
    
    # 应用信息
    app_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    app_bundle_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    window_title: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    # OCR 文本
    ocr_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ocr_summary: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)  # 前 200 字符摘要
    
    # 截图存储
    screenshot_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    thumbnail_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    
    # 图片指纹 (用于去重)
    p_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    
    # 隐私级别: 0=公开, 1=私密, 2=敏感(已脱敏)
    privacy_level: Mapped[int] = mapped_column(Integer, default=0)
    
    # 活动分类 (AI 推断)
    activity_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # coding, meeting, browsing, etc.
    
    # 向量嵌入 (维度从配置读取，默认 768)
    embedding: Mapped[Optional[List[float]]] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)
    
    # 元数据
    event_metadata: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow
    )
    
    # 关系
    user: Mapped["User"] = relationship("User", back_populates="events")
    
    # 索引
    __table_args__ = (
        Index("idx_events_user_timestamp", "user_id", "timestamp"),
        Index("idx_events_embedding_hnsw", "embedding", postgresql_using="hnsw", 
              postgresql_with={"m": 16, "ef_construction": 64},
              postgresql_ops={"embedding": "vector_cosine_ops"}),
    )


class DailyReport(Base):
    """每日报告模型"""
    __tablename__ = "daily_reports"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # 报告日期
    report_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    
    # 报告内容 (Markdown)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    
    # 结构化数据
    executive_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    key_achievements: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)
    time_distribution: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)  # 时间分布饼图数据
    productivity_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    focus_curve: Mapped[Optional[list]] = mapped_column(JSONB, nullable=True)  # 专注度曲线
    
    # 状态
    status: Mapped[str] = mapped_column(
        String(20), 
        default="draft"  # draft / published / deleted
    )
    
    # 分享设置
    is_shared: Mapped[bool] = mapped_column(Boolean, default=False)
    share_token: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, unique=True)
    
    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow, 
        onupdate=datetime.utcnow
    )
    
    # 关系
    user: Mapped["User"] = relationship("User", back_populates="reports")
    
    __table_args__ = (
        Index("idx_reports_user_date", "user_id", "report_date"),
    )


class OTPCode(Base):
    """OTP 验证码模型"""
    __tablename__ = "otp_codes"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(10), nullable=False)
    purpose: Mapped[str] = mapped_column(String(50), nullable=False)  # login / register / reset_password
    
    is_used: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow
    )


class ChatSession(Base):
    """聊天会话模型"""
    __tablename__ = "chat_sessions"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # 会话标题（自动生成或用户自定义）
    title: Mapped[str] = mapped_column(String(200), default="新对话")
    
    # 会话状态
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    
    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow, 
        onupdate=datetime.utcnow
    )
    
    # 关系
    messages: Mapped[List["ChatMessage"]] = relationship(
        "ChatMessage", 
        back_populates="session", 
        lazy="dynamic",
        cascade="all, delete-orphan"
    )
    
    __table_args__ = (
        Index("idx_chat_sessions_user_updated", "user_id", "updated_at"),
    )


class ChatMessage(Base):
    """聊天消息模型"""
    __tablename__ = "chat_messages"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("chat_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    # 消息类型: user / assistant / system
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    
    # 消息内容
    content: Mapped[str] = mapped_column(Text, nullable=False)
    
    # 额外数据（思考步骤、相关事件ID等）
    extra_data: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    
    # 时间戳
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=datetime.utcnow
    )
    
    # 关系
    session: Mapped["ChatSession"] = relationship("ChatSession", back_populates="messages")
    
    __table_args__ = (
        Index("idx_chat_messages_session_created", "session_id", "created_at"),
    )


class UserDevice(Base):
    """用户设备模型 (用于新设备登录检测)"""
    __tablename__ = "user_devices"
    
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        primary_key=True, 
        default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), 
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    
    device_id: Mapped[str] = mapped_column(String(100), nullable=False)
    device_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    device_type: Mapped[str] = mapped_column(String(50), nullable=False)  # desktop / mobile / web
    os_info: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    
    is_trusted: Mapped[bool] = mapped_column(Boolean, default=False)
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    
    __table_args__ = (
        Index("idx_user_devices_user_device", "user_id", "device_id", unique=True),
    )

