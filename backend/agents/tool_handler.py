from typing import Dict, Any, Sequence
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import BaseTool

from backend.agents.state import AgentState


class ToolHandler:
    """工具调用处理器"""

    def __init__(self, tools: Sequence[BaseTool]):
        self.tools = tools

    def call_tools(self, state: AgentState) -> Dict[str, Any]:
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
                        # 准备参数
                        args = tool_call["args"]

                        # 检查工具是否需要沙箱参数
                        sandbox = state.get("sandbox")
                        if sandbox and tool.name in ["file_read", "file_write", "bash"]:
                            # 合并沙箱参数
                            if tool.name == "file_read":
                                result = tool._run(
                                    path=args.get("path"), sandbox=sandbox
                                )
                            elif tool.name == "file_write":
                                result = tool._run(
                                    path=args.get("path"),
                                    content=args.get("content"),
                                    sandbox=sandbox,
                                )
                            elif tool.name == "bash":
                                result = tool._run(
                                    command=args.get("command"), sandbox=sandbox
                                )
                            else:
                                result = tool.invoke(args)
                        else:
                            result = tool.invoke(args)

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
