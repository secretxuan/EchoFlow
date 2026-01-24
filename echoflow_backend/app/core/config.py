"""
EchoFlow 配置管理
支持通过环境变量自定义 LLM 提供商和其他配置

自定义 base_url 使用说明：
- 配置 LLM_BASE_URL 后，系统会自动使用 OpenAI 兼容模式
- 适用于：vLLM, ollama, text-generation-webui, 企业代理服务等
- LLM_PROVIDER 在使用自定义 base_url 时主要用于日志标识
"""
from typing import Literal, Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """应用配置类，从环境变量读取配置"""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # ===== 应用配置 =====
    APP_NAME: str = "EchoFlow"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = Field(default="change-this-secret-key-in-production")
    
    # ===== API 配置 =====
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # ===== 数据库配置 =====
    DATABASE_URL: str = "postgresql+asyncpg://echo:flowpass@localhost:5432/echoflow"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    
    # ===== Redis 配置 =====
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # ===== MinIO/S3 配置 =====
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "echoflow"
    MINIO_SECURE: bool = False
    MINIO_PUBLIC_URL: str = ""  # 外部访问 URL，如 http://localhost:9000，留空则使用 MINIO_ENDPOINT
    
    # ===== LLM 配置 (支持自定义 base_url) =====
    # provider 可选: gemini / openai / claude / 或任意名字(用于日志)
    # 当配置了 LLM_BASE_URL 时，系统自动使用 OpenAI 兼容模式
    LLM_PROVIDER: str = "gemini"  # 改为 str 以支持任意 provider 名
    LLM_API_KEY: str = ""
    LLM_MODEL: str = ""  # 必填（自定义服务）或留空（官方API用默认）
    LLM_BASE_URL: Optional[str] = None  # 自定义 API 端点，如 http://your-server/v1
    LLM_TEMPERATURE: float = 0.7
    LLM_MAX_TOKENS: int = 32000  # 现代模型支持大上下文
    LLM_TIMEOUT: float = 180.0  # 请求超时（秒）
    LLM_CONNECT_TIMEOUT: float = 30.0  # 连接超时（秒）
    
    # ===== Embedding 配置 =====
    # 与 LLM 类似，配置 EMBEDDING_BASE_URL 后自动使用 OpenAI 兼容模式
    EMBEDDING_PROVIDER: str = "gemini"  # 改为 str
    EMBEDDING_API_KEY: str = ""  # 留空则使用 LLM_API_KEY
    EMBEDDING_MODEL: str = ""  # 自定义服务必填
    EMBEDDING_BASE_URL: Optional[str] = None  # 留空则使用 LLM_BASE_URL
    EMBEDDING_DIMENSION: int = 768  # 向量维度，需与模型匹配

    # ===== 去重配置 =====
    PHASH_DISTANCE_THRESHOLD: int = 8  # pHash 汉明距离阈值，越小越严格
    PHASH_LOOKBACK_MINUTES: int = 10  # 在近多少分钟内查重
    MAX_RECENT_EVENTS_FOR_DEDUP: int = 200  # 查重时最多检索的最近事件数
    
    # ===== JWT 配置 =====
    JWT_SECRET_KEY: str = Field(default="jwt-secret-change-in-production")
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # ===== 日报配置 =====
    REPORT_GENERATION_HOUR: int = 20  # 默认每晚 20:00 生成日报
    REPORT_TIMEZONE: str = "Asia/Shanghai"
    
    @property
    def effective_llm_model(self) -> str:
        """获取实际使用的 LLM 模型名称"""
        if self.LLM_MODEL:
            return self.LLM_MODEL
        # 默认模型
        defaults = {
            "gemini": "gemini-2.0-flash",
            "openai": "gpt-4o-mini",
            "claude": "claude-3-5-sonnet-20241022"
        }
        return defaults.get(self.LLM_PROVIDER, "gemini-2.0-flash")
    
    @property
    def effective_embedding_model(self) -> str:
        """获取实际使用的 Embedding 模型名称"""
        if self.EMBEDDING_MODEL:
            return self.EMBEDDING_MODEL
        defaults = {
            "gemini": "text-embedding-004",
            "openai": "text-embedding-3-small"
        }
        return defaults.get(self.EMBEDDING_PROVIDER, "text-embedding-004")
    
    @property
    def effective_embedding_api_key(self) -> str:
        """获取 Embedding API Key"""
        return self.EMBEDDING_API_KEY or self.LLM_API_KEY
    
    @property
    def effective_embedding_base_url(self) -> Optional[str]:
        """获取 Embedding Base URL（留空则使用 LLM_BASE_URL）"""
        return self.EMBEDDING_BASE_URL or self.LLM_BASE_URL


settings = Settings()

