#!/usr/bin/env python3
"""
第4周功能测试：记忆与沙箱
"""

import os
import sys
import tempfile
import shutil
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))


def test_vector_memory():
    """测试向量记忆功能"""
    print("=== 测试向量记忆 ===")

    try:
        from backend.memory.vector_memory import VectorMemory

        # 创建临时目录用于 ChromaDB
        with tempfile.TemporaryDirectory() as temp_dir:
            # 修改配置的存储路径（通过环境变量？）
            # 由于 VectorMemory 使用固定路径，我们暂时不测试持久化
            pass

        # 创建内存实例
        memory = VectorMemory(session_id="test_session_1")
        print("✓ VectorMemory 初始化成功")

        # 测试添加记忆
        doc_id = memory.add("这是一个测试记忆", {"source": "test"})
        print(f"✓ 添加记忆成功，ID: {doc_id}")

        # 测试搜索记忆
        results = memory.search("测试记忆", top_k=2)
        print(f"✓ 搜索记忆成功，找到 {len(results)} 条结果")
        if results:
            print(f"  第一条结果: {results[0]['text'][:50]}...")

        # 测试添加对话轮次
        turn_id = memory.add_conversation_turn(
            user_input="你好", agent_response="你好，我是助手", tools_used=["file_read"]
        )
        print(f"✓ 添加对话轮次成功，ID: {turn_id}")

        # 测试获取会话记忆
        session_memories = memory.get_session_memories()
        print(f"✓ 获取会话记忆成功，数量: {len(session_memories)}")

        # 测试清除会话记忆
        memory.clear_session()
        print("✓ 清除会话记忆成功")

        print("向量记忆测试通过！\n")
        return True

    except Exception as e:
        print(f"✗ 向量记忆测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_local_sandbox():
    """测试本地沙箱功能"""
    print("=== 测试本地沙箱 ===")

    try:
        from backend.sandbox.local_sandbox import LocalSandbox

        # 创建沙箱实例
        sandbox = LocalSandbox(session_id="test_sandbox_1")
        print(f"✓ LocalSandbox 初始化成功，目录: {sandbox.session_dir}")

        # 测试路径解析
        test_path = "subdir/test.txt"
        resolved = sandbox.resolve_path(test_path)
        print(f"✓ 路径解析成功: {test_path} -> {resolved}")

        # 确保路径在会话目录内
        assert str(resolved).startswith(str(sandbox.session_dir)), "路径逃逸检查失败"

        # 测试文件操作
        test_file = sandbox.session_dir / "test.txt"
        test_file.write_text("沙箱测试内容", encoding="utf-8")

        # 测试列出文件
        files = sandbox.list_files()
        print(f"✓ 列出文件成功，找到 {len(files)} 个文件")

        # 测试相对路径获取
        rel_path = sandbox.get_relative_path(test_file)
        print(f"✓ 获取相对路径成功: {rel_path}")

        # 测试清理（仅标记，不实际删除）
        sandbox.cleanup(force=False)
        print("✓ 沙箱清理检查完成")

        # 清理测试文件
        if test_file.exists():
            test_file.unlink()

        print("本地沙箱测试通过！\n")
        return True

    except Exception as e:
        print(f"✗ 本地沙箱测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_memory_in_agent():
    """测试记忆在Agent中的集成"""
    print("=== 测试记忆在Agent中的集成 ===")

    try:
        from backend.agents.lead_agent import LeadAgent
        from backend.config.config import load_config

        config = load_config()

        # 确保记忆启用
        if not config.memory.enabled:
            print("注意: 记忆配置未启用，跳过集成测试")
            return True

        # 创建Agent实例（使用mock LLM以避免API调用）
        from unittest.mock import Mock
        from langchain_core.messages import AIMessage, HumanMessage

        mock_llm = Mock()
        mock_llm.bind_tools = Mock(return_value=mock_llm)
        mock_llm.invoke = Mock(return_value=AIMessage(content="测试响应"))

        agent = LeadAgent(llm=mock_llm)

        # 测试invoke方法（应该初始化记忆）
        result = agent.invoke("测试消息", session_id="test_memory_integration")
        print(f"✓ Agent调用成功，响应: {result['response'][:50]}...")

        # 检查记忆是否被初始化
        if agent.memory_enabled:
            print("✓ 记忆系统已启用")
        else:
            print("注意: 记忆系统未启用")

        print("记忆集成测试通过！\n")
        return True

    except Exception as e:
        print(f"✗ 记忆集成测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_sandbox_in_tools():
    """测试沙箱在工具中的集成"""
    print("=== 测试沙箱在工具中的集成 ===")

    try:
        from backend.sandbox.local_sandbox import LocalSandbox
        from backend.tools.file_tools import FileReadTool, FileWriteTool
        from backend.tools.bash_tool import BashTool

        # 创建沙箱
        sandbox = LocalSandbox(session_id="test_tools_sandbox")

        # 测试文件写入工具
        write_tool = FileWriteTool()

        # 使用沙箱写入文件
        result = write_tool._run(
            path="sandbox_test.txt", content="沙箱集成测试内容", sandbox=sandbox
        )
        print(f"✓ 文件写入工具（带沙箱）成功: {result[:50]}...")

        # 验证文件是否在沙箱目录中创建
        test_file = sandbox.session_dir / "sandbox_test.txt"
        if test_file.exists():
            print(f"✓ 文件在沙箱目录中创建: {test_file}")

            # 测试文件读取工具
            read_tool = FileReadTool()
            read_result = read_tool._run(path="sandbox_test.txt", sandbox=sandbox)
            print(f"✓ 文件读取工具（带沙箱）成功: {read_result[:50]}...")

            # 清理
            test_file.unlink()

        # 测试Bash工具
        bash_tool = BashTool()
        bash_result = bash_tool._run(command="pwd", sandbox=sandbox)
        print(f"✓ Bash工具（带沙箱）成功: {bash_result[:50]}...")

        print("沙箱工具集成测试通过！\n")
        return True

    except Exception as e:
        print(f"✗ 沙箱工具集成测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    print("MiniFlow 第4周功能测试 - 记忆与沙箱\n")

    tests = [
        test_vector_memory,
        test_local_sandbox,
        test_memory_in_agent,
        test_sandbox_in_tools,
    ]

    passed = 0
    failed = 0

    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"测试 {test.__name__} 异常: {e}")
            failed += 1

    print("=" * 50)
    print(f"测试结果: 通过 {passed}/{len(tests)}, 失败 {failed}/{len(tests)}")

    if failed == 0:
        print("🎉 所有测试通过！第4周功能验证成功。")
        return 0
    else:
        print("⚠️  部分测试失败，请检查上述错误。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
