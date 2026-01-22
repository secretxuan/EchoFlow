"""
OpenAI LLM 提供商实现
"""
from typing import List, Optional, AsyncIterator

from openai import AsyncOpenAI

from app.interfaces.llm import LLMMessage, LLMResponse, EmbeddingResponse
from app.infrastructure.llm.base import BaseLLMProvider
from app.core.exceptions import LLMProviderException


class OpenAIProvider(BaseLLMProvider):
    """OpenAI LLM 提供商"""
    
    def __init__(
        self,
        api_key: str,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ):
        super().__init__(api_key, model, base_url, temperature, max_tokens)
        
        # 创建 OpenAI 客户端
        self.client = AsyncOpenAI(
            api_key=api_key,
            base_url=base_url
        )
    
    @property
    def provider_name(self) -> str:
        return "openai"
    
    @property
    def default_model(self) -> str:
        return "gpt-4o-mini"
    
    @property
    def default_embedding_model(self) -> str:
        return "text-embedding-3-small"
    
    def _convert_messages(self, messages: List[LLMMessage]) -> List[dict]:
        """转换消息格式为 OpenAI 格式"""
        return [
            {"role": msg.role, "content": msg.content}
            for msg in messages
        ]
    
    async def generate_text(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs
    ) -> LLMResponse:
        try:
            model_name = self.get_model(model)
            openai_messages = self._convert_messages(messages)
            
            response = await self.client.chat.completions.create(
                model=model_name,
                messages=openai_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                **kwargs
            )
            
            usage = None
            if response.usage:
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "completion_tokens": response.usage.completion_tokens,
                    "total_tokens": response.usage.total_tokens
                }
            
            return LLMResponse(
                content=response.choices[0].message.content,
                model=response.model,
                usage=usage,
                finish_reason=response.choices[0].finish_reason
            )
            
        except Exception as e:
            raise LLMProviderException(provider="openai", message=str(e))
    
    async def generate_text_stream(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs
    ) -> AsyncIterator[str]:
        try:
            model_name = self.get_model(model)
            openai_messages = self._convert_messages(messages)
            
            stream = await self.client.chat.completions.create(
                model=model_name,
                messages=openai_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                **kwargs
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            raise LLMProviderException(provider="openai", message=str(e))
    
    async def generate_embedding(
        self,
        text: str,
        model: Optional[str] = None
    ) -> EmbeddingResponse:
        try:
            model_name = self.get_embedding_model(model)
            
            response = await self.client.embeddings.create(
                model=model_name,
                input=text
            )
            
            usage = None
            if response.usage:
                usage = {
                    "prompt_tokens": response.usage.prompt_tokens,
                    "total_tokens": response.usage.total_tokens
                }
            
            return EmbeddingResponse(
                embedding=response.data[0].embedding,
                model=response.model,
                usage=usage
            )
            
        except Exception as e:
            raise LLMProviderException(provider="openai", message=str(e))
    
    async def generate_embeddings_batch(
        self,
        texts: List[str],
        model: Optional[str] = None
    ) -> List[EmbeddingResponse]:
        try:
            model_name = self.get_embedding_model(model)
            
            response = await self.client.embeddings.create(
                model=model_name,
                input=texts
            )
            
            results = []
            for data in response.data:
                results.append(EmbeddingResponse(
                    embedding=data.embedding,
                    model=response.model
                ))
            
            return results
            
        except Exception as e:
            raise LLMProviderException(provider="openai", message=str(e))
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.chat.completions.create(
                model=self.default_model,
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=5
            )
            return bool(response.choices[0].message.content)
        except Exception:
            return False

