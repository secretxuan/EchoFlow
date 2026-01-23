"""
EchoFlow API Schemas (Pydantic)
用于请求/响应数据验证和序列化
"""
from datetime import datetime
from typing import Optional, List, Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, ConfigDict


# ===== 基础响应 =====

class BaseResponse(BaseModel):
    """基础响应模型"""
    success: bool = True
    message: str = "Success"


class ErrorResponse(BaseModel):
    """错误响应模型"""
    error: bool = True
    message: str
    detail: Optional[Any] = None


# ===== 用户相关 =====

class UserCreate(BaseModel):
    """用户注册请求"""
    email: EmailStr
    password: str = Field(min_length=6, max_length=100)
    nickname: Optional[str] = Field(None, max_length=100)


class UserLogin(BaseModel):
    """用户登录请求"""
    email: EmailStr
    password: str


class UserLoginWithOTP(BaseModel):
    """带 OTP 的登录请求"""
    email: EmailStr
    password: str
    otp_code: str = Field(min_length=6, max_length=6)
    device_id: Optional[str] = None
    device_name: Optional[str] = None


class UserResponse(BaseModel):
    """用户信息响应"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    email: str
    nickname: Optional[str]
    avatar_url: Optional[str]
    subscription_tier: str
    subscription_expires_at: Optional[datetime]
    timezone: str
    report_time_hour: int
    is_2fa_enabled: bool
    is_verified: bool
    created_at: datetime


class UserUpdate(BaseModel):
    """用户信息更新"""
    nickname: Optional[str] = Field(None, max_length=100)
    avatar_url: Optional[str] = None
    timezone: Optional[str] = None
    report_time_hour: Optional[int] = Field(None, ge=0, le=23)
    privacy_settings: Optional[dict] = None


class TokenResponse(BaseModel):
    """令牌响应"""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshTokenRequest(BaseModel):
    """刷新令牌请求"""
    refresh_token: str


# ===== OTP 相关 =====

class OTPRequest(BaseModel):
    """请求 OTP 验证码"""
    email: EmailStr
    purpose: str = "login"  # login / register / reset_password


class OTPVerify(BaseModel):
    """验证 OTP"""
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)
    purpose: str


# ===== 事件/帧相关 =====

class EventCreate(BaseModel):
    """创建事件/上传帧"""
    timestamp: datetime
    app_name: Optional[str] = None
    app_bundle_id: Optional[str] = None
    window_title: Optional[str] = None
    ocr_text: Optional[str] = None
    is_sensitive: bool = False
    event_metadata: Optional[dict] = None


class EventResponse(BaseModel):
    """事件响应"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    timestamp: datetime
    app_name: Optional[str]
    window_title: Optional[str]
    ocr_summary: Optional[str]
    screenshot_url: Optional[str]
    thumbnail_url: Optional[str]
    activity_type: Optional[str]
    privacy_level: int
    created_at: datetime


class EventListResponse(BaseModel):
    """事件列表响应"""
    total: int
    items: List[EventResponse]


class FrameUploadResponse(BaseModel):
    """帧上传响应"""
    file_id: UUID
    screenshot_url: str
    thumbnail_url: Optional[str] = None


# ===== 时间轴相关 =====

class TimelineQuery(BaseModel):
    """时间轴查询参数"""
    start_time: datetime
    end_time: datetime
    app_filter: Optional[str] = None
    activity_type: Optional[str] = None


class TimelineFrame(BaseModel):
    """时间轴帧"""
    id: Optional[str] = None
    time: datetime
    img_url: str
    thumbnail_url: Optional[str]
    context: Optional[str]
    activity_type: Optional[str]


class TimelineResponse(BaseModel):
    """时间轴响应"""
    frames: List[TimelineFrame]
    total: int


# ===== 日报相关 =====

class ReportResponse(BaseModel):
    """日报响应"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    report_date: datetime
    content: str
    executive_summary: Optional[str]
    key_achievements: Optional[List[str]]
    time_distribution: Optional[dict]
    productivity_score: Optional[float]
    focus_curve: Optional[List[dict]]
    status: str
    is_shared: bool
    share_token: Optional[str]
    created_at: datetime
    updated_at: datetime


class ReportListResponse(BaseModel):
    """日报列表响应"""
    total: int
    items: List[ReportResponse]


class ReportUpdate(BaseModel):
    """日报更新"""
    content: Optional[str] = None
    executive_summary: Optional[str] = None
    key_achievements: Optional[List[str]] = None
    status: Optional[str] = None


class ReportGenerateRequest(BaseModel):
    """生成日报请求"""
    date: Optional[datetime] = None  # 默认今天
    regenerate: bool = False


# ===== 搜索相关 =====

class SearchQuery(BaseModel):
    """搜索查询"""
    query: str = Field(min_length=1, max_length=500)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    top_k: int = Field(default=10, ge=1, le=50)


class SearchResult(BaseModel):
    """搜索结果项"""
    event: EventResponse
    score: float
    highlight: Optional[str] = None


class SearchResponse(BaseModel):
    """搜索响应"""
    query: str
    results: List[SearchResult]
    answer: Optional[str] = None  # AI 生成的回答
    total: int


# ===== AI 问答相关 =====

class AskQuestion(BaseModel):
    """AI 问答请求"""
    question: str = Field(min_length=1, max_length=1000)
    session_id: Optional[UUID] = None  # 会话ID，不传则创建新会话
    context_event_id: Optional[UUID] = None  # 可选：关于特定帧的问题


class AskResponse(BaseModel):
    """AI 问答响应"""
    question: str
    answer: str
    related_events: List[EventResponse]
    session_id: UUID
    confidence: Optional[float] = None


# ===== 聊天会话相关 =====

class ChatMessageResponse(BaseModel):
    """聊天消息响应"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    role: str
    content: str
    extra_data: Optional[dict] = None
    created_at: datetime


class ChatSessionResponse(BaseModel):
    """聊天会话响应"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    title: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    message_count: Optional[int] = None


class ChatSessionDetail(BaseModel):
    """聊天会话详情（包含消息）"""
    model_config = ConfigDict(from_attributes=True)
    
    id: UUID
    title: str
    is_active: bool
    created_at: datetime
    updated_at: datetime
    messages: List[ChatMessageResponse]


class ChatSessionListResponse(BaseModel):
    """会话列表响应"""
    total: int
    items: List[ChatSessionResponse]


class UpdateSessionTitle(BaseModel):
    """更新会话标题"""
    title: str = Field(min_length=1, max_length=200)


# ===== 设置相关 =====

class PrivacySettings(BaseModel):
    """隐私设置"""
    app_blacklist: List[str] = []  # 应用黑名单
    domain_blacklist: List[str] = []  # 网站域名黑名单
    auto_blur_sensitive: bool = True  # 自动模糊敏感信息


class LLMSettings(BaseModel):
    """LLM 设置（用户自定义）"""
    provider: str = "gemini"  # gemini / openai / claude
    api_key: str
    model: Optional[str] = None
    base_url: Optional[str] = None


class UserSettings(BaseModel):
    """用户完整设置"""
    privacy: Optional[PrivacySettings] = None
    llm: Optional[LLMSettings] = None
    report_time_hour: Optional[int] = Field(None, ge=0, le=23)
    timezone: Optional[str] = None

