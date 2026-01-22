"""
用户 API 路由
"""
from fastapi import APIRouter, Depends
from uuid import UUID

from app.core.deps import DBSession, CurrentUserId
from app.domain.schemas import UserResponse, UserUpdate, UserSettings, PrivacySettings
from app.infrastructure.repositories import UserRepository

router = APIRouter(prefix="/users")


@router.get("/me", response_model=UserResponse)
async def get_current_user(
    user_id: CurrentUserId,
    db: DBSession
):
    """获取当前用户信息"""
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(UUID(user_id))
    return UserResponse.model_validate(user)


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    data: UserUpdate,
    user_id: CurrentUserId,
    db: DBSession
):
    """更新当前用户信息"""
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(UUID(user_id))
    
    if data.nickname is not None:
        user.nickname = data.nickname
    if data.avatar_url is not None:
        user.avatar_url = data.avatar_url
    if data.timezone is not None:
        user.timezone = data.timezone
    if data.report_time_hour is not None:
        user.report_time_hour = data.report_time_hour
    if data.privacy_settings is not None:
        user.privacy_settings = data.privacy_settings
    
    user = await user_repo.update(user)
    return UserResponse.model_validate(user)


@router.get("/me/settings")
async def get_user_settings(
    user_id: CurrentUserId,
    db: DBSession
):
    """获取用户设置"""
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(UUID(user_id))
    
    return {
        "timezone": user.timezone,
        "report_time_hour": user.report_time_hour,
        "privacy": user.privacy_settings or {
            "app_blacklist": [],
            "domain_blacklist": [],
            "auto_blur_sensitive": True
        },
        "subscription_tier": user.subscription_tier
    }


@router.put("/me/settings/privacy")
async def update_privacy_settings(
    data: PrivacySettings,
    user_id: CurrentUserId,
    db: DBSession
):
    """更新隐私设置"""
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(UUID(user_id))
    
    user.privacy_settings = {
        "app_blacklist": data.app_blacklist,
        "domain_blacklist": data.domain_blacklist,
        "auto_blur_sensitive": data.auto_blur_sensitive
    }
    
    await user_repo.update(user)
    
    return {"message": "Privacy settings updated"}

