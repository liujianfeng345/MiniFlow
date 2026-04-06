from typing import Optional
from langchain_openai import ChatOpenAI
from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from backend.config.config import LLMConfig


def create_llm(config: LLMConfig) -> BaseChatModel:
    """根据配置创建 LLM 实例"""
    provider = config.provider.lower()
    api_key = config.api_key
    base_url = config.base_url

    if provider == "openai":
        return ChatOpenAI(
            model=config.model,
            api_key=api_key,
            base_url=base_url,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )
    elif provider == "anthropic":
        return ChatAnthropic(
            model=config.model,
            api_key=api_key,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )
    elif provider == "deepseek":
        # DeepSeek 使用 OpenAI 兼容接口
        return ChatOpenAI(
            model=config.model,
            api_key=api_key,
            base_url=base_url or "https://api.deepseek.com/v1",
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )
    elif provider == "azure_openai":
        # Azure OpenAI 需要额外参数
        from langchain_openai import AzureChatOpenAI

        return AzureChatOpenAI(
            deployment_name=config.model,
            api_key=api_key,
            azure_endpoint=base_url,
            api_version="2024-02-15-preview",
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )
    else:
        raise ValueError(f"不支持的 LLM 提供商: {provider}")
