import asyncio
import os
from typing import Dict, Any, Literal, Sequence, Optional, List
from langgraph.graph import StateGraph, END
from langgraph.graph.state import CompiledStateGraph
from langgraph.typing import ContextT, InputT, NodeInputT, OutputT, StateT
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.tools import BaseTool
from langchain_core.runnables import RunnableConfig

from backend.agents.state import AgentState
from backend.agents.llm_factory import create_llm
from backend.config.config import load_config
from backend.skills.loader import SkillLoader

from backend.agents.state_manager import StateManager
from backend.agents.tool_handler import ToolHandler
from backend.agents.skill_integration import SkillIntegrator
from backend.agents.graph_builder import GraphBuilder
from backend.agents.summary_middleware import SummaryMiddleware


class LeadAgent:
    """主 Agent 类，管理 LangGraph 工作流"""

    def __init__(self, config_path: Optional[str] = None, llm=None):
        self.config = load_config(config_path)
        self.llm = llm or create_llm(self.config.llm)
        self.tools: Sequence[BaseTool] = []
        self._graph: Optional[Any] = None
        self.skill_loader: Optional[SkillLoader] = None
        self.skills_enabled: bool = self.config.skills.enabled
        self.memory_enabled: bool = self.config.memory.enabled
        self.session_states: Dict[str, AgentState] = {}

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

        # 初始化管理器
        self.state_manager = StateManager(
            self.config, self.memory_enabled, self.skills_enabled
        )
        self.tool_handler = ToolHandler(self.tools)
        self.skill_integrator = SkillIntegrator(self.skill_loader, self.skills_enabled)

        # 初始化总结中间件
        self.summary_middleware = SummaryMiddleware(
            llm=self.llm,
            max_messages=self.config.summary.max_messages,
            max_tokens=self.config.summary.max_tokens,
            summary_model=self.config.summary.summary_model,
            summary_temperature=self.config.summary.summary_temperature,
            token_count_model=self.config.summary.token_count_model,
        )
        self.summary_enabled = self.config.summary.enabled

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
        self._graph = GraphBuilder.build_graph(
            call_agent=self._call_agent,
            call_tools=self._call_tools,
        )

    def _get_or_create_state(
        self,
        input_text: str,
        session_id: Optional[str] = None,
        skill_selection: Optional[str] = None,
    ) -> AgentState:
        """获取或创建会话状态，维护跨调用对话历史"""
        if not session_id:
            # 如果没有 session_id，总是创建新状态
            return self.state_manager.create_initial_state(
                input_text, session_id, skill_selection, tools=self.tools
            )

        # 检查是否有现有状态
        if session_id in self.session_states:
            existing_state = self.session_states[session_id]
            # 创建新状态副本，避免修改原始状态
            new_state = existing_state.copy()
            # 将新用户消息添加到历史中
            from langchain_core.messages import HumanMessage

            new_state["messages"].append(HumanMessage(content=input_text))
            # 更新上下文中的 skill_selection（如果提供）
            if skill_selection and "context" in new_state:
                new_state["context"]["skill_selection"] = skill_selection
            return new_state
        else:
            # 创建新状态
            new_state = self.state_manager.create_initial_state(
                input_text, session_id, skill_selection, tools=self.tools
            )
            # 存储初始状态（不包含用户消息？create_initial_state 已经包含）
            self.session_states[session_id] = new_state
            return new_state

    def _prepare_messages_with_skills(self, state: AgentState) -> List[BaseMessage]:
        """准备包含技能提示词的消息列表"""
        return self.skill_integrator.prepare_messages_with_skills(state)

    def _add_file_context_to_messages(
        self, state: AgentState, messages: List[BaseMessage]
    ) -> List[BaseMessage]:
        """添加工作空间文件上下文到消息列表"""
        sandbox = state.get("sandbox")
        if not sandbox:
            return messages

        try:
            session_dir = sandbox.session_dir
            if not session_dir.exists():
                return messages

            # 收集文件列表（递归）
            file_list = []
            for root, dirs, files in os.walk(session_dir):
                # 相对路径
                rel_root = os.path.relpath(root, session_dir)
                if rel_root == ".":
                    rel_root = ""
                for file in files:
                    file_path = os.path.join(rel_root, file) if rel_root else file
                    full_path = os.path.join(root, file)
                    # 获取文件大小
                    size = os.path.getsize(full_path)
                    file_list.append((file_path, size))

            if not file_list:
                return messages

            # 构建文件列表文本
            file_list_text = "工作空间文件列表:\n"
            for i, (file_path, size) in enumerate(file_list, 1):
                file_list_text += f"{i}. {file_path} ({size} 字节)\n"

            # 添加为系统消息
            from langchain_core.messages import SystemMessage

            file_system_message = SystemMessage(content=file_list_text)
            return [file_system_message] + messages
        except Exception as e:
            print(f"警告: 添加文件上下文失败: {e}")
            return messages

    def _call_agent(self, state: AgentState) -> Dict[str, Any]:
        """调用 LLM Agent"""
        # 检查并执行对话总结（防止上下文窗口溢出）
        if self.summary_enabled:
            summarized_state = self.summary_middleware.maybe_summarize(state)
            if summarized_state is not state:
                state = summarized_state
                print("对话历史已总结优化")

        # 绑定工具到 LLM
        llm_with_tools = self.llm.bind_tools(self.tools)

        # 准备消息（包含技能提示词）
        messages = state["messages"]
        enhanced_messages = self._prepare_messages_with_skills(state)

        # 添加工作空间文件上下文
        enhanced_messages = self._add_file_context_to_messages(state, enhanced_messages)

        # 添加记忆上下文（如果启用）
        if state["memory"].get("enabled") and state["memory"].get("instance"):
            memory_instance = state["memory"]["instance"]
            # 从最后一条用户消息中提取查询文本
            user_messages = [msg for msg in messages if isinstance(msg, HumanMessage)]
            if user_messages:
                last_user_message = user_messages[-1].content
                # 检索相关记忆（使用同步search方法）
                try:
                    memories = memory_instance.search(last_user_message)
                    # 格式化记忆上下文
                    if memories:
                        memory_text = "相关记忆:\n"
                        for i, mem in enumerate(memories[:3]):  # 最多3条记忆
                            memory_text += f"{i + 1}. {mem['text'][:200]}...\n"
                        # 将记忆作为系统消息添加到消息列表开头
                        from langchain_core.messages import SystemMessage

                        # print("memory_text", memory_text)
                        enhanced_messages = [
                            SystemMessage(content=memory_text)
                        ] + enhanced_messages
                except Exception as e:
                    print(f"警告: 检索记忆失败: {e}")

        # 调用 LLM
        try:
            response = llm_with_tools.invoke(enhanced_messages)
        except Exception as e:
            print(f"LLM 调用失败: {e}")
            # 返回一个错误消息
            from langchain_core.messages import AIMessage

            response = AIMessage(content=f"抱歉，LLM 调用失败: {str(e)}")

        # 添加 AI 消息到状态
        new_messages = messages + [response]

        return {"messages": new_messages}

    def _call_tools(self, state: AgentState) -> Dict[str, Any]:
        """调用工具"""
        return self.tool_handler.call_tools(state)

    def invoke(
        self,
        input_text: str,
        session_id: Optional[str] = None,
        skill_selection: Optional[str] = None,
    ) -> Dict[str, Any]:
        """调用 Agent 处理用户输入"""
        # 获取或创建会话状态（包含历史消息）
        initial_state = self._get_or_create_state(
            input_text, session_id, skill_selection
        )

        # 从初始状态中提取 memory_instance 用于后续存储
        memory_instance = initial_state["memory"]["instance"]

        # 执行图
        assert self._graph is not None, "图未初始化"
        config = RunnableConfig(recursion_limit=100)
        final_state = self._graph.invoke(initial_state, config)

        # 更新会话状态（如果存在 session_id）
        if session_id:
            self.session_states[session_id] = final_state

        # 提取最终响应
        final_messages = final_state["messages"]
        ai_responses = [
            msg.content
            for msg in final_messages
            if isinstance(msg, AIMessage)
            and (not hasattr(msg, "tool_calls") or not msg.tool_calls)
        ]

        # 存储对话记忆（如果启用）
        if memory_instance and ai_responses:
            try:
                # 提取使用的工具
                tools_used = []
                for msg in final_messages:
                    if hasattr(msg, "tool_calls") and msg.tool_calls:
                        for tool_call in msg.tool_calls:
                            tools_used.append(tool_call.get("name"))

                memory_instance.add_conversation_turn(
                    user_input=input_text,
                    agent_response=str(ai_responses[-1]),
                    tools_used=tools_used if tools_used else None,
                )
                print(f"记忆已存储，工具使用: {tools_used if tools_used else '无'}")
            except Exception as e:
                print(f"警告: 存储记忆失败: {e}")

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

    def _handle_stream_start_event(
        self, event: Any, session_id: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        """处理流式处理的开始事件"""
        if event.get("name") == "agent":
            return {
                "type": "start",
                "content": "开始处理",
                "session_id": session_id,
                "done": False,
            }
        return None

    def _handle_llm_stream_event(
        self, event: Any, session_id: Optional[str]
    ) -> Optional[Dict[str, Any]]:
        """处理LLM流式令牌事件"""
        if "chunk" in event["data"]:
            chunk = event["data"]["chunk"]
            if hasattr(chunk, "content") and chunk.content:
                content = chunk.content
                if isinstance(content, list):
                    content = "".join(str(item) for item in content if item)
                return {
                    "type": "text",
                    "content": content,
                    "session_id": session_id,
                    "done": False,
                }
        return None

    def _handle_agent_end_event(self, event: Any, ai_responses: List[str]) -> None:
        """处理Agent结束事件，提取AI响应"""
        if "output" in event["data"]:
            output = event["data"]["output"]
            if isinstance(output, dict) and "messages" in output:
                messages = output["messages"]
                last_message = messages[-1] if messages else None
                if isinstance(last_message, AIMessage):
                    content = last_message.content
                    if isinstance(content, list):
                        content = "".join(str(item) for item in content if item)
                    elif not isinstance(content, str):
                        content = str(content)
                    ai_responses.append(content)

    def _handle_tool_start_event(
        self, event: Any, session_id: Optional[str], tool_calls_count: int
    ) -> Dict[str, Any]:
        """处理工具调用开始事件"""
        tool_name = event.get("name", "unknown")
        tool_input = event.get("data", {}).get("input", {})

        return {
            "type": "tool_call",
            "content": {
                "name": tool_name,
                "args": tool_input,
                "id": f"tool_call_{tool_calls_count}",
            },
            "session_id": session_id,
            "done": False,
        }

    def _handle_tool_end_event(
        self, event: Any, session_id: Optional[str], tool_calls: List[Dict]
    ) -> Dict[str, Any]:
        """处理工具调用结束事件，返回结果事件并收集工具调用信息"""
        tool_name = event.get("name", "unknown")
        tool_output = event.get("data", {}).get("output", "")

        tool_calls.append(
            {
                "name": tool_name,
                "args": event.get("data", {}).get("input", {}),
            }
        )

        return {
            "type": "tool_result",
            "content": {
                "name": tool_name,
                "result": str(tool_output)[:500],
            },
            "session_id": session_id,
            "done": False,
        }

    async def _store_memory_async(
        self,
        memory_instance,
        input_text: str,
        ai_responses: List[str],
        tool_calls: List[Dict],
    ):
        """异步存储对话记忆"""
        if memory_instance and ai_responses:
            try:
                await asyncio.to_thread(
                    memory_instance.add_conversation_turn,
                    user_input=input_text,
                    agent_response=str(ai_responses[-1]) if ai_responses else "",
                    tools_used=[tc["name"] for tc in tool_calls]
                    if tool_calls
                    else None,
                )
                print(
                    f"记忆已存储，工具使用: {[tc['name'] for tc in tool_calls] if tool_calls else '无'}"
                )
            except Exception as e:
                print(f"警告: 存储记忆失败: {e}")

    def _create_complete_event(
        self, session_id: Optional[str], ai_responses: List[str], tool_calls: List[Dict]
    ) -> Dict[str, Any]:
        """创建完成事件"""
        return {
            "type": "complete",
            "content": {
                "response": ai_responses[-1] if ai_responses else "未生成响应",
                "tool_calls": tool_calls,
            },
            "session_id": session_id,
            "done": True,
        }

    def _handle_on_chain_start_event(
        self, event: Any, session_id: Optional[str], tool_calls: List[Dict]
    ):
        """处理 on_chain_start 事件，生成需要发送的事件"""
        name = event.get("name")

        if name == "agent":
            result = self._handle_stream_start_event(event, session_id)
            if result:
                yield result
        elif name == "tools":
            yield from self._handle_tools_chain_start(event, session_id, tool_calls)

    def _handle_tools_chain_start(
        self, event: Any, session_id: Optional[str], tool_calls: List[Dict]
    ):
        """处理 tools 链开始事件，为每个工具调用生成事件"""
        input_state = event.get("data", {}).get("input", {})
        messages = input_state.get("messages", [])
        if not messages:
            return

        last_message = messages[-1]
        tool_calls_list = getattr(last_message, "tool_calls", [])

        for i, tool_call in enumerate(tool_calls_list):
            tool_name = tool_call.get("name", "unknown")
            tool_args = tool_call.get("args", {})

            # 注意：这里不将工具调用添加到 tool_calls 列表
            # 因为工具调用可能被记录多次（在 chain_start 和 tool_start 中）
            # 实际的工具调用记录将在 tool_end 或 chain_end 中完成

            yield {
                "type": "tool_call",
                "content": {
                    "name": tool_name,
                    "args": tool_args,
                    "id": f"tool_call_{len(tool_calls) + i}",
                },
                "session_id": session_id,
                "done": False,
            }

    def _handle_on_chain_end_event(
        self,
        event: Any,
        session_id: Optional[str],
        ai_responses: List[str],
        tool_calls: List[Dict],
    ):
        """处理 on_chain_end 事件，生成需要发送的事件"""
        name = event.get("name")

        if name == "agent":
            self._handle_agent_end_event(event, ai_responses)
        elif name == "tools":
            yield from self._handle_tools_chain_end(event, session_id, tool_calls)
        elif name == "__end__":
            # 最终状态已存储，不生成事件
            pass

    def _handle_tools_chain_end(
        self, event: Any, session_id: Optional[str], tool_calls: List[Dict]
    ):
        """处理 tools 链结束事件，为每个工具结果生成事件"""
        output_state = event.get("data", {}).get("output", {})
        messages = output_state.get("messages", [])
        if not messages:
            return

        # 查找所有 ToolMessage
        tool_messages = [msg for msg in messages if hasattr(msg, "tool_call_id")]
        if not tool_messages:
            return

        # 获取输入状态中的工具调用
        input_state = event.get("data", {}).get("input", {})
        input_messages = input_state.get("messages", [])
        input_tool_calls = []
        if input_messages:
            last_input_message = input_messages[-1]
            input_tool_calls = getattr(last_input_message, "tool_calls", [])

        # 匹配工具调用和工具结果
        for tool_message in tool_messages:
            tool_name = getattr(tool_message, "name", "unknown")
            tool_result = str(getattr(tool_message, "content", ""))

            # 查找对应的工具调用参数
            tool_args = {}
            for tool_call in input_tool_calls:
                if tool_call.get("name") == tool_name:
                    tool_args = tool_call.get("args", {})
                    break

            # 收集工具调用信息（避免重复）
            if not any(tc["name"] == tool_name for tc in tool_calls):
                tool_calls.append(
                    {
                        "name": tool_name,
                        "args": tool_args,
                    }
                )

            yield {
                "type": "tool_result",
                "content": {
                    "name": tool_name,
                    "result": tool_result[:500],
                },
                "session_id": session_id,
                "done": False,
            }

    def _process_stream_event(
        self,
        event: Any,
        session_id: Optional[str],
        ai_responses: List[str],
        tool_calls: List[Dict],
    ):
        """处理单个流式事件，返回要发送的事件生成器"""
        event_type = event["event"]

        if event_type == "on_chain_start":
            yield from self._handle_on_chain_start_event(event, session_id, tool_calls)
        elif event_type == "on_chat_model_stream":
            result = self._handle_llm_stream_event(event, session_id)
            if result:
                yield result
        elif event_type == "on_chain_end":
            yield from self._handle_on_chain_end_event(
                event, session_id, ai_responses, tool_calls
            )
        elif event_type == "on_tool_start":
            result = self._handle_tool_start_event(event, session_id, len(tool_calls))
            if result:
                yield result
        elif event_type == "on_tool_end":
            result = self._handle_tool_end_event(event, session_id, tool_calls)
            if result:
                yield result

    async def stream(
        self,
        input_text: str,
        session_id: Optional[str] = None,
        skill_selection: Optional[str] = None,
    ):
        """流式调用 Agent 处理用户输入

        使用 LangGraph 的 astream_events API 生成流式事件。
        返回一个异步生成器，产生以下格式的事件：
        {
            "type": "text" | "tool_call" | "tool_result" | "complete",
            "content": str | dict,
            "session_id": str,
            "done": bool
        }
        """
        # 获取或创建会话状态（包含历史消息）
        initial_state = self._get_or_create_state(
            input_text, session_id, skill_selection
        )

        # 从初始状态中提取 memory_instance 用于后续存储
        memory_instance = initial_state["memory"]["instance"]

        # 确保图已初始化
        assert self._graph is not None, "图未初始化"

        # 配置
        config = RunnableConfig(recursion_limit=100)

        # 用于收集最终结果
        final_state = None
        ai_responses = []
        tool_calls = []

        # 使用 astream_events 进行流式处理
        try:
            async for event in self._graph.astream_events(
                initial_state, config, version="v2"
            ):
                event_type = event["event"]
                # print(f"处理事件: {event_type}")

                # 使用统一的事件处理器
                for result in self._process_stream_event(
                    event, session_id, ai_responses, tool_calls
                ):
                    yield result

                # 单独处理 __end__ 事件收集最终状态
                if event["event"] == "on_chain_end":
                    final_state = event.get("data", {}).get("output", {})
                    # 更新会话状态（如果存在 session_id）
                    if session_id:
                        self.session_states[session_id] = final_state

        except Exception as e:
            print(f"流式处理出错: {e}")
            yield {
                "type": "error",
                "content": f"流式处理出错: {str(e)}",
                "session_id": session_id,
                "done": True,
            }
            return

        # 存储对话记忆（如果启用）
        await self._store_memory_async(
            memory_instance, input_text, ai_responses, tool_calls
        )

        # 发送完成事件
        yield self._create_complete_event(session_id, ai_responses, tool_calls)


if __name__ == "__main__":
    pass
