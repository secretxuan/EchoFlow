"""
LLM 提供商基类
提供通用的错误处理和重试逻辑
"""
from typing import List, Optional, AsyncIterator
from abc import abstractmethod

from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.interfaces.llm import ILLMProvider, LLMMessage, LLMResponse, EmbeddingResponse
from app.core.exceptions import LLMProviderException


class BaseLLMProvider(ILLMProvider):
    """LLM 提供商基类"""
    
    def __init__(
        self,
        api_key: str,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ):
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.default_temperature = temperature
        self.default_max_tokens = max_tokens
    
    @property
    @abstractmethod
    def provider_name(self) -> str:
        pass
    
    @property
    @abstractmethod
    def default_model(self) -> str:
        """默认模型名称"""
        pass
    
    @property
    @abstractmethod
    def default_embedding_model(self) -> str:
        """默认 Embedding 模型名称"""
        pass
    
    def get_model(self, model: Optional[str] = None) -> str:
        """获取实际使用的模型"""
        return model or self.model or self.default_model
    
    def get_embedding_model(self, model: Optional[str] = None) -> str:
        """获取实际使用的 Embedding 模型"""
        # 优先级: 参数 > self.model > 默认值
        return model or self.model or self.default_embedding_model
    
    def _handle_error(self, error: Exception) -> None:
        """统一错误处理"""
        raise LLMProviderException(
            provider=self.provider_name,
            message=str(error)
        )
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((ConnectionError, TimeoutError))
    )
    async def _retry_request(self, coro):
        """带重试的请求"""
        return await coro

