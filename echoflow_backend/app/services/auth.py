"""
认证服务
处理用户注册、登录、OTP 验证等
"""
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from app.core.security import (
    hash_password, 
    verify_password, 
    create_access_token, 
    create_refresh_token,
    decode_token,
    generate_otp_code
)
from app.core.exceptions import (
    BadRequestException, 
    UnauthorizedException, 
    NotFoundException,
    ConflictException
)
from app.domain.models import User, OTPCode, UserDevice
from app.infrastructure.repositories import UserRepository, OTPRepository, DeviceRepository


class AuthService:
    """认证服务"""
    
    def __init__(
        self,
        user_repo: UserRepository,
        otp_repo: OTPRepository,
        device_repo: DeviceRepository
    ):
        self.user_repo = user_repo
        self.otp_repo = otp_repo
        self.device_repo = device_repo
    
    async def register(
        self,
        email: str,
        password: str,
        nickname: Optional[str] = None
    ) -> User:
        """用户注册"""
        # 检查邮箱是否已存在
        existing_user = await self.user_repo.get_by_email(email.lower())
        if existing_user:
            raise ConflictException("Email already registered")
        
        # 创建用户
        user = User(
            email=email.lower(),
            hashed_password=hash_password(password),
            nickname=nickname
        )
        
        return await self.user_repo.create(user)
    
    async def login(
        self,
        email: str,
        password: str,
        device_id: Optional[str] = None,
        device_name: Optional[str] = None,
        device_type: str = "web"
    ) -> dict:
        """
        用户登录
        返回: {"user": User, "tokens": TokenResponse, "requires_otp": bool}
        """
        # 查找用户
        user = await self.user_repo.get_by_email(email.lower())
        if not user:
            raise UnauthorizedException("Invalid email or password")
        
        # 验证密码
        if not verify_password(password, user.hashed_password):
            raise UnauthorizedException("Invalid email or password")
        
        # 检查用户状态
        if not user.is_active:
            raise UnauthorizedException("Account is disabled")
        
        # 检查是否需要 2FA
        requires_otp = False
        if device_id:
            device = await self.device_repo.get_by_user_and_device(user.id, device_id)
            if not device or not device.is_trusted:
                # 新设备，需要 OTP 验证
                requires_otp = True
                
                # 发送 OTP
                await self.send_otp(email, "login")
                
                return {
                    "user": user,
                    "tokens": None,
                    "requires_otp": True
                }
        
        # 生成令牌
        tokens = self._generate_tokens(user)
        
        # 更新设备信息
        if device_id:
            await self._update_device(user.id, device_id, device_name, device_type)
        
        return {
            "user": user,
            "tokens": tokens,
            "requires_otp": False
        }
    
    async def login_with_otp(
        self,
        email: str,
        password: str,
        otp_code: str,
        device_id: Optional[str] = None,
        device_name: Optional[str] = None,
        device_type: str = "web"
    ) -> dict:
        """带 OTP 验证的登录"""
        # 验证基本凭据
        user = await self.user_repo.get_by_email(email.lower())
        if not user:
            raise UnauthorizedException("Invalid email or password")
        
        if not verify_password(password, user.hashed_password):
            raise UnauthorizedException("Invalid email or password")
        
        # 验证 OTP
        await self.verify_otp(email, otp_code, "login")
        
        # 生成令牌
        tokens = self._generate_tokens(user)
        
        # 更新设备为受信任
        if device_id:
            device = await self._update_device(user.id, device_id, device_name, device_type)
            await self.device_repo.trust_device(device.id)
        
        return {
            "user": user,
            "tokens": tokens,
            "requires_otp": False
        }
    
    async def refresh_token(self, refresh_token: str) -> dict:
        """刷新访问令牌"""
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise UnauthorizedException("Invalid refresh token")
        
        user_id = payload.get("sub")
        user = await self.user_repo.get_by_id(UUID(user_id))
        if not user or not user.is_active:
            raise UnauthorizedException("User not found or disabled")
        
        return self._generate_tokens(user)
    
    async def send_otp(self, email: str, purpose: str) -> bool:
        """发送 OTP 验证码"""
        # 生成验证码
        code = generate_otp_code()
        
        # 保存 OTP
        otp = OTPCode(
            email=email.lower(),
            code=code,
            purpose=purpose,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10)
        )
        await self.otp_repo.create(otp)
        
        # TODO: 实际发送邮件
        # 这里应该调用邮件服务发送验证码
        print(f"[DEBUG] OTP Code for {email}: {code}")
        
        return True
    
    async def verify_otp(self, email: str, code: str, purpose: str) -> bool:
        """验证 OTP"""
        otp = await self.otp_repo.get_valid_code(email.lower(), code, purpose)
        if not otp:
            raise BadRequestException("Invalid or expired OTP code")
        
        # 标记为已使用
        await self.otp_repo.mark_as_used(otp.id)
        
        return True
    
    async def verify_email(self, email: str, code: str) -> User:
        """验证邮箱"""
        # 验证 OTP
        await self.verify_otp(email, code, "register")
        
        # 更新用户验证状态
        user = await self.user_repo.get_by_email(email.lower())
        if not user:
            raise NotFoundException("User", email)
        
        user.is_verified = True
        return await self.user_repo.update(user)
    
    async def reset_password(
        self, 
        email: str, 
        code: str, 
        new_password: str
    ) -> bool:
        """重置密码"""
        # 验证 OTP
        await self.verify_otp(email, code, "reset_password")
        
        # 更新密码
        user = await self.user_repo.get_by_email(email.lower())
        if not user:
            raise NotFoundException("User", email)
        
        user.hashed_password = hash_password(new_password)
        await self.user_repo.update(user)
        
        return True
    
    def _generate_tokens(self, user: User) -> dict:
        """生成访问令牌和刷新令牌"""
        access_token = create_access_token(
            subject=str(user.id),
            extra_data={"email": user.email}
        )
        refresh_token = create_refresh_token(subject=str(user.id))
        
        return {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": "bearer",
            "expires_in": 30 * 60  # 30 分钟
        }
    
    async def _update_device(
        self,
        user_id: UUID,
        device_id: str,
        device_name: Optional[str],
        device_type: str
    ) -> UserDevice:
        """更新设备信息"""
        device = UserDevice(
            user_id=user_id,
            device_id=device_id,
            device_name=device_name,
            device_type=device_type
        )
        return await self.device_repo.create_or_update(device)

