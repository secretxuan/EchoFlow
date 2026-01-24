"""
通用 OpenAI 兼容 LLM 提供商
支持任何遵循 OpenAI API 格式的自部署模型服务（如 vLLM, ollama, fit-ai, 各种代理等）

特点：
1. 完全兼容 OpenAI API 格式
2. 支持自定义 base_url
3. 支持任意模型名
4. 增强的错误处理和超时配置
5. 详细的请求/响应日志
"""
from typing import List, Optional, AsyncIterator
import asyncio
import httpx
import json
import base64
import time

from app.interfaces.llm import LLMMessage, LLMResponse, EmbeddingResponse
from app.infrastructure.llm.base import BaseLLMProvider
from app.core.exceptions import LLMProviderException


class OpenAICompatProvider(BaseLLMProvider):
    """
    通用 OpenAI 兼容 LLM 提供商
    
    适用于：
    - 自部署的 vLLM / ollama / text-generation-webui
    - 腾讯 fit-ai 代理服务
    - Azure OpenAI
    - 任何 OpenAI 兼容 API
    """
    
    def __init__(
        self,
        api_key: str,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        timeout: float = 180.0,  # 超时时间（秒）
        connect_timeout: float = 30.0  # 连接超时
    ):
        super().__init__(api_key, model, base_url, temperature, max_tokens)
        
        self.timeout = timeout
        self.connect_timeout = connect_timeout
        
        # 规范化 base_url
        if base_url:
            self.base_url = base_url.rstrip('/')
            # 检查是否需要添加 /v1
            if not self.base_url.endswith('/v1'):
                # 尝试探测 API 路径，某些服务需要 /v1，某些不需要
                self._api_path = ""  # 默认不添加，在请求时动态处理
        else:
            self.base_url = "https://api.openai.com/v1"
            self._api_path = ""
        
        # 创建 HTTP 客户端
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json"
            },
            timeout=httpx.Timeout(timeout, connect=connect_timeout)
        )
        
        print(f"[OpenAICompatProvider] Initialized: base_url={self.base_url}, model={model}")
    
    @property
    def provider_name(self) -> str:
        return "openai_compat"
    
    @property
    def default_model(self) -> str:
        return "gpt-4o-mini"
    
    @property
    def default_embedding_model(self) -> str:
        return "text-embedding-3-small"
    
    def _convert_messages(self, messages: List[LLMMessage]) -> List[dict]:
        """转换消息格式为 OpenAI 格式"""
        return [{"role": msg.role, "content": msg.content} for msg in messages]
    
    async def _try_request(self, method: str, endpoint: str, **kwargs) -> httpx.Response:
        """
        尝试请求，自动处理不同的 API 路径格式
        某些服务使用 /chat/completions
        某些服务使用 /v1/chat/completions
        """
        endpoints_to_try = [
            endpoint,  # 原始端点
            f"/v1{endpoint}" if not endpoint.startswith("/v1") else endpoint,  # 添加 /v1
        ]
        
        last_error = None
        for ep in endpoints_to_try:
            try:
                if method.upper() == "POST":
                    response = await self._client.post(ep, **kwargs)
                else:
                    response = await self._client.get(ep, **kwargs)
                
                # 如果不是 404，返回响应
                if response.status_code != 404:
                    return response
                    
            except httpx.ConnectError as e:
                last_error = e
                continue
            except Exception as e:
                last_error = e
                raise
        
        # 所有端点都失败
        if last_error:
            raise last_error
        raise LLMProviderException(provider=self.provider_name, message="All API endpoints returned 404")
    
    async def generate_text(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs
    ) -> LLMResponse:
        """生成文本响应"""
        model_name = self.get_model(model)
        start_time = time.time()
        
        try:
            payload = {
                "model": model_name,
                "messages": self._convert_messages(messages),
                "temperature": temperature,
                "max_tokens": max_tokens
            }
            
            # 添加额外参数
            for key in ["top_p", "frequency_penalty", "presence_penalty", "stop"]:
                if key in kwargs:
                    payload[key] = kwargs[key]
            
            print(f"[OpenAICompatProvider] Request: model={model_name}, "
                  f"messages={len(messages)}, max_tokens={max_tokens}")
            
            response = await self._try_request("POST", "/chat/completions", json=payload)
            
            elapsed = time.time() - start_time
            
            # 检查响应状态
            if response.status_code != 200:
                error_text = response.text[:500] if response.text else "No error text"
                print(f"[OpenAICompatProvider] HTTP {response.status_code}: {error_text}")
                raise LLMProviderException(
                    provider=self.provider_name,
                    message=f"HTTP {response.status_code}: {error_text}"
                )
            
            data = response.json()
            
            # 验证响应格式
            if "choices" not in data or len(data["choices"]) == 0:
                print(f"[OpenAICompatProvider] Invalid response format: {data}")
                raise LLMProviderException(
                    provider=self.provider_name,
                    message=f"Invalid response: missing choices. Response: {str(data)[:200]}"
                )
            
            content = data["choices"][0].get("message", {}).get("content", "")
            finish_reason = data["choices"][0].get("finish_reason", "unknown")
            
            print(f"[OpenAICompatProvider] Response: len={len(content)}, "
                  f"finish={finish_reason}, elapsed={elapsed:.2f}s")
            
            # 检查响应是否被截断
            if finish_reason == "length":
                print(f"[OpenAICompatProvider] WARNING: Response truncated (max_tokens reached)")
            
            return LLMResponse(
                content=content,
                model=data.get("model", model_name),
                usage=data.get("usage"),
                finish_reason=finish_reason
            )
            
        except httpx.TimeoutException as e:
            elapsed = time.time() - start_time
            print(f"[OpenAICompatProvider] TIMEOUT after {elapsed:.2f}s: {e}")
            raise LLMProviderException(
                provider=self.provider_name,
                message=f"Request timeout after {elapsed:.1f}s. Try increasing timeout or reducing max_tokens."
            )
        except httpx.HTTPStatusError as e:
            print(f"[OpenAICompatProvider] HTTP Error: {e}")
            raise LLMProviderException(
                provider=self.provider_name,
                message=f"HTTP {e.response.status_code}: {e.response.text[:200]}"
            )
        except json.JSONDecodeError as e:
            print(f"[OpenAICompatProvider] JSON decode error: {e}")
            raise LLMProviderException(
                provider=self.provider_name,
                message=f"Invalid JSON response: {e}"
            )
        except LLMProviderException:
            raise
        except Exception as e:
            print(f"[OpenAICompatProvider] Unexpected error: {type(e).__name__}: {e}")
            raise LLMProviderException(
                provider=self.provider_name,
                message=f"{type(e).__name__}: {e}"
            )
    
    async def generate_text_stream(
        self,
        messages: List[LLMMessage],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs
    ) -> AsyncIterator[str]:
        """
        真正的流式生成文本
        支持格式：data:{...} 或 data: {...}
        """
        model_name = self.get_model(model)
        
        try:
            payload = {
                "model": model_name,
                "messages": self._convert_messages(messages),
                "temperature": temperature,
                "max_tokens": max_tokens,
                "stream": True
            }
            
            print(f"[OpenAICompatProvider] Stream request: model={model_name}")
            
            # 尝试不同的端点
            endpoints = ["/chat/completions", "/v1/chat/completions"]
            
            for endpoint in endpoints:
                try:
                    async with self._client.stream("POST", endpoint, json=payload) as response:
                        if response.status_code == 404:
                            continue
                        
                        response.raise_for_status()
                        chunk_count = 0
                        
                        async for line in response.aiter_lines():
                            line = line.strip()
                            if not line:
                                continue
                            
                            # 调试：打印收到的每一行
                            print(f"[OpenAICompatProvider] Stream line: {line[:200]}...")
                            
                            # 处理 SSE 格式: data:{...} 或 data: {...}
                            data_str = None
                            if line.startswith("data:"):
                                data_str = line[5:].strip()  # 去掉 "data:" 前缀
                                if data_str == "[DONE]":
                                    print(f"[OpenAICompatProvider] Received [DONE]")
                                    break
                            elif line.startswith("{"):
                                # 直接的 JSON
                                data_str = line
                            
                            if not data_str or data_str == "[DONE]":
                                continue
                            
                            try:
                                data = json.loads(data_str)
                                if "choices" in data and len(data["choices"]) > 0:
                                    delta = data["choices"][0].get("delta", {})
                                    content = delta.get("content", "")
                                    if content:  # 只有有内容时才 yield
                                        chunk_count += 1
                                        print(f"[OpenAICompatProvider] Chunk {chunk_count}: len={len(content)}, content={content[:50]}...")
                                        yield content
                            except json.JSONDecodeError as e:
                                print(f"[OpenAICompatProvider] JSON decode error: {e}, line: {line[:100]}")
                                continue
                        
                        print(f"[OpenAICompatProvider] Stream finished: {chunk_count} chunks total")
                        return
                        
                except httpx.HTTPStatusError as e:
                    if e.response.status_code == 404:
                        continue
                    print(f"[OpenAICompatProvider] Stream HTTP error: {e}")
                    raise
            
            raise LLMProviderException(
                provider=self.provider_name,
                message="Stream endpoint not found"
            )
                            
        except LLMProviderException:
            raise
        except Exception as e:
            print(f"[OpenAICompatProvider] Stream error: {type(e).__name__}: {e}")
            raise LLMProviderException(provider=self.provider_name, message=str(e))
    
    async def generate_embedding(
        self,
        text: str,
        model: Optional[str] = None
    ) -> EmbeddingResponse:
        """生成文本向量，带重试"""
        model_name = self.get_embedding_model(model)
        start_time = time.time()
        max_retries = 3
        backoff = 1.5  # 秒

        for attempt in range(max_retries):
            try:
                payload = {
                    "model": model_name,
                    "input": text
                }

                print(f"[OpenAICompatProvider] Embedding: model={model_name}, text_len={len(text)}")

                response = await self._try_request("POST", "/embeddings", json=payload)

                elapsed = time.time() - start_time

                if response.status_code == 200:
                    data = response.json()

                    # 验证响应格式
                    if "data" not in data or len(data["data"]) == 0:
                        raise LLMProviderException(
                            provider=self.provider_name,
                            message=f"Invalid embedding response: {str(data)[:200]}"
                        )

                    embedding = data["data"][0]["embedding"]
                    print(f"[OpenAICompatProvider] Embedding: dim={len(embedding)}, elapsed={elapsed:.2f}s")

                    return EmbeddingResponse(
                        embedding=embedding,
                        model=data.get("model", model_name),
                        usage=data.get("usage")
                    )

                error_text = response.text[:500] if response.text else "No error text"
                retryable = response.status_code >= 500 or response.status_code == 429
                print(f"[OpenAICompatProvider] Embedding HTTP {response.status_code}: {error_text}")

                if retryable and attempt < max_retries - 1:
                    wait = backoff * (attempt + 1)
                    print(f"[OpenAICompatProvider] Embedding retry {attempt + 1}/{max_retries - 1} after {wait:.2f}s")
                    await asyncio.sleep(wait)
                    continue

                raise LLMProviderException(
                    provider=self.provider_name,
                    message=f"Embedding HTTP {response.status_code}: {error_text}"
                )

            except (httpx.ConnectError, httpx.RemoteProtocolError, httpx.ReadTimeout) as e:
                if attempt < max_retries - 1:
                    wait = backoff * (attempt + 1)
                    print(f"[OpenAICompatProvider] Embedding network error, retry {attempt + 1}/{max_retries - 1} after {wait:.2f}s: {e}")
                    await asyncio.sleep(wait)
                    continue
                raise LLMProviderException(
                    provider=self.provider_name,
                    message=f"Embedding network error: {e}"
                )

            except httpx.TimeoutException as e:
                if attempt < max_retries - 1:
                    wait = backoff * (attempt + 1)
                    print(f"[OpenAICompatProvider] Embedding timeout, retry {attempt + 1}/{max_retries - 1} after {wait:.2f}s: {e}")
                    await asyncio.sleep(wait)
                    continue
                raise LLMProviderException(
                    provider=self.provider_name,
                    message=f"Embedding request timeout: {e}"
                )

            except Exception as e:
                if attempt < max_retries - 1:
                    wait = backoff * (attempt + 1)
                    print(f"[OpenAICompatProvider] Embedding unexpected error, retry {attempt + 1}/{max_retries - 1} after {wait:.2f}s: {type(e).__name__}: {e}")
                    await asyncio.sleep(wait)
                    continue
                print(f"[OpenAICompatProvider] Embedding error: {type(e).__name__}: {e}")
                raise LLMProviderException(provider=self.provider_name, message=str(e))
    
    async def generate_embeddings_batch(
        self,
        texts: List[str],
        model: Optional[str] = None
    ) -> List[EmbeddingResponse]:
        """批量生成向量（尝试一次请求，失败则逐个请求）"""
        model_name = self.get_embedding_model(model)
        
        try:
            # 尝试批量请求
            payload = {
                "model": model_name,
                "input": texts
            }
            
            response = await self._try_request("POST", "/embeddings", json=payload)
            
            if response.status_code == 200:
                data = response.json()
                if "data" in data:
                    results = []
                    for item in data["data"]:
                        results.append(EmbeddingResponse(
                            embedding=item["embedding"],
                            model=data.get("model", model_name)
                        ))
                    print(f"[OpenAICompatProvider] Batch embedding: {len(results)} vectors")
                    return results
        except Exception as e:
            print(f"[OpenAICompatProvider] Batch embedding failed, falling back to sequential: {e}")
        
        # 降级到逐个请求
        results = []
        for text in texts:
            result = await self.generate_embedding(text, model_name)
            results.append(result)
        return results
    
    async def analyze_image(
        self,
        image_data: bytes,
        prompt: str = "请详细描述这张图片的内容。",
        model: Optional[str] = None
    ) -> str:
        """分析图片（使用视觉模型）"""
        vision_model = model or self.get_model()
        
        try:
            # 将图片转换为 base64
            image_base64 = base64.b64encode(image_data).decode('utf-8')
            
            # OpenAI 视觉格式
            payload = {
                "model": vision_model,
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
            
            print(f"[OpenAICompatProvider] Vision: model={vision_model}")
            
            response = await self._try_request("POST", "/chat/completions", json=payload)
            
            if response.status_code != 200:
                raise LLMProviderException(
                    provider=self.provider_name,
                    message=f"Vision HTTP {response.status_code}: {response.text[:200]}"
                )
            
            data = response.json()
            return data["choices"][0]["message"]["content"]
            
        except LLMProviderException:
            raise
        except Exception as e:
            raise LLMProviderException(
                provider=self.provider_name,
                message=f"Vision error: {e}"
            )
    
    async def health_check(self) -> bool:
        """健康检查"""
        try:
            messages = [LLMMessage(role="user", content="Hi")]
            response = await self.generate_text(messages, max_tokens=5)
            return bool(response.content)
        except Exception as e:
            print(f"[OpenAICompatProvider] Health check failed: {e}")
            return False
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self._client.aclose()
