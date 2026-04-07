from typing import Dict, Any, Optional, Sequence
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool

from backend.agents.state import AgentState
from backend.config.config import Config


class StateManager:
    """Agent 状态管理器"""

    def __init__(self, config: Config, memory_enabled: bool, skills_enabled: bool):
        self.config = config
        self.memory_enabled = memory_enabled
        self.skills_enabled = skills_enabled

    def build_context(
        self, session_id: Optional[str], skill_selection: Optional[str]
    ) -> Dict[str, Any]:
        """构建上下文字典"""
        context = {}
        if session_id:
            context["session_id"] = session_id
        if skill_selection:
            context["skill_selection"] = skill_selection
        return context

    def create_initial_state(
        self,
        input_text: str,
        session_id: Optional[str] = None,
        skill_selection: Optional[str] = None,
        tools: Optional[Sequence[BaseTool]] = None,
    ) -> AgentState:
        """创建初始状态

        Args:
            input_text: 用户输入文本
            session_id: 会话ID
            skill_selection: 技能选择 ("auto" 或具体技能名称)

        Returns:
            AgentState 初始状态
        """
        # 初始化记忆（如果启用）
        memory_instance = None
        memory_middleware = None
        if self.memory_enabled:
            try:
                from backend.memory.vector_memory import VectorMemory, MemoryMiddleware

                memory_instance = VectorMemory(session_id=session_id)
                memory_middleware = MemoryMiddleware(memory_instance)
                print(f"记忆系统已启用，会话ID: {session_id or '新会话'}")
            except Exception as e:
                print(f"警告: 初始化记忆系统失败: {e}")
                self.memory_enabled = False

        # 初始化沙箱（如果启用本地模式）
        sandbox_instance = None
        if self.config.sandbox.mode == "local":
            try:
                from backend.sandbox.local_sandbox import LocalSandbox

                sandbox_instance = LocalSandbox(session_id=session_id)
                print(f"本地沙箱已启用，会话目录: {sandbox_instance.session_dir}")
            except Exception as e:
                print(f"警告: 初始化沙箱失败: {e}")
                # 回退到禁用沙箱模式
                self.config.sandbox.mode = "disabled"

        # 构建上下文
        context = self.build_context(session_id, skill_selection)

        # 创建初始状态
        initial_state: AgentState = {
            "messages": [HumanMessage(content=input_text)],
            "context": context,
            "tools": list(tools) if tools else [],  # 工具列表
            "memory": {
                "instance": memory_instance,
                "middleware": memory_middleware,
                "enabled": self.memory_enabled,
            },
            "sandbox": sandbox_instance,
            "files": [],
            "artifacts": {},
        }
        return initial_state
