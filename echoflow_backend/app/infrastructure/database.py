"""
数据库连接和会话管理
"""
from contextlib import asynccontextmanager
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import MetaData

from app.core.config import settings

# 自定义命名约定
convention = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s"
}

metadata = MetaData(naming_convention=convention)


class Base(DeclarativeBase):
    """SQLAlchemy 声明式基类"""
    metadata = metadata


def create_engine_for_context():
    """为每个上下文创建独立的引擎（用于 Celery worker）"""
    return create_async_engine(
        settings.DATABASE_URL,
        pool_size=5,
        max_overflow=10,
        echo=settings.DEBUG,
        pool_pre_ping=True,
        pool_recycle=300
    )


# 创建异步引擎（主应用使用）
engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=settings.DATABASE_POOL_SIZE,
    max_overflow=settings.DATABASE_MAX_OVERFLOW,
    echo=settings.DEBUG,
    pool_pre_ping=True
)

# 异步会话工厂
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False
)


@asynccontextmanager
async def get_async_session_context():
    """
    获取异步会话上下文（用于 Celery worker）
    每次调用创建新的引擎和会话，避免跨事件循环问题
    """
    local_engine = create_engine_for_context()
    local_session_maker = async_sessionmaker(
        local_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False
    )
    
    async with local_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()
    
    await local_engine.dispose()


async def init_db():
    """初始化数据库（创建表）"""
    async with engine.begin() as conn:
        # 导入所有模型以确保它们被注册
        from app.domain import models  # noqa
        await conn.run_sync(Base.metadata.create_all)


async def get_async_session() -> AsyncSession:
    """获取异步会话"""
    async with async_session_maker() as session:
        yield session

