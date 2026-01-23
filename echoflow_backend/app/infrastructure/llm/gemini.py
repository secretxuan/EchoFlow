"""
Google Gemini LLM 提供商实现
支持 Google 官方 API 和 OpenAI 兼容的代理服务
"""
from typing import List, Optional, AsyncIterator
import httpx
import json
import base64

from app.interfaces.llm import LLMMessage, LLMResponse, EmbeddingResponse
from app.infrastructure.llm.base import BaseLLMProvider
from app.core.exceptions import LLMProviderException


class GeminiProvider(BaseLLMProvider):
    """
    Gemini LLM 提供商
    支持两种模式：
    1. 原生 Google Generative AI SDK（无 base_url）
    2. OpenAI 兼容的代理服务（有 base_url，如 fit-ai.woa.com）
    """
    
    def __init__(
        self,
        api_key: str,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096
    ):
        super().__init__(api_key, model, base_url, temperature, max_tokens)
        
        # 是否使用代理模式（OpenAI 兼容 API）
        self.use_proxy = bool(base_url)
        
        if not self.use_proxy:
            # 原生 Google SDK 模式
            try:
                import google.generativeai as genai
                from google.generativeai.types import HarmCategory, HarmBlockThreshold
                
                genai.configure(api_key=api_key)
                self._genai = genai
                
                # 安全设置 - 放宽限制
                self.safety_settings = {
                    HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_NONE,
                    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_NONE,
                }
            except ImportError:
                # 如果没有安装 SDK，强制使用代理模式
                self.use_proxy = True
        
        if self.use_proxy:
            # 代理模式 - 使用 httpx 客户端，增加超时时间
            self._client = httpx.AsyncClient(
                base_url=base_url.rstrip('/') if base_url else "https://api.openai.com",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json"
                },
                timeout=httpx.Timeout(120.0, connect=30.0)  # 增加超时时间
            )
    
    @property
    def provider_name(self) -> str:
        return "gemini"
    
    @property
    def default_model(self) -> str:
        return "gemini-2.0-flash" if not self.use_proxy else "gemini-3-flash"
    
    @property
    def default_embedding_model(self) -> str:
        return "text-embedding-004"
    
    def _convert_messages_for_proxy(self, messages: List[LLMMessage]) -> List[dict]:
        """转换消息格式为 OpenAI 格式（代理模式）"""
        return [{"role": msg.role, "content": msg.content} for msg in messages]
    
    def _convert_messages_for_native(self, messages: List[LLMMessage]) -> tuple[Optional[str], list]:
        """转换消息格式为 Gemini 原生格式"""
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
        model_name = self.get_model(model)
        
        if self.use_proxy:
            return await self._generate_text_proxy(messages, model_name, temperature, max_tokens)
        else:
            return await self._generate_text_native(messages, model_name, temperature, max_tokens)
    
    async def _generate_text_proxy(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float,
        max_tokens: int
    ) -> LLMResponse:
        """使用代理服务生成文本（OpenAI 兼容 API）"""
        try:
            payload = {
                "model": model,
                "messages": self._convert_messages_for_proxy(messages),
                "temperature": temperature,
                "max_tokens": max_tokens
            }
            
            print(f"[GeminiProvider] Proxy request: model={model}, max_tokens={max_tokens}")
            
            # 代理 API 可能使用 /chat/completions 或 /v1/chat/completions
            response = await self._client.post("/chat/completions", json=payload)
            response.raise_for_status()
            
            data = response.json()
            
            # 检查响应完整性
            if "choices" not in data or len(data["choices"]) == 0:
                print(f"[GeminiProvider] WARNING: Empty choices in response: {data}")
                raise LLMProviderException(provider="gemini", message="Empty response from API")
            
            content = data["choices"][0].get("message", {}).get("content", "")
            finish_reason = data["choices"][0].get("finish_reason", "unknown")
            
            print(f"[GeminiProvider] Response: content_len={len(content)}, finish_reason={finish_reason}")
            
            # 如果响应被截断，记录警告
            if finish_reason == "length":
                print(f"[GeminiProvider] WARNING: Response truncated due to max_tokens limit")
            
            return LLMResponse(
                content=content,
                model=data.get("model", model),
                usage=data.get("usage"),
                finish_reason=finish_reason
            )
            
        except httpx.HTTPStatusError as e:
            error_text = e.response.text[:500] if e.response.text else "No error text"
            print(f"[GeminiProvider] HTTP Error {e.response.status_code}: {error_text}")
            raise LLMProviderException(provider="gemini", message=f"HTTP {e.response.status_code}: {error_text}")
        except httpx.TimeoutException as e:
            print(f"[GeminiProvider] Timeout error: {e}")
            raise LLMProviderException(provider="gemini", message=f"Request timeout: {e}")
        except Exception as e:
            print(f"[GeminiProvider] Unexpected error: {type(e).__name__}: {e}")
            raise LLMProviderException(provider="gemini", message=str(e))
    
    async def _generate_text_native(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float,
        max_tokens: int
    ) -> LLMResponse:
        """使用原生 Google SDK 生成文本"""
        try:
            system_instruction, contents = self._convert_messages_for_native(messages)
            
            gen_model = self._genai.GenerativeModel(
                model_name=model,
                system_instruction=system_instruction,
                safety_settings=self.safety_settings
            )
            
            generation_config = self._genai.types.GenerationConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
            )
            
            response = await gen_model.generate_content_async(
                contents,
                generation_config=generation_config
            )
            
            usage = None
            if hasattr(response, 'usage_metadata') and response.usage_metadata:
                usage = {
                    "prompt_tokens": response.usage_metadata.prompt_token_count,
                    "completion_tokens": response.usage_metadata.candidates_token_count,
                    "total_tokens": response.usage_metadata.total_token_count
                }
            
            return LLMResponse(
                content=response.text,
                model=model,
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
        model_name = self.get_model(model)
        
        if self.use_proxy:
            async for chunk in self._generate_text_stream_proxy(messages, model_name, temperature, max_tokens):
                yield chunk
        else:
            async for chunk in self._generate_text_stream_native(messages, model_name, temperature, max_tokens):
                yield chunk
    
    async def _generate_text_stream_proxy(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float,
        max_tokens: int
    ) -> AsyncIterator[str]:
        """使用代理服务流式生成文本 - 真正的流式实现"""
        try:
            payload = {
                "model": model,
                "messages": self._convert_messages_for_proxy(messages),
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": True
            }
            
            print(f"[GeminiProvider] Starting stream request: model={model}")
            
            async with self._client.stream("POST", "/chat/completions", json=payload) as response:
                response.raise_for_status()
                
                buffer = ""
                chunk_count = 0
                
                # 使用 aiter_bytes 获得更细粒度的流式数据
                async for raw_chunk in response.aiter_bytes():
                    buffer += raw_chunk.decode('utf-8', errors='ignore')
                    
                    # 按行分割处理
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        line = line.strip()
                        
                        if not line:
                            continue
                        
                        # 处理 SSE 格式: data:{...} 或 data: {...}
                        data_str = None
                        if line.startswith("data:"):
                            data_str = line[5:].strip()
                        elif line.startswith("data "):
                            data_str = line[5:].strip()
                            
                        if not data_str:
                            continue
                            
                        if data_str == "[DONE]":
                            print(f"[GeminiProvider] Stream complete, total chunks: {chunk_count}")
                            return
                        
                        try:
                            data = json.loads(data_str)
                            if "choices" in data and len(data["choices"]) > 0:
                                delta = data["choices"][0].get("delta", {})
                                content = delta.get("content", "")
                                if content:
                                    chunk_count += 1
                                    # 调试：显示前几个 chunk
                                    if chunk_count <= 3:
                                        print(f"[GeminiProvider] Chunk {chunk_count}: {repr(content[:50])}")
                                    yield content
                        except json.JSONDecodeError as e:
                            # 忽略无法解析的行
                            continue
                
                # 处理剩余 buffer
                if buffer.strip():
                    line = buffer.strip()
                    if line.startswith("data:"):
                        data_str = line[5:].strip()
                        if data_str and data_str != "[DONE]":
                            try:
                                data = json.loads(data_str)
                                if "choices" in data and len(data["choices"]) > 0:
                                    delta = data["choices"][0].get("delta", {})
                                    content = delta.get("content", "")
                                    if content:
                                        yield content
                            except json.JSONDecodeError:
                                pass
                
                print(f"[GeminiProvider] Stream ended, total chunks: {chunk_count}")
                            
        except httpx.HTTPStatusError as e:
            error_text = e.response.text[:500] if e.response.text else "No error text"
            print(f"[GeminiProvider] Stream HTTP Error {e.response.status_code}: {error_text}")
            raise LLMProviderException(provider="gemini", message=f"HTTP {e.response.status_code}: {error_text}")
        except Exception as e:
            print(f"[GeminiProvider] Stream error: {type(e).__name__}: {e}")
            raise LLMProviderException(provider="gemini", message=str(e))
    
    async def _generate_text_stream_native(
        self,
        messages: List[LLMMessage],
        model: str,
        temperature: float,
        max_tokens: int
    ) -> AsyncIterator[str]:
        """使用原生 SDK 流式生成文本"""
        try:
            system_instruction, contents = self._convert_messages_for_native(messages)
            
            gen_model = self._genai.GenerativeModel(
                model_name=model,
                system_instruction=system_instruction,
                safety_settings=self.safety_settings
            )
            
            generation_config = self._genai.types.GenerationConfig(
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
        model_name = self.get_embedding_model(model)
        
        if self.use_proxy:
            return await self._generate_embedding_proxy(text, model_name)
        else:
            return await self._generate_embedding_native(text, model_name)
    
    async def _generate_embedding_proxy(self, text: str, model: str) -> EmbeddingResponse:
        """使用代理服务生成 embedding"""
        try:
            payload = {
                "model": model,
                "input": text
            }
            
            response = await self._client.post("/embeddings", json=payload)
            response.raise_for_status()
            
            data = response.json()
            
            return EmbeddingResponse(
                embedding=data["data"][0]["embedding"],
                model=data.get("model", model),
                usage=data.get("usage")
            )
            
        except httpx.HTTPStatusError as e:
            raise LLMProviderException(provider="gemini", message=f"HTTP {e.response.status_code}: {e.response.text}")
        except Exception as e:
            raise LLMProviderException(provider="gemini", message=str(e))
    
    async def _generate_embedding_native(self, text: str, model: str) -> EmbeddingResponse:
        """使用原生 SDK 生成 embedding"""
        try:
            result = self._genai.embed_content(
                model=f"models/{model}",
                content=text,
                task_type="retrieval_document"
            )
            
            return EmbeddingResponse(
                embedding=result['embedding'],
                model=model
            )
            
        except Exception as e:
            raise LLMProviderException(provider="gemini", message=str(e))
    
    async def generate_embeddings_batch(
        self,
        texts: List[str],
        model: Optional[str] = None
    ) -> List[EmbeddingResponse]:
        """批量生成 embedding"""
        model_name = self.get_embedding_model(model)
        
        results = []
        for text in texts:
            result = await self.generate_embedding(text, model_name)
            results.append(result)
        
        return results
    
    async def analyze_image(
        self,
        image_data: bytes,
        prompt: str = "请详细描述这张截图的内容，包括：1.正在使用的应用程序 2.屏幕上显示的主要内容 3.用户可能正在进行的活动。用中文回答，简洁准确。",
        model: Optional[str] = None
    ) -> str:
        """
        使用视觉模型分析图片
        返回图片的描述文本
        """
        # 视觉模型名称
        vision_model = model or (
            "gemini-2.0-flash" if not self.use_proxy else "gemini-3-flash"
        )
        
        if self.use_proxy:
            return await self._analyze_image_proxy(image_data, prompt, vision_model)
        else:
            return await self._analyze_image_native(image_data, prompt, vision_model)
    
    async def _analyze_image_proxy(
        self,
        image_data: bytes,
        prompt: str,
        model: str
    ) -> str:
        """使用代理服务分析图片（OpenAI 兼容格式）"""
        try:
            # 将图片转换为 base64
            image_base64 = base64.b64encode(image_data).decode('utf-8')
            
            # OpenAI 兼容的多模态格式
            payload = {
                "model": model,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/webp;base64,{image_base64}"
                                }
                            },
                            {
                                "type": "text",
                                "text": prompt
                            }
                        ]
                    }
                ],
                "max_tokens": 500
            }
            
            response = await self._client.post("/chat/completions", json=payload)
            response.raise_for_status()
            
            data = response.json()
            return data["choices"][0]["message"]["content"]
            
        except httpx.HTTPStatusError as e:
            raise LLMProviderException(provider="gemini", message=f"Vision HTTP {e.response.status_code}: {e.response.text}")
        except Exception as e:
            raise LLMProviderException(provider="gemini", message=f"Vision error: {str(e)}")
    
    async def _analyze_image_native(
        self,
        image_data: bytes,
        prompt: str,
        model: str
    ) -> str:
        """使用原生 Google SDK 分析图片"""
        try:
            from PIL import Image
            import io
            
            # 加载图片
            img = Image.open(io.BytesIO(image_data))
            
            gen_model = self._genai.GenerativeModel(
                model_name=model,
                safety_settings=self.safety_settings
            )
            
            response = await gen_model.generate_content_async(
                [prompt, img],
                generation_config=self._genai.types.GenerationConfig(
                    temperature=0.3,
                    max_output_tokens=500,
                )
            )
            
            return response.text
            
        except Exception as e:
            raise LLMProviderException(provider="gemini", message=f"Vision error: {str(e)}")
    
    async def health_check(self) -> bool:
        try:
            messages = [LLMMessage(role="user", content="Hello")]
            response = await self.generate_text(messages, max_tokens=10)
            return bool(response.content)
        except Exception:
            return False
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.use_proxy and hasattr(self, '_client'):
            await self._client.aclose()

