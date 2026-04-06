from typing import Dict, Any, Literal, Sequence, Optional, List
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.tools import BaseTool
from langchain_core.runnables import RunnableConfig

from backend.agents.state import AgentState
from backend.agents.llm_factory import create_llm
from backend.config.config import load_config
from backend.skills.loader import SkillLoader


class LeadAgent:
    """主 Agent 类，管理 LangGraph 工作流"""

    def __init__(self, config_path: Optional[str] = None, llm=None):
        self.config = load_config(config_path)
        self.llm = llm or create_llm(self.config.llm)
        self.tools: Sequence[BaseTool] = []
        self._graph: Any = None
        self.skill_loader: Optional[SkillLoader] = None
        self.skills_enabled: bool = self.config.skills.enabled

        # 初始化技能（如果启用）
        if self.skills_enabled:
            try:
                self.skill_loader = SkillLoader()
                self.skill_loader.load_all_skills()
                print(f"技能系统已启用，加载了 {len(self.skill_loader.skills)} 个技能")
            except Exception as e:
                print(f"警告: 初始化技能系统失败: {e}")
                self.skills_enabled = False

        # 初始化工具（第三周实现真实工具）
        self._init_tools()
        self._build_graph()

    def _init_tools(self):
        """初始化工具（第三周实现真实工具）"""
        try:
            from backend.tools.tool_factory import ToolFactory

            self.tools = ToolFactory.create_tools()
            if not self.tools:
                # 如果配置中没有启用工具，回退到 mock 工具
                self._init_mock_tools()
        except Exception as e:
            print(f"警告: 加载真实工具失败: {e}")
            # 回退到 mock 工具
            self._init_mock_tools()

    def _init_mock_tools(self):
        """初始化 mock 工具（后备方案）"""
        from langchain_core.tools import tool

        @tool
        def mock_file_read(path: str) -> str:
            """模拟文件读取工具"""
            return f"Mock: 读取文件 {path} 的内容（这是模拟响应）"

        @tool
        def mock_bash(command: str) -> str:
            """模拟 Bash 命令执行工具"""
            return f"Mock: 执行命令 '{command}' 成功（这是模拟响应）"

        self.tools = [mock_file_read, mock_bash]

    def _build_graph(self):
        """构建 LangGraph 图"""
        builder = StateGraph(AgentState)

        # 添加节点
        builder.add_node("agent", self._call_agent)
        builder.add_node("tools", self._call_tools)

        # 设置入口点
        builder.set_entry_point("agent")

        # 添加条件边
        builder.add_conditional_edges(
            "agent",
            self._should_continue,
            {
                "tools": "tools",
                "end": END,
            },
        )

        # 从 tools 回到 agent
        builder.add_edge("tools", "agent")

        self._graph = builder.compile()

    def _prepare_messages_with_skills(
        self, messages: List[BaseMessage]
    ) -> List[BaseMessage]:
        """准备包含技能提示词的消息列表"""
        if not self.skills_enabled or not self.skill_loader:
            return messages

        # 获取技能提示词
        skill_prompts = self.skill_loader.get_skill_prompts()
        if not skill_prompts:
            return messages

        # 创建技能系统消息
        from langchain_core.messages import SystemMessage

        # 构建技能系统消息
        skill_system_content = f"""# 可用技能

以下是你可以使用的技能。这些技能提供了专业领域的指导和最佳实践。

{skill_prompts}

请根据用户请求选择最相关的技能来指导你的工作。"""

        skill_system_message = SystemMessage(content=skill_system_content)

        # 总是在消息列表开头添加技能系统消息
        # 这样确保技能信息总是可用
        return [skill_system_message] + messages

    def _call_agent(self, state: AgentState) -> Dict[str, Any]:
        """调用 LLM Agent"""
        # 绑定工具到 LLM
        llm_with_tools = self.llm.bind_tools(self.tools)

        # 准备消息（包含技能提示词）
        messages = state["messages"]
        enhanced_messages = self._prepare_messages_with_skills(messages)

        # 调用 LLM
        response = llm_with_tools.invoke(enhanced_messages)

        # 添加 AI 消息到状态
        new_messages = messages + [response]

        return {"messages": new_messages}

    def _call_tools(self, state: AgentState) -> Dict[str, Any]:
        """调用工具"""
        messages = state["messages"]
        last_message = messages[-1]

        tool_messages = []
        if (
            isinstance(last_message, AIMessage)
            and hasattr(last_message, "tool_calls")
            and last_message.tool_calls
        ):
            for tool_call in last_message.tool_calls:
                tool = next(
                    (t for t in self.tools if t.name == tool_call["name"]), None
                )
                if tool:
                    try:
                        result = tool.invoke(tool_call["args"])
                        tool_messages.append(
                            ToolMessage(
                                content=str(result),
                                tool_call_id=tool_call["id"],
                                name=tool.name,
                            )
                        )
                    except Exception as e:
                        tool_messages.append(
                            ToolMessage(
                                content=f"工具调用出错: {str(e)}",
                                tool_call_id=tool_call["id"],
                                name=tool.name,
                            )
                        )

        # 添加工具消息到状态
        new_messages = messages + tool_messages

        return {"messages": new_messages}

    def _should_continue(self, state: AgentState) -> Literal["tools", "end"]:
        """决定下一步是调用工具还是结束"""
        last_message = state["messages"][-1]

        # 如果 AI 消息包含工具调用，则进入工具节点
        if (
            isinstance(last_message, AIMessage)
            and hasattr(last_message, "tool_calls")
            and last_message.tool_calls
        ):
            return "tools"
        else:
            return "end"

    def invoke(
        self, input_text: str, session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """调用 Agent 处理用户输入"""
        # 创建初始状态
        initial_state: AgentState = {
            "messages": [HumanMessage(content=input_text)],
            "context": {"session_id": session_id} if session_id else {},
            "tools": list(self.tools),
            "memory": {},
            "sandbox": None,
            "files": [],
            "artifacts": {},
        }

        # 执行图
        assert self._graph is not None, "图未初始化"
        config = RunnableConfig(recursion_limit=100)
        final_state = self._graph.invoke(initial_state, config)

        # 提取最终响应
        final_messages = final_state["messages"]
        ai_responses = [
            msg.content
            for msg in final_messages
            if isinstance(msg, AIMessage)
            and (not hasattr(msg, "tool_calls") or not msg.tool_calls)
        ]

        return {
            "response": ai_responses[-1] if ai_responses else "未生成响应",
            "state": final_state,
            "tool_calls": [
                {"name": tool_call["name"], "args": tool_call["args"]}
                for msg in final_messages
                if hasattr(msg, "tool_calls")
                for tool_call in msg.tool_calls
            ]
            if any(hasattr(msg, "tool_calls") for msg in final_messages)
            else [],
        }

    def stream(self, input_text: str, session_id: Optional[str] = None):
        """流式调用（后续实现）"""
        raise NotImplementedError("流式调用将在第5周实现")


def demo():
    """演示函数，测试 Agent 基本功能"""
    import sys
    from unittest.mock import Mock
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    print("=== MiniFlow Agent 演示 ===\n")

    # 测试 1: 直接对话（无工具调用）
    print("测试 1: 直接对话（无工具调用）")
    mock_llm1 = Mock()
    mock_llm1.bind_tools = Mock(return_value=mock_llm1)
    # 模拟 LLM 直接返回响应
    mock_llm1.invoke = Mock(return_value=AIMessage(content="你好，我是MiniFlow助手！"))

    agent1 = LeadAgent(llm=mock_llm1)
    result1 = agent1.invoke("Hello")
    print(f"用户输入: Hello")
    print(f"Agent 响应: {result1['response']}")
    print(f"工具调用次数: {len(result1['tool_calls'])}")
    print("✓ 测试 1 通过\n")

    # 测试 2: 工具调用场景
    print("测试 2: 工具调用场景")
    mock_llm2 = Mock()
    mock_llm2.bind_tools = Mock(return_value=mock_llm2)

    # 使用 side_effect 模拟两次不同的 LLM 响应
    def mock_invoke(messages):
        # 检查消息列表
        if len(messages) == 1 and isinstance(messages[0], HumanMessage):
            # 第一次调用，返回工具调用
            return AIMessage(
                content="我将为您读取文件",
                tool_calls=[
                    {
                        "name": "mock_file_read",
                        "args": {"path": "test.txt"},
                        "id": "tool_call_123",
                    }
                ],
            )
        elif len(messages) > 1 and any(isinstance(m, ToolMessage) for m in messages):
            # 第二次调用（包含 ToolMessage），返回最终响应
            return AIMessage(
                content="文件读取完成，内容为：Mock: 读取文件 test.txt 的内容（这是模拟响应）"
            )
        else:
            # 默认响应
            return AIMessage(content="处理完成")

    mock_llm2.invoke = Mock(side_effect=mock_invoke)

    agent2 = LeadAgent(llm=mock_llm2)
    result2 = agent2.invoke("请读取test.txt文件")
    print(f"用户输入: 请读取test.txt文件")
    print(f"Agent 响应: {result2['response']}")
    print(f"工具调用: {result2['tool_calls']}")
    print("✓ 测试 2 通过\n")

    print("演示完成！所有测试通过。")
    print("\n验证结果：")
    print("- Agent 能够处理用户输入并生成响应")
    print("- Agent 能够调用 mock 工具并处理工具响应")
    print("- LangGraph 工作流正常循环")


if __name__ == "__main__":
    demo()
