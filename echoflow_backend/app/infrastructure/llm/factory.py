"""
LLM 提供商工厂
根据配置创建对应的 LLM 提供商实例

核心逻辑：
1. 如果配置了自定义 base_url，优先使用 OpenAICompatProvider（通用兼容模式）
2. 如果没有 base_url，使用原生 SDK（Gemini/OpenAI/Claude）
3. 支持 LLM 和 Embedding 使用不同的 Provider
"""
from typing import Optional, Dict

from app.core.config import settings
from app.core.exceptions import LLMProviderException
from app.interfaces.llm import ILLMProvider, ILLMProviderFactory
from app.infrastructure.llm.gemini import GeminiProvider
from app.infrastructure.llm.openai import OpenAIProvider
from app.infrastructure.llm.claude import ClaudeProvider
from app.infrastructure.llm.openai_compat import OpenAICompatProvider


class LLMProviderFactory(ILLMProviderFactory):
    """
    LLM 提供商工厂
    
    智能选择策略：
    - 有 base_url → OpenAICompatProvider（适配任何 OpenAI 兼容 API）
    - 无 base_url + gemini → GeminiProvider（原生 SDK）
    - 无 base_url + openai → OpenAIProvider（原生 SDK）
    - 无 base_url + claude → ClaudeProvider（原生 SDK）
    """
    
    _providers: Dict[str, ILLMProvider] = {}
    _embedding_providers: Dict[str, ILLMProvider] = {}
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
        embedding_provider: Optional[str] = None,
        embedding_api_key: Optional[str] = None,
        embedding_base_url: Optional[str] = None,
        embedding_model: Optional[str] = None
    ):
        """
        初始化工厂
        可以使用参数覆盖默认配置（用于用户自定义 LLM 设置）
        """
        self.api_key = api_key or settings.LLM_API_KEY
        self.provider = provider or settings.LLM_PROVIDER
        self.model = model or settings.effective_llm_model
        self.base_url = base_url or settings.LLM_BASE_URL
        
        # Embedding 配置
        self.embedding_provider = embedding_provider or settings.EMBEDDING_PROVIDER
        self.embedding_api_key = embedding_api_key or settings.effective_embedding_api_key
        self.embedding_base_url = embedding_base_url or settings.effective_embedding_base_url
        self.embedding_model = embedding_model or settings.effective_embedding_model
        
        # 调试日志
        print(f"[LLMProviderFactory] Initialized:")
        print(f"  LLM: provider={self.provider}, model={self.model}")
        print(f"  LLM base_url: {self.base_url if self.base_url else '(None - using native SDK)'}")
        print(f"  Embedding: provider={self.embedding_provider}, model={self.embedding_model}")
        print(f"  Embedding base_url: {self.embedding_base_url if self.embedding_base_url else '(None - using native SDK)'}")
    
    def _create_provider(
        self,
        provider_name: str,
        api_key: str,
        model: Optional[str] = None,
        base_url: Optional[str] = None
    ) -> ILLMProvider:
        """
        创建提供商实例
        
        关键决策：
        - 如果有 base_url，统一使用 OpenAICompatProvider
        - 如果没有 base_url，使用原生 SDK
        """
        
        # 🔑 核心逻辑：有 base_url 就用通用兼容模式
        if base_url:
            print(f"[LLMProviderFactory] Using OpenAICompatProvider for custom base_url: {base_url}")
            return OpenAICompatProvider(
                api_key=api_key,
                model=model,
                base_url=base_url,
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=settings.LLM_MAX_TOKENS,
                timeout=180.0,  # 3分钟超时
                connect_timeout=30.0
            )
        
        # 没有 base_url，使用原生 SDK
        providers_map = {
            "gemini": GeminiProvider,
            "openai": OpenAIProvider,
            "claude": ClaudeProvider
        }
        
        provider_class = providers_map.get(provider_name.lower())
        if not provider_class:
            # 如果 provider 名字不在列表中，但可能是 OpenAI 兼容的，使用兼容模式
            print(f"[LLMProviderFactory] Unknown provider '{provider_name}', using OpenAICompatProvider")
            return OpenAICompatProvider(
                api_key=api_key,
                model=model,
                base_url=base_url or "https://api.openai.com/v1",
                temperature=settings.LLM_TEMPERATURE,
                max_tokens=settings.LLM_MAX_TOKENS
            )
        
        print(f"[LLMProviderFactory] Using native {provider_name} SDK (no custom base_url)")
        return provider_class(
            api_key=api_key,
            model=model,
            base_url=base_url,
            temperature=settings.LLM_TEMPERATURE,
            max_tokens=settings.LLM_MAX_TOKENS
        )
    
    def get_provider(self, provider_name: Optional[str] = None) -> ILLMProvider:
        """
        获取 LLM 提供商实例
        使用单例模式缓存实例
        """
        name = provider_name or self.provider
        
        if name not in self._providers:
            self._providers[name] = self._create_provider(
                provider_name=name,
                api_key=self.api_key,
                model=self.model if name == self.provider else None,
                base_url=self.base_url if name == self.provider else None
            )
        
        return self._providers[name]
    
    def get_embedding_provider(self, provider_name: Optional[str] = None) -> ILLMProvider:
        """
        获取 Embedding 提供商实例
        注意：Claude 不支持 embedding，需要使用其他提供商
        """
        name = provider_name or self.embedding_provider
        
        # Claude 不支持 embedding，自动切换到 Gemini
        if name == "claude":
            name = "gemini"
        
        if name not in self._embedding_providers:
            # Embedding 使用专门的 API Key、Base URL 和 Model
            api_key = self.embedding_api_key if name == self.embedding_provider else self.api_key
            base_url = self.embedding_base_url if name == self.embedding_provider else None
            model = self.embedding_model if name == self.embedding_provider else None
            
            print(f"[LLMProviderFactory] Creating embedding provider: name={name}, model={model}, base_url={base_url[:50] if base_url else 'None'}...")
            
            self._embedding_providers[name] = self._create_provider(
                provider_name=name,
                api_key=api_key,
                model=model,  # 现在正确传入 embedding model
                base_url=base_url
            )
        
        return self._embedding_providers[name]
    
    def clear_cache(self):
        """清除缓存的提供商实例"""
        self._providers.clear()
        self._embedding_providers.clear()


# 默认工厂实例（使用配置文件中的设置）
def get_llm_factory(
    api_key: Optional[str] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    base_url: Optional[str] = None
) -> LLMProviderFactory:
    """
    获取 LLM 工厂实例
    可传入自定义参数覆盖默认配置
    """
    return LLMProviderFactory(
        api_key=api_key,
        provider=provider,
        model=model,
        base_url=base_url
    )


# 便捷函数：直接获取默认提供商
def get_default_llm_provider() -> ILLMProvider:
    """获取默认 LLM 提供商"""
    return LLMProviderFactory().get_provider()


def get_default_embedding_provider() -> ILLMProvider:
    """获取默认 Embedding 提供商"""
    return LLMProviderFactory().get_embedding_provider()

