from typing import Dict, Any, Sequence, Optional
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
        
        if not self._has_tool_calls(messages):
            return {"messages": messages}

        tool_messages = self._process_tool_calls(messages, state)
        new_messages = messages + tool_messages

        return {"messages": new_messages}

    def _has_tool_calls(self, messages: Sequence) -> bool:
        """检查消息列表中是否有工具调用"""
        if not messages:
            return False
            
        last_message = messages[-1]
        return (
            isinstance(last_message, AIMessage)
            and hasattr(last_message, "tool_calls")
            and last_message.tool_calls
        )

    def _process_tool_calls(self, messages: Sequence, state: AgentState) -> list:
        """处理所有工具调用"""
        last_message = messages[-1]
        tool_messages = []
        print(f"处理工具调用: {last_message.tool_calls}")
        for tool_call in last_message.tool_calls:
            tool_message = self._process_single_tool_call(tool_call, state)
            if tool_message:
                tool_messages.append(tool_message)
        
        return tool_messages

    def _process_single_tool_call(self, tool_call: Dict[str, Any], state: AgentState) -> Optional[ToolMessage]:
        """处理单个工具调用"""
        tool = self._find_tool_by_name(tool_call["name"])
        if not tool:
            return None

        try:
            result = self._invoke_tool_with_sandbox(tool, tool_call["args"], state)
            return ToolMessage(
                content=str(result),
                tool_call_id=tool_call["id"],
                name=tool.name,
            )
        except Exception as e:
            return ToolMessage(
                content=f"工具调用出错: {str(e)}",
                tool_call_id=tool_call["id"],
                name=tool.name,
            )

    def _find_tool_by_name(self, tool_name: str) -> Optional[BaseTool]:
        """根据工具名称查找工具"""
        return next((t for t in self.tools if t.name == tool_name), None)

    def _invoke_tool_with_sandbox(self, tool: BaseTool, args: Dict[str, Any], state: AgentState) -> Any:
        """调用工具，处理沙箱参数"""
        sandbox = state.get("sandbox")
        print(f"调用工具: {tool.name}, 参数: {args}")
        # 检查是否需要沙箱参数
        if sandbox and tool.name in ["file_read", "file_write", "bash"]:
            return self._invoke_sandbox_tool(tool, args, sandbox)
        else:
            return tool.invoke(args)

    def _invoke_sandbox_tool(self, tool: BaseTool, args: Dict[str, Any], sandbox: Any) -> Any:
        """调用需要沙箱的工具"""
        if tool.name == "file_read":
            return tool._run(path=args.get("path"), sandbox=sandbox)
        elif tool.name == "file_write":
            return tool._run(
                path=args.get("path"),
                content=args.get("content"),
                sandbox=sandbox,
            )
        elif tool.name == "bash":
            return tool._run(command=args.get("command"), sandbox=sandbox)
        else:
            return tool.invoke(args)