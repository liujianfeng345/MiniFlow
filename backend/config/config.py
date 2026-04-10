import os
from typing import Any, Dict, List, Optional, Union
import yaml
from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    provider: str = "deepseek"
    model: str = "deepseek-chat"
    api_key: str = ""
    base_url: Optional[str] = None
    temperature: float = 0.1
    max_tokens: int = 4096


class SandboxConfig(BaseModel):
    mode: str = "local"
    workspace_root: str = "./workspace"
    local: Dict[str, Any] = Field(default_factory=dict)
    docker: Dict[str, Any] = Field(default_factory=dict)


class ToolsConfig(BaseModel):
    enabled: List[str] = Field(default_factory=list)
    file: Dict[str, Any] = Field(default_factory=dict)
    bash: Dict[str, Any] = Field(default_factory=dict)
    web_search: Dict[str, Any] = Field(default_factory=dict)


class MemoryConfig(BaseModel):
    enabled: bool = True
    provider: str = "chromadb"
    collection_name: str = "miniflow_memory"
    embedding_model: str = "text-embedding-3-small"
    top_k: int = 5


class SummaryConfig(BaseModel):
    enabled: bool = True
    max_messages: int = 20
    max_tokens: Optional[int] = None
    keep_recent_messages: int = 10
    summary_model: Optional[str] = None
    summary_temperature: float = 0.1
    token_count_model: str = "gpt-3.5-turbo"


class SkillsConfig(BaseModel):
    enabled: bool = True
    skills_dir: str = "./skills"
    auto_load: bool = True


class APIConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: List[str] = Field(default_factory=list)
    auth: Dict[str, Any] = Field(default_factory=dict)


class LoggingConfig(BaseModel):
    level: str = "INFO"
    format: str = "json"
    file: str = "./logs/miniflow.log"


class Config(BaseModel):
    version: Union[str, float] = "1.0"
    llm: LLMConfig = Field(default_factory=LLMConfig)
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)
    tools: ToolsConfig = Field(default_factory=ToolsConfig)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    summary: SummaryConfig = Field(default_factory=SummaryConfig)
    skills: SkillsConfig = Field(default_factory=SkillsConfig)
    api: APIConfig = Field(default_factory=APIConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)


def load_config(config_path: Optional[str] = None) -> Config:
    """加载配置文件"""
    if config_path is None:
        config_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "config.yaml"
        )

    with open(config_path, "r", encoding="utf-8") as f:
        config_data = yaml.safe_load(f)

    # 替换环境变量
    config_data = _replace_env_vars(config_data)

    return Config(**config_data)


def _replace_env_vars(data: Any) -> Any:
    """递归替换环境变量占位符 ${VAR_NAME}"""
    if isinstance(data, dict):
        return {k: _replace_env_vars(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [_replace_env_vars(item) for item in data]
    elif isinstance(data, str) and data.startswith("${") and data.endswith("}"):
        env_var = data[2:-1]
        return os.getenv(env_var, "")
    else:
        return data
