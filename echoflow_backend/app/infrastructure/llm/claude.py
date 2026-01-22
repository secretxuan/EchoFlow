"""
Anthropic Claude LLM 提供商实现
"""
from typing import List, Optional, AsyncIterator

from anthropic import AsyncAnthropic

from app.interfaces.llm import LLMMessage, LLMResponse, EmbeddingResponse
from app.infrastructure.llm.base import BaseLLMProvider
from app.core.exceptions import LLMProviderException


class ClaudeProvider(BaseLLMProvider):
    """Claude LLM 提供商"""
    
    def __init__(
        self,
        api_key: str,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ):
        super().__init__(api_key, model, base_url, temperature, max_tokens)
        
        # 创建 Anthropic 客户端
        self.client = AsyncAnthropic(
            api_key=api_key,
            base_url=base_url
        )
    
    @property
    def provider_name(self) -> str:
        return "claude"
    
    @property
    def default_model(self) -> str:
        return "claude-3-5-sonnet-20241022"
    
    @property
    def default_embedding_model(self) -> str:
        # Claude 不支持 embedding，使用 OpenAI 作为后备
        return "text-embedding-3-small"
    
    def _convert_messages(self, messages: List[LLMMessage]) -> tuple[Optional[str], List[dict]]:
        """转换消息格式为 Claude 格式"""
        system_prompt = None
        claude_messages = []
        
        for msg in messages:
            if msg.role == "system":
                system_prompt = msg.content
            else:
                claude_messages.append({
                    "role": msg.role,
                    "content": msg.content
                })
        
        return system_prompt, claude_messages
    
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
            system_prompt, claude_messages = self._convert_messages(messages)
            
            response = await self.client.messages.create(
                model=model_name,
                messages=claude_messages,
                system=system_prompt if system_prompt else "",
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            usage = {
                "prompt_tokens": response.usage.input_tokens,
                "completion_tokens": response.usage.output_tokens,
                "total_tokens": response.usage.input_tokens + response.usage.output_tokens
            }
            
            # 提取文本内容
            content = ""
            for block in response.content:
                if hasattr(block, 'text'):
                    content += block.text
            
            return LLMResponse(
                content=content,
                model=response.model,
                usage=usage,
                finish_reason=response.stop_reason
            )
            
        except Exception as e:
            raise LLMProviderException(provider="claude", message=str(e))
    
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
            system_prompt, claude_messages = self._convert_messages(messages)
            
            async with self.client.messages.stream(
                model=model_name,
                messages=claude_messages,
                system=system_prompt if system_prompt else "",
                temperature=temperature,
                max_tokens=max_tokens
            ) as stream:
                async for text in stream.text_stream:
                    yield text
                    
        except Exception as e:
            raise LLMProviderException(provider="claude", message=str(e))
    
    async def generate_embedding(
        self,
        text: str,
        model: Optional[str] = None
    ) -> EmbeddingResponse:
        """
        Claude 不支持 embedding
        建议使用 OpenAI 或 Gemini 的 embedding
        """
        raise LLMProviderException(
            provider="claude",
            message="Claude does not support embeddings. Please use OpenAI or Gemini for embeddings."
        )
    
    async def generate_embeddings_batch(
        self,
        texts: List[str],
        model: Optional[str] = None
    ) -> List[EmbeddingResponse]:
        """Claude 不支持 embedding"""
        raise LLMProviderException(
            provider="claude",
            message="Claude does not support embeddings. Please use OpenAI or Gemini for embeddings."
        )
    
    async def health_check(self) -> bool:
        try:
            response = await self.client.messages.create(
                model=self.default_model,
                messages=[{"role": "user", "content": "Hello"}],
                max_tokens=5
            )
            return len(response.content) > 0
        except Exception:
            return False

