"""
Google Gemini LLM 提供商实现
"""
from typing import List, Optional, AsyncIterator

import google.generativeai as genai
from google.generativeai.types import HarmCategory, HarmBlockThreshold

from app.interfaces.llm import LLMMessage, LLMResponse, EmbeddingResponse
from app.infrastructure.llm.base import BaseLLMProvider
from app.core.exceptions import LLMProviderException


class GeminiProvider(BaseLLMProvider):
    """Gemini LLM 提供商"""
    
    def __init__(
        self,
        api_key: str,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ):
        super().__init__(api_key, model, base_url, temperature, max_tokens)
        
        # 配置 Gemini
        genai.configure(api_key=api_key)
        
        # 安全设置 - 放宽限制
        self.safety_settings = {
            HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
            HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
        }
    
    @property
    def provider_name(self) -> str:
        return "gemini"
    
    @property
    def default_model(self) -> str:
        return "gemini-2.0-flash"
    
    @property
    def default_embedding_model(self) -> str:
        return "text-embedding-004"
    
    def _convert_messages(self, messages: List[LLMMessage]) -> tuple[Optional[str], list]:
        """转换消息格式为 Gemini 格式"""
        system_instruction = None
        contents = []
        
        for msg in messages:
            if msg.role == "system":
                system_instruction = msg.content
            elif msg.role == "user":
                contents.append({"role": "user", "parts": [msg.content]})
            elif msg.role == "assistant":
                contents.append({"role": "model", "parts": [msg.content]})
        
        return system_instruction, contents
    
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
            system_instruction, contents = self._convert_messages(messages)
            
            # 创建模型实例
            gen_model = genai.GenerativeModel(
                model_name=model_name,
                system_instruction=system_instruction,
                safety_settings=self.safety_settings
            )
            
            # 生成配置
            generation_config = genai.types.GenerationConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
            )
            
            # 生成响应
            response = await gen_model.generate_content_async(
                contents,
                generation_config=generation_config
            )
            
            # 提取使用统计
            usage = None
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                usage = {
                    "prompt_tokens": response.usage_metadata.prompt_token_count,
                    "completion_tokens": response.usage_metadata.candidates_token_count,
                    "total_tokens": response.usage_metadata.total_token_count
                }
            
            return LLMResponse(
                content=response.text,
                model=model_name,
                usage=usage,
                finish_reason=response.candidates[0].finish_reason.name if response.candidates else None
            )
            
        except Exception as e:
            raise LLMProviderException(provider="gemini", message=str(e))
    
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
            system_instruction, contents = self._convert_messages(messages)
            
            gen_model = genai.GenerativeModel(
                model_name=model_name,
                system_instruction=system_instruction,
                safety_settings=self.safety_settings
            )
            
            generation_config = genai.types.GenerationConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
            )
            
            response = await gen_model.generate_content_async(
                contents,
                generation_config=generation_config,
                stream=True
            )
            
            async for chunk in response:
                if chunk.text:
                    yield chunk.text
                    
        except Exception as e:
            raise LLMProviderException(provider="gemini", message=str(e))
    
    async def generate_embedding(
        self,
        text: str,
        model: Optional[str] = None
    ) -> EmbeddingResponse:
        try:
            model_name = self.get_embedding_model(model)
            
            result = genai.embed_content(
                model=f"models/{model_name}",
                content=text,
                task_type="retrieval_document"
            )
            
            return EmbeddingResponse(
                embedding=result['embedding'],
                model=model_name
            )
            
        except Exception as e:
            raise LLMProviderException(provider="gemini", message=str(e))
    
    async def generate_embeddings_batch(
        self,
        texts: List[str],
        model: Optional[str] = None
    ) -> List[EmbeddingResponse]:
        try:
            model_name = self.get_embedding_model(model)
            
            results = []
            # Gemini 批量处理
            for text in texts:
                result = genai.embed_content(
                    model=f"models/{model_name}",
                    content=text,
                    task_type="retrieval_document"
                )
                results.append(EmbeddingResponse(
                    embedding=result['embedding'],
                    model=model_name
                ))
            
            return results
            
        except Exception as e:
            raise LLMProviderException(provider="gemini", message=str(e))
    
    async def health_check(self) -> bool:
        try:
            # 简单测试
            model = genai.GenerativeModel(self.default_model)
            response = await model.generate_content_async("Hello")
            return bool(response.text)
        except Exception:
            return False

