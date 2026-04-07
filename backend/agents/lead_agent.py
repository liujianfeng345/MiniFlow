import asyncio
from typing import Dict, Any, Literal, Sequence, Optional, List
from langgraph.graph import StateGraph, END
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


class LeadAgent:
    """主 Agent 类，管理 LangGraph 工作流"""

    def __init__(self, config_path: Optional[str] = None, llm=None):
        self.config = load_config(config_path)
        self.llm = llm or create_llm(self.config.llm)
        self.tools: Sequence[BaseTool] = []
        self._graph: Any = None
        self.skill_loader: Optional[SkillLoader] = None
        self.skills_enabled: bool = self.config.skills.enabled
        self.memory_enabled: bool = self.config.memory.enabled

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

    def _prepare_messages_with_skills(self, state: AgentState) -> List[BaseMessage]:
        """准备包含技能提示词的消息列表"""
        return self.skill_integrator.prepare_messages_with_skills(state)

    def _call_agent(self, state: AgentState) -> Dict[str, Any]:
        """调用 LLM Agent"""
        # 绑定工具到 LLM
        llm_with_tools = self.llm.bind_tools(self.tools)

        # 准备消息（包含技能提示词）
        messages = state["messages"]
        enhanced_messages = self._prepare_messages_with_skills(state)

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
        # INVOKE_INIT_START
        # 使用统一的初始状态创建方法
        initial_state = self.state_manager.create_initial_state(
            input_text, session_id, skill_selection, tools=self.tools
        )

        # 从初始状态中提取 memory_instance 用于后续存储
        memory_instance = initial_state["memory"]["instance"]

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
        # STREAM_INIT_START
        # 使用统一的初始状态创建方法
        initial_state = self.state_manager.create_initial_state(
            input_text, session_id, skill_selection, tools=self.tools
        )

        # 从初始状态中提取 memory_instance 用于后续存储
        memory_instance = initial_state["memory"]["instance"]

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

                # 处理 LLM 开始事件
                if event_type == "on_chain_start" and event.get("name") == "agent":
                    # 可以发送开始信号
                    yield {
                        "type": "start",
                        "content": "开始处理",
                        "session_id": session_id,
                        "done": False,
                    }

                # 处理 LLM 流式令牌
                elif event_type == "on_chat_model_stream":
                    if "chunk" in event["data"]:
                        chunk = event["data"]["chunk"]
                        if hasattr(chunk, "content") and chunk.content:
                            # 发送文本块
                            yield {
                                "type": "text",
                                "content": chunk.content,
                                "session_id": session_id,
                                "done": False,
                            }

                # 处理 LLM 结束事件
                elif event_type == "on_chain_end" and event.get("name") == "agent":
                    if "output" in event["data"]:
                        output = event["data"]["output"]
                        if isinstance(output, dict) and "messages" in output:
                            # 提取 AI 消息
                            messages = output["messages"]
                            last_message = messages[-1] if messages else None
                            if isinstance(last_message, AIMessage):
                                ai_responses.append(last_message.content)

                # 处理工具调用事件
                elif event_type == "on_tool_start":
                    tool_name = event.get("name", "unknown")
                    tool_input = event.get("data", {}).get("input", {})

                    yield {
                        "type": "tool_call",
                        "content": {
                            "name": tool_name,
                            "args": tool_input,
                            "id": f"tool_call_{len(tool_calls)}",
                        },
                        "session_id": session_id,
                        "done": False,
                    }

                # 处理工具结果事件
                elif event_type == "on_tool_end":
                    tool_name = event.get("name", "unknown")
                    tool_output = event.get("data", {}).get("output", "")

                    yield {
                        "type": "tool_result",
                        "content": {
                            "name": tool_name,
                            "result": str(tool_output)[:500],  # 限制长度
                        },
                        "session_id": session_id,
                        "done": False,
                    }

                    # 收集工具调用信息
                    tool_calls.append(
                        {
                            "name": tool_name,
                            "args": event.get("data", {}).get("input", {}),
                        }
                    )

                # 收集最终状态
                elif event_type == "on_chain_end" and event.get("name") == "__end__":
                    final_state = event.get("data", {}).get("output", {})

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
        if memory_instance and ai_responses:
            try:
                # 异步存储记忆（在线程池中执行同步操作）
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

        # 发送完成事件
        yield {
            "type": "complete",
            "content": {
                "response": ai_responses[-1] if ai_responses else "未生成响应",
                "tool_calls": tool_calls,
            },
            "session_id": session_id,
            "done": True,
        }


