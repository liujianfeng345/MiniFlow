from typing import TypedDict, List, Dict, Any, Optional
from langchain_core.messages import BaseMessage
from langchain_core.tools import BaseTool


class AgentState(TypedDict):
    """Agent 状态数据结构"""

    messages: List[BaseMessage]  # 对话消息
    context: Dict[str, Any]  # 上下文信息
    tools: List[BaseTool]  # 可用工具
    memory: Dict[str, Any]  # 记忆数据
    sandbox: Optional[Any]  # 沙箱实例 (后续定义具体类型)
    files: List[str]  # 上传的文件路径
    artifacts: Dict[str, Any]  # 生成物
