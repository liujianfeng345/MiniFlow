from typing import Optional
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from pydantic import SecretStr
from backend.config.config import LLMConfig
import logging

logger = logging.getLogger(__name__)


def create_llm(config: LLMConfig) -> BaseChatModel:
    """根据配置创建 LLM 实例"""
    provider = config.provider.lower()
    api_key = config.api_key
    base_url = config.base_url

    # 如果没有 API 密钥，记录警告
    if not api_key:
        logger.warning(f"LLM API 密钥为空，{provider} LLM 可能无法正常工作")

    if provider == "openai":
        # OpenAI 兼容接口
        return ChatOpenAI(
            model=config.model,
            api_key=SecretStr(api_key) if api_key else None,
            base_url=base_url,
            temperature=config.temperature,
            max_tokens=config.max_tokens,  # type: ignore
            timeout=120,
            max_retries=3,
        )
    elif provider == "anthropic":
        # Anthropic Claude
        return ChatAnthropic(
            model_name=config.model,
            api_key=SecretStr(api_key) if api_key else None,  # type: ignore
            temperature=config.temperature,
            timeout=120,
            max_retries=3,
            stop=None,
        )
    elif provider == "deepseek":
        # DeepSeek 使用 OpenAI 兼容接口
        return ChatOpenAI(
            model=config.model,
            api_key=SecretStr(api_key) if api_key else None,
            base_url=base_url or "https://api.deepseek.com/v1",
            temperature=config.temperature,
            max_tokens=config.max_tokens,  # type: ignore
            timeout=240,
            max_retries=3,
        )
    elif provider == "azure_openai":
        # Azure OpenAI 需要额外参数
        from langchain_openai import AzureChatOpenAI

        return AzureChatOpenAI(
            azure_deployment=config.model,
            api_key=SecretStr(api_key) if api_key else None,
            azure_endpoint=base_url,
            api_version="2024-02-15-preview",
            temperature=config.temperature,
            max_tokens=config.max_tokens,  # type: ignore
            timeout=120,
            max_retries=3,
        )
    else:
        raise ValueError(f"不支持的 LLM 提供商: {provider}")
