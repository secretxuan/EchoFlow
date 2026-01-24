"""
系统相关API - 版本检查等
"""
from fastapi import APIRouter

router = APIRouter()

# 当前最新版本号 - 发布新版本时手动修改这里
LATEST_VERSION = "1.0.0"

# 下载链接
DOWNLOAD_URLS = {
    "mac_intel": "http://111.231.174.58/downloads/EchoFlow-1.0.0.dmg",
    "mac_arm": "http://111.231.174.58/downloads/EchoFlow-1.0.0-arm64.dmg",
    "windows": "http://111.231.174.58/downloads/EchoFlow-Setup-1.0.0.exe",
}


@router.get("/version")
async def get_latest_version():
    """
    获取最新版本信息
    客户端启动时调用此接口检查是否有新版本
    """
    return {
        "version": LATEST_VERSION,
        "downloads": DOWNLOAD_URLS,
        "release_notes": "修复sharp模块打包问题，支持自动配置迁移",
        "release_date": "2026-01-24"
    }
