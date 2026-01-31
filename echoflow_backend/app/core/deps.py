"""
EchoFlow 依赖注入
FastAPI 依赖项定义
"""
from typing import Annotated, AsyncGenerator, Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import decode_token
from app.core.exceptions import UnauthorizedException
from app.infrastructure.database import async_session_maker

# 尝试导入 Redis
try:
    from redis import Redis as RedisClient
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False
    RedisClient = None  # type: ignore

# HTTP Bearer 认证
security = HTTPBearer(auto_error=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """获取数据库会话"""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def get_current_user_id(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)]
) -> str:
    """获取当前用户 ID"""
    if not credentials:
        raise UnauthorizedException("Missing authentication token")
    
    payload = decode_token(credentials.credentials)
    if not payload:
        raise UnauthorizedException("Invalid or expired token")
    
    if payload.get("type") != "access":
        raise UnauthorizedException("Invalid token type")
    
    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedException("Invalid token payload")
    
    return user_id


async def get_current_user_id_optional(
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(security)]
) -> Optional[str]:
    """获取当前用户 ID（可选）"""
    if not credentials:
        return None
    
    payload = decode_token(credentials.credentials)
    if not payload or payload.get("type") != "access":
        return None
    
    return payload.get("sub")


# 类型别名，方便使用
DBSession = Annotated[AsyncSession, Depends(get_db)]
CurrentUserId = Annotated[str, Depends(get_current_user_id)]
CurrentUserIdOptional = Annotated[Optional[str], Depends(get_current_user_id_optional)]


def get_redis() -> Optional[RedisClient]:
    """获取 Redis 客户端（可选）"""
    if not REDIS_AVAILABLE:
        return None
    
    try:
        import redis
        redis_url = getattr(settings, 'REDIS_URL', 'redis://localhost:6379/0')
        client = redis.from_url(redis_url, decode_responses=True)
        return client
    except Exception as e:
        from app.core.exceptions import AppException
        raise AppException(
            message="Failed to connect to Redis",
            detail=str(e),
            status_code=500
        )

