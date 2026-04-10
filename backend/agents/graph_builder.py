from typing import Literal, Any, Callable, Dict
from langgraph.graph import StateGraph, END
from langchain_core.messages import AIMessage

from backend.agents.state import AgentState


class GraphBuilder:
    """LangGraph 图构建器"""

    @staticmethod
    def should_continue(state: AgentState) -> Literal["tools", "end"]:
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

    @staticmethod
    def build_graph(
        call_agent: Callable[[AgentState], Dict[str, Any]],
        call_tools: Callable[[AgentState], Dict[str, Any]],
    ) -> Any:
        """构建 LangGraph 图

        Args:
            call_agent: 调用 LLM Agent 的函数
            call_tools: 调用工具的函数

        Returns:
            编译后的 LangGraph 图
        """
        builder = StateGraph(AgentState)

        # 添加节点
        builder.add_node("agent", call_agent)  # type: ignore
        builder.add_node("tools", call_tools)  # type: ignore

        # 设置入口点
        builder.set_entry_point("agent")

        # 添加条件边
        builder.add_conditional_edges(
            "agent",
            GraphBuilder.should_continue,
            {
                "tools": "tools",
                "end": END,
            },
        )

        # 从 tools 回到 agent
        builder.add_edge("tools", "agent")

        return builder.compile()
