"""
MinIO 对象存储实现
兼容 S3 API
"""
from io import BytesIO
from typing import Optional, BinaryIO

from minio import Minio
from minio.error import S3Error
from PIL import Image

from app.core.config import settings
from app.core.exceptions import StorageException
from app.interfaces.storage import IFileStorage


class MinIOStorage(IFileStorage):
    """MinIO 存储实现"""
    
    def __init__(
        self,
        endpoint: Optional[str] = None,
        access_key: Optional[str] = None,
        secret_key: Optional[str] = None,
        bucket: Optional[str] = None,
        secure: Optional[bool] = None
    ):
        self.endpoint = endpoint or settings.MINIO_ENDPOINT
        self.access_key = access_key or settings.MINIO_ACCESS_KEY
        self.secret_key = secret_key or settings.MINIO_SECRET_KEY
        self.bucket = bucket or settings.MINIO_BUCKET
        self.secure = secure if secure is not None else settings.MINIO_SECURE
        
        # 创建 MinIO 客户端
        self.client = Minio(
            endpoint=self.endpoint,
            access_key=self.access_key,
            secret_key=self.secret_key,
            secure=self.secure
        )
        
        # 确保 bucket 存在
        self._ensure_bucket()
    
    def _ensure_bucket(self):
        """确保 bucket 存在"""
        try:
            if not self.client.bucket_exists(self.bucket):
                self.client.make_bucket(self.bucket)
        except S3Error as e:
            raise StorageException(f"Failed to create bucket: {e}")
    
    async def upload(
        self,
        file_data: bytes | BinaryIO,
        path: str,
        content_type: Optional[str] = None
    ) -> str:
        try:
            # 处理不同类型的输入
            if isinstance(file_data, bytes):
                data = BytesIO(file_data)
                length = len(file_data)
            else:
                data = file_data
                # 获取文件大小
                data.seek(0, 2)
                length = data.tell()
                data.seek(0)
            
            # 推断 content_type
            if not content_type:
                if path.endswith('.webp'):
                    content_type = 'image/webp'
                elif path.endswith('.png'):
                    content_type = 'image/png'
                elif path.endswith('.jpg') or path.endswith('.jpeg'):
                    content_type = 'image/jpeg'
                else:
                    content_type = 'application/octet-stream'
            
            # 上传文件
            self.client.put_object(
                bucket_name=self.bucket,
                object_name=path,
                data=data,
                length=length,
                content_type=content_type
            )
            
            return self.get_url(path)
            
        except S3Error as e:
            raise StorageException(f"Failed to upload file: {e}")
    
    async def upload_with_thumbnail(
        self,
        file_data: bytes,
        path: str,
        thumbnail_path: str,
        content_type: Optional[str] = None,
        thumbnail_size: tuple[int, int] = (200, 200)
    ) -> tuple[str, str]:
        try:
            # 上传原图
            original_url = await self.upload(file_data, path, content_type)
            
            # 生成缩略图
            img = Image.open(BytesIO(file_data))
            img.thumbnail(thumbnail_size, Image.Resampling.LANCZOS)
            
            # 保存缩略图到内存
            thumb_buffer = BytesIO()
            
            # 根据原图格式保存
            if img.mode == 'RGBA':
                img.save(thumb_buffer, format='WEBP', quality=80)
            else:
                img = img.convert('RGB')
                img.save(thumb_buffer, format='WEBP', quality=80)
            
            thumb_buffer.seek(0)
            thumb_data = thumb_buffer.getvalue()
            
            # 上传缩略图
            thumbnail_url = await self.upload(
                thumb_data, 
                thumbnail_path, 
                'image/webp'
            )
            
            return original_url, thumbnail_url
            
        except Exception as e:
            raise StorageException(f"Failed to upload with thumbnail: {e}")
    
    async def download(self, path: str) -> Optional[bytes]:
        try:
            response = self.client.get_object(self.bucket, path)
            data = response.read()
            response.close()
            response.release_conn()
            return data
        except S3Error as e:
            if e.code == 'NoSuchKey':
                return None
            raise StorageException(f"Failed to download file: {e}")
    
    async def delete(self, path: str) -> bool:
        try:
            self.client.remove_object(self.bucket, path)
            return True
        except S3Error as e:
            if e.code == 'NoSuchKey':
                return False
            raise StorageException(f"Failed to delete file: {e}")
    
    async def exists(self, path: str) -> bool:
        try:
            self.client.stat_object(self.bucket, path)
            return True
        except S3Error as e:
            if e.code == 'NoSuchKey':
                return False
            raise StorageException(f"Failed to check file existence: {e}")
    
    def get_url(self, path: str) -> str:
        """获取文件访问 URL（使用外部可访问的地址）"""
        # 优先使用配置的公开 URL
        if settings.MINIO_PUBLIC_URL:
            base_url = settings.MINIO_PUBLIC_URL.rstrip('/')
            return f"{base_url}/{self.bucket}/{path}"
        # 否则使用 endpoint
        protocol = "https" if self.secure else "http"
        return f"{protocol}://{self.endpoint}/{self.bucket}/{path}"
    
    async def get_presigned_url(
        self,
        path: str,
        expires_in: int = 3600
    ) -> str:
        try:
            from datetime import timedelta
            url = self.client.presigned_get_object(
                self.bucket,
                path,
                expires=timedelta(seconds=expires_in)
            )
            return url
        except S3Error as e:
            raise StorageException(f"Failed to generate presigned URL: {e}")


# 创建默认存储实例
def get_storage() -> MinIOStorage:
    """获取存储实例"""
    return MinIOStorage()

