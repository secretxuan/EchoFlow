"""
数据捕获服务
处理截图上传、AI视觉分析、元数据存储
"""
from datetime import datetime
from typing import Optional
from uuid import UUID
import hashlib

from app.core.exceptions import BadRequestException, NotFoundException
from app.domain.models import Event
from app.infrastructure.repositories import EventRepository
from app.infrastructure.storage import MinIOStorage
from app.infrastructure.llm import LLMProviderFactory


class CaptureService:
    """数据捕获服务"""
    
    def __init__(
        self,
        event_repo: EventRepository,
        storage: MinIOStorage,
        llm_factory: Optional[LLMProviderFactory] = None
    ):
        self.event_repo = event_repo
        self.storage = storage
        self.llm_factory = llm_factory
    
    async def upload_frame(
        self,
        user_id: UUID,
        image_data: bytes,
        timestamp: datetime,
        app_name: Optional[str] = None,
        app_bundle_id: Optional[str] = None,
        window_title: Optional[str] = None,
        ocr_text: Optional[str] = None,
        is_sensitive: bool = False,
        p_hash: Optional[str] = None,
        event_metadata: Optional[dict] = None,
        skip_ai_analysis: bool = False  # 是否跳过 AI 分析
    ) -> Event:
        """
        上传帧/截图
        包含智能去重逻辑和 AI 视觉分析
        """
        # 如果提供了 pHash，检查是否重复
        if p_hash:
            existing = await self.event_repo.find_by_phash(user_id, p_hash)
            if existing:
                # 画面相似，跳过上传
                return existing
        
        # 生成文件路径
        date_path = timestamp.strftime("%Y/%m/%d")
        file_name = f"{timestamp.strftime('%H%M%S')}_{hashlib.md5(image_data[:1000]).hexdigest()[:8]}.webp"
        image_path = f"users/{user_id}/frames/{date_path}/{file_name}"
        thumb_path = f"users/{user_id}/thumbs/{date_path}/{file_name}"
        
        # 上传图片和缩略图
        screenshot_url, thumbnail_url = await self.storage.upload_with_thumbnail(
            file_data=image_data,
            path=image_path,
            thumbnail_path=thumb_path,
            content_type="image/webp"
        )
        
        # AI 视觉分析（生成图片描述）
        ai_description = None
        if not skip_ai_analysis and self.llm_factory and not is_sensitive:
            try:
                llm = self.llm_factory.get_provider()
                ai_description = await llm.analyze_image(
                    image_data=image_data,
                    prompt="""请详细分析这张屏幕截图，生成一段信息丰富、包含具体上下文的活动描述。

核心要求：
1. 识别应用/软件名称
2. 描述用户正在做什么具体操作（不要泛泛而谈）
3. 提取屏幕上的关键内容细节（对话内容、代码逻辑、文章主题、数据信息等）
4. 尽可能多地包含上下文信息，便于后续搜索和回忆

场景化描述规则：

【编程场景】
- 说明：使用什么IDE/编辑器 + 编程语言 + 正在实现的具体功能
- 必须包含：代码类型(函数/类/接口)、功能描述、使用的技术栈
- 示例："正在VSCode中编写Python FastAPI代码，实现用户登录接口的JWT认证逻辑，包含token生成和验证功能"

【聊天/会议场景】
- 说明：使用什么应用 + 与谁对话 + 讨论的具体话题和关键内容
- 必须包含：对话对象(群组/个人)、讨论主题、关键观点或决策
- 示例："正在微信中与'产品需求讨论组'聊天，讨论下周Sprint计划，重点提到需要优先完成用户认证模块，预计3天完成"

【浏览网页场景】
- 说明：使用什么浏览器 + 访问的网站 + 查看的具体内容主题
- 必须包含：网站名称、页面类型、浏览目的或内容主题
- 示例："正在Chrome浏览GitHub，查看'react-query'项目的Issues页面，重点关注关于缓存策略的讨论"

【文档编辑场景】
- 说明：使用什么软件 + 文档类型 + 正在编写的内容主题
- 必须包含：文档标题、章节、主要内容摘要
- 示例："正在Notion编辑'技术方案文档'，撰写数据库设计章节，包含用户表和订单表的ER图设计"

【设计场景】
- 说明：使用什么工具 + 设计对象 + 正在调整的具体元素
- 必须包含：设计类型、页面/组件名称、操作内容
- 示例："正在Figma设计移动端首页界面，调整商品卡片组件的布局，优化图片和文字的间距"

【阅读场景】
- 说明：阅读什么类型的内容 + 文章/书籍标题或主题
- 必须包含：内容来源、主题、关键信息
- 示例："正在Chrome阅读Medium技术文章'React Server Components深度解析'，重点介绍了服务端渲染的性能优化策略"

输出要求：
1. 用2-3句话描述，第一句说明在做什么，第二句补充关键细节
2. 优先提取屏幕上的文字内容作为上下文（对话内容、代码注释、文档标题等）
3. 如果能识别具体数据(数字、日期、人名、项目名)，务必包含
4. 避免模糊描述如"使用某应用"，要说明具体应用名
5. 只输出描述文本，不要编号、标签或额外格式"""
                )
            except Exception as e:
                # AI 分析失败不影响上传
                print(f"AI vision analysis failed: {e}")
        
        # 合并 OCR 和 AI 描述
        final_ocr_text = ocr_text
        if ai_description:
            if ocr_text:
                final_ocr_text = f"{ai_description}\n\n--- OCR 原文 ---\n{ocr_text}"
            else:
                final_ocr_text = ai_description
        
        # 生成摘要（优先使用 AI 描述）
        ocr_summary = None
        if ai_description:
            ocr_summary = ai_description[:200] if len(ai_description) > 200 else ai_description
        elif ocr_text:
            ocr_summary = ocr_text[:200] if len(ocr_text) > 200 else ocr_text
        
        # 确定隐私级别
        privacy_level = 2 if is_sensitive else 0
        
        # 尝试从 AI 描述中提取活动类型
        activity_type = self._extract_activity_type(ai_description)
        
        # 创建事件记录
        event = Event(
            user_id=user_id,
            timestamp=timestamp,
            app_name=app_name,
            app_bundle_id=app_bundle_id,
            window_title=window_title,
            ocr_text=final_ocr_text,
            ocr_summary=ocr_summary,
            screenshot_url=screenshot_url,
            thumbnail_url=thumbnail_url,
            p_hash=p_hash,
            privacy_level=privacy_level,
            activity_type=activity_type,
            event_metadata=event_metadata
        )
        
        return await self.event_repo.save(event)
    
    def _extract_activity_type(self, ai_description: Optional[str]) -> Optional[str]:
        """从 AI 描述中提取活动类型"""
        if not ai_description:
            return None
        
        # 关键词映射到活动类型
        activity_keywords = {
            "coding": ["编程", "代码", "开发", "VSCode", "IDE", "Terminal", "编辑器"],
            "browsing": ["浏览", "网页", "Chrome", "Safari", "Firefox", "搜索"],
            "communication": ["聊天", "邮件", "Slack", "微信", "会议", "Zoom", "Teams"],
            "document": ["文档", "Word", "Excel", "PPT", "Notion", "写作"],
            "design": ["设计", "Figma", "Photoshop", "Sketch"],
            "entertainment": ["视频", "音乐", "游戏", "YouTube", "Netflix"],
            "reading": ["阅读", "PDF", "文章", "书籍"],
        }
        
        description_lower = ai_description.lower()
        for activity, keywords in activity_keywords.items():
            for keyword in keywords:
                if keyword.lower() in description_lower:
                    return activity
        
        return "other"
    
    async def get_event(self, event_id: UUID, user_id: UUID) -> Event:
        """获取事件详情"""
        event = await self.event_repo.get_by_id(event_id)
        if not event:
            raise NotFoundException("Event", str(event_id))
        
        # 验证所有权
        if event.user_id != user_id:
            raise NotFoundException("Event", str(event_id))
        
        return event
    
    async def delete_event(self, event_id: UUID, user_id: UUID) -> bool:
        """删除事件"""
        event = await self.get_event(event_id, user_id)
        
        # 删除存储的文件
        if event.screenshot_url:
            path = self._url_to_path(event.screenshot_url)
            await self.storage.delete(path)
        
        if event.thumbnail_url:
            path = self._url_to_path(event.thumbnail_url)
            await self.storage.delete(path)
        
        # 删除数据库记录
        return await self.event_repo.delete(event_id)
    
    async def delete_time_range(
        self,
        user_id: UUID,
        start: datetime,
        end: datetime
    ) -> int:
        """删除时间范围内的所有事件"""
        # 获取所有事件
        events = await self.event_repo.find_by_time_range(
            user_id, start, end, limit=10000
        )
        
        # 删除文件
        for event in events:
            if event.screenshot_url:
                path = self._url_to_path(event.screenshot_url)
                await self.storage.delete(path)
            if event.thumbnail_url:
                path = self._url_to_path(event.thumbnail_url)
                await self.storage.delete(path)
        
        # 批量删除数据库记录
        return await self.event_repo.delete_by_time_range(user_id, start, end)
    
    def _url_to_path(self, url: str) -> str:
        """从 URL 提取存储路径"""
        # URL 格式: http://endpoint/bucket/path
        parts = url.split('/')
        # 跳过 protocol://endpoint/bucket
        return '/'.join(parts[4:])

