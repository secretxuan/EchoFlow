"""
LLM 提供商抽象接口定义
符合开闭原则：如果以后要换提供商，只需实现此接口
"""
from abc import ABC, abstractmethod
from typing import List, Optional, AsyncIterator
from dataclasses import dataclass


@dataclass
class LLMMessage:
    """LLM 消息"""
    role: str  # system / user / assistant
    content: str


@dataclass
class LLMResponse:
    """LLM 响应"""
    content: str
    model: str
    usage: Optional[dict] = None  # token 使用统计
    finish_reason: Optional[str] = None


@dataclass
class EmbeddingResponse:
    """Embedding 响应"""
    embedding: List[float]
    model: str
    usage: Optional[dict] = None


class ILLMProvider(ABC):
    """LLM 提供商接口"""
    
    @property
    @abstractmethod
    def provider_name(self) -> str:
        """提供商名称"""
        pass
    
    @abstractmethod
    async def generate_text(
        self, 
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs
    ) -> LLMResponse:
        """
        生成文本
        """
        pass
    
    @abstractmethod
    async def generate_text_stream(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs
    ) -> AsyncIterator[str]:
        """
        流式生成文本
        """
        pass
    
    @abstractmethod
    async def generate_embedding(
        self,
        text: str,
        model: Optional[str] = None
    ) -> EmbeddingResponse:
        """
        生成文本嵌入向量
        """
        pass
    
    @abstractmethod
    async def generate_embeddings_batch(
        self,
        texts: List[str],
        model: Optional[str] = None
    ) -> List[EmbeddingResponse]:
        """
        批量生成文本嵌入向量
        """
        pass
    
    @abstractmethod
    async def analyze_image(
        self,
        image_data: bytes,
        prompt: str = "请描述这张截图的内容",
        model: Optional[str] = None
    ) -> str:
        """
        使用视觉模型分析图片
        返回图片的描述文本
        """
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        """
        健康检查
        """
        pass


class ILLMProviderFactory(ABC):
    """LLM 提供商工厂接口"""
    
    @abstractmethod
    def get_provider(self, provider_name: Optional[str] = None) -> ILLMProvider:
        """
        获取 LLM 提供商实例
        provider_name: gemini / openai / claude，为空则使用配置的默认提供商
        """
        pass
    
    @abstractmethod
    def get_embedding_provider(self, provider_name: Optional[str] = None) -> ILLMProvider:
        """
        获取 Embedding 提供商实例
        """
        pass

