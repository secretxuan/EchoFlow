"""
文件存储抽象接口定义
"""
from abc import ABC, abstractmethod
from typing import Optional, BinaryIO


class IFileStorage(ABC):
    """文件存储接口"""
    
    @abstractmethod
    async def upload(
        self, 
        file_data: bytes | BinaryIO, 
        path: str,
        content_type: Optional[str] = None
    ) -> str:
        """
        上传文件
        返回: 文件访问 URL
        """
        pass
    
    @abstractmethod
    async def upload_with_thumbnail(
        self,
        file_data: bytes,
        path: str,
        thumbnail_path: str,
        content_type: Optional[str] = None,
        thumbnail_size: tuple[int, int] = (200, 200)
    ) -> tuple[str, str]:
        """
        上传文件并生成缩略图
        返回: (原图 URL, 缩略图 URL)
        """
        pass
    
    @abstractmethod
    async def download(self, path: str) -> Optional[bytes]:
        """
        下载文件
        返回: 文件二进制数据
        """
        pass
    
    @abstractmethod
    async def delete(self, path: str) -> bool:
        """删除文件"""
        pass
    
    @abstractmethod
    async def exists(self, path: str) -> bool:
        """检查文件是否存在"""
        pass
    
    @abstractmethod
    def get_url(self, path: str) -> str:
        """获取文件访问 URL"""
        pass
    
    @abstractmethod
    async def get_presigned_url(
        self, 
        path: str, 
        expires_in: int = 3600
    ) -> str:
        """
        获取预签名 URL（用于临时访问）
        expires_in: 过期时间（秒）
        """
        pass

