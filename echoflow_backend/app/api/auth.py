"""
认证 API 路由
"""
from fastapi import APIRouter, Depends, Header
from typing import Optional

from app.core.deps import DBSession
from app.domain.schemas import (
    UserCreate, UserLogin, UserLoginWithOTP,
    UserResponse, TokenResponse, RefreshTokenRequest,
    OTPRequest, OTPVerify, BaseResponse
)
from app.services import AuthService
from app.infrastructure.repositories import UserRepository, OTPRepository, DeviceRepository

router = APIRouter(prefix="/auth")


def get_auth_service(db: DBSession) -> AuthService:
    """获取认证服务实例"""
    return AuthService(
        user_repo=UserRepository(db),
        otp_repo=OTPRepository(db),
        device_repo=DeviceRepository(db)
    )


@router.post("/register", response_model=UserResponse)
async def register(
    data: UserCreate,
    auth_service: AuthService = Depends(get_auth_service)
):
    """用户注册"""
    user = await auth_service.register(
        email=data.email,
        password=data.password,
        nickname=data.nickname
    )
    
    # 发送验证邮件
    await auth_service.send_otp(data.email, "register")
    
    return user


@router.post("/login")
async def login(
    data: UserLogin,
    x_device_id: Optional[str] = Header(None),
    x_device_name: Optional[str] = Header(None),
    x_device_type: Optional[str] = Header(default="web"),
    auth_service: AuthService = Depends(get_auth_service)
):
    """
    用户登录
    如果是新设备，返回 requires_otp=true，需要进行 OTP 验证
    """
    result = await auth_service.login(
        email=data.email,
        password=data.password,
        device_id=x_device_id,
        device_name=x_device_name,
        device_type=x_device_type or "web"
    )
    
    if result["requires_otp"]:
        return {
            "requires_otp": True,
            "message": "New device detected. Please verify with OTP sent to your email."
        }
    
    return {
        "user": UserResponse.model_validate(result["user"]),
        "tokens": result["tokens"],
        "requires_otp": False
    }


@router.post("/login/verify")
async def login_with_otp(
    data: UserLoginWithOTP,
    x_device_type: Optional[str] = Header(default="web"),
    auth_service: AuthService = Depends(get_auth_service)
):
    """带 OTP 验证的登录"""
    result = await auth_service.login_with_otp(
        email=data.email,
        password=data.password,
        otp_code=data.otp_code,
        device_id=data.device_id,
        device_name=data.device_name,
        device_type=x_device_type or "web"
    )
    
    return {
        "user": UserResponse.model_validate(result["user"]),
        "tokens": result["tokens"]
    }


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    data: RefreshTokenRequest,
    auth_service: AuthService = Depends(get_auth_service)
):
    """刷新访问令牌"""
    tokens = await auth_service.refresh_token(data.refresh_token)
    return TokenResponse(**tokens)


@router.post("/otp/send", response_model=BaseResponse)
async def send_otp(
    data: OTPRequest,
    auth_service: AuthService = Depends(get_auth_service)
):
    """发送 OTP 验证码"""
    await auth_service.send_otp(data.email, data.purpose)
    return BaseResponse(message="OTP sent successfully")


@router.post("/otp/verify", response_model=BaseResponse)
async def verify_otp(
    data: OTPVerify,
    auth_service: AuthService = Depends(get_auth_service)
):
    """验证 OTP"""
    await auth_service.verify_otp(data.email, data.code, data.purpose)
    return BaseResponse(message="OTP verified successfully")


@router.post("/email/verify", response_model=UserResponse)
async def verify_email(
    data: OTPVerify,
    auth_service: AuthService = Depends(get_auth_service)
):
    """验证邮箱"""
    user = await auth_service.verify_email(data.email, data.code)
    return UserResponse.model_validate(user)


@router.post("/password/reset-request", response_model=BaseResponse)
async def request_password_reset(
    data: OTPRequest,
    auth_service: AuthService = Depends(get_auth_service)
):
    """请求重置密码"""
    await auth_service.send_otp(data.email, "reset_password")
    return BaseResponse(message="Password reset code sent")


@router.post("/password/reset", response_model=BaseResponse)
async def reset_password(
    email: str,
    code: str,
    new_password: str,
    auth_service: AuthService = Depends(get_auth_service)
):
    """重置密码"""
    await auth_service.reset_password(email, code, new_password)
    return BaseResponse(message="Password reset successfully")

