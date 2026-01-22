"""
EchoFlow 自定义异常类
"""
from typing import Any, Optional


class AppException(Exception):
    """应用基础异常类"""
    
    def __init__(
        self,
        message: str = "An error occurred",
        status_code: int = 500,
        detail: Optional[Any] = None
    ):
        self.message = message
        self.status_code = status_code
        self.detail = detail
        super().__init__(self.message)


class NotFoundException(AppException):
    """资源未找到异常"""
    
    def __init__(self, resource: str = "Resource", resource_id: Optional[str] = None):
        message = f"{resource} not found"
        if resource_id:
            message = f"{resource} with id '{resource_id}' not found"
        super().__init__(message=message, status_code=404)


class UnauthorizedException(AppException):
    """未授权异常"""
    
    def __init__(self, message: str = "Unauthorized"):
        super().__init__(message=message, status_code=401)


class ForbiddenException(AppException):
    """禁止访问异常"""
    
    def __init__(self, message: str = "Forbidden"):
        super().__init__(message=message, status_code=403)


class BadRequestException(AppException):
    """请求参数错误异常"""
    
    def __init__(self, message: str = "Bad request", detail: Optional[Any] = None):
        super().__init__(message=message, status_code=400, detail=detail)


class ConflictException(AppException):
    """资源冲突异常"""
    
    def __init__(self, message: str = "Resource conflict"):
        super().__init__(message=message, status_code=409)


class LLMProviderException(AppException):
    """LLM 提供商异常"""
    
    def __init__(self, provider: str, message: str = "LLM provider error"):
        super().__init__(
            message=f"[{provider}] {message}",
            status_code=503,
            detail={"provider": provider}
        )


class StorageException(AppException):
    """存储服务异常"""
    
    def __init__(self, message: str = "Storage error"):
        super().__init__(message=message, status_code=503)