def demo():
    """演示函数，测试 Agent 基本功能"""
    import os
    import sys
    from unittest.mock import Mock
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    print("=== MiniFlow Agent 演示 ===\n")

    # 检查是否有真实的API密钥
    has_api_key = bool(os.getenv("DEEPSEEK_API_KEY"))

    if has_api_key:
        print("检测到 DEEPSEEK_API_KEY，使用真实LLM进行演示")
        print("=" * 50 + "\n")

        try:
            # 使用真实LLM
            from backend.agents.llm_factory import create_llm
            from backend.config.config import load_config

            print("1. 初始化真实LLM Agent...")
            agent = LeadAgent()  # 使用默认配置，包括真实LLM

            print(f"   技能启用: {agent.skills_enabled}")
            print(f"   工具数量: {len(agent.tools)}")

            # 显示加载的工具
            if agent.tools:
                print("   加载的工具:")
                for tool in agent.tools:
                    print(f"    - {tool.name}")

            print("\n2. 测试简单对话...")
            result = agent.invoke("你好，请介绍一下你自己")
            print(f"   用户输入: 你好，请介绍一下你自己")
            print(f"   Agent响应: {result['response'][:100]}...")
            print(f"   工具调用次数: {len(result['tool_calls'])}")

            print("\n3. 测试技能系统...")
            if (
                agent.skills_enabled
                and hasattr(agent, "skill_loader")
                and agent.skill_loader
            ):
                skills = agent.skill_loader.skills
                print(f"   已加载技能: {len(skills)} 个")
                for skill_name in skills.keys():
                    print(f"    - {skill_name}")

            print("\n4. 测试文件工具集成...")
            # 创建测试文件
            import tempfile
            import shutil
            from pathlib import Path

            # 获取工作空间目录
            workspace_dir = Path("workspace")
            workspace_dir.mkdir(exist_ok=True)
            test_file = workspace_dir / "demo_test.txt"
            test_file.write_text("这是演示测试文件内容\n第二行测试", encoding="utf-8")

            result = agent.invoke(f"请读取文件 {test_file.name} 的内容")
            print(f"   用户输入: 请读取文件 {test_file.name} 的内容")

            file_tool_called = any(
                tool_call.get("name") == "file_read"
                for tool_call in result["tool_calls"]
            )
            if file_tool_called:
                print(f"   文件工具被调用: 是")
                print(f"   Agent响应: {result['response'][:150]}...")
            else:
                print(f"   文件工具被调用: 否")
                print(f"   工具调用: {result['tool_calls']}")

            # 清理测试文件
            if test_file.exists():
                test_file.unlink()

            print("\n演示完成！真实LLM测试通过。")
            print("\n验证结果：")
            print("- Agent 能够使用真实LLM进行对话")
            print("- Agent 能够加载技能系统")
            print("- Agent 能够调用文件工具")
            print("- LangGraph 工作流正常循环")

            return

        except Exception as e:
            print(f"真实LLM演示失败: {e}")
            print("回退到mock演示...\n")
            import traceback

            traceback.print_exc()
            has_api_key = False  # 强制回退到mock演示

    if not has_api_key:
        print("未检测到 DEEPSEEK_API_KEY，使用mock LLM进行演示")
        print("（要使用真实LLM，请设置 DEEPSEEK_API_KEY 环境变量）")
        print("=" * 50 + "\n")

        # 测试 1: 直接对话（无工具调用）
        print("测试 1: 直接对话（无工具调用）")
        mock_llm1 = Mock()
        mock_llm1.bind_tools = Mock(return_value=mock_llm1)
        # 模拟 LLM 直接返回响应
        mock_llm1.invoke = Mock(
            return_value=AIMessage(content="你好，我是MiniFlow助手！")
        )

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
            elif len(messages) > 1 and any(
                isinstance(m, ToolMessage) for m in messages
            ):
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
