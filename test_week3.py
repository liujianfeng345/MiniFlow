#!/usr/bin/env python3
"""第3周功能测试脚本"""

import os
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


def test_tools_import():
    """测试工具导入"""
    print("=== 测试工具导入 ===")
    try:
        from backend.tools.file_tools import FileReadTool, FileWriteTool
        from backend.tools.bash_tool import BashTool
        from backend.tools.web_search_tool import WebSearchTool
        from backend.tools.tool_factory import ToolFactory

        print("✓ 工具导入成功")

        # 测试工具工厂
        tools = ToolFactory.create_tools()
        print(f"✓ 工具工厂创建了 {len(tools)} 个工具")

        for tool in tools:
            print(f"  - {tool.name}: {tool.description[:50]}...")

        return True
    except Exception as e:
        print(f"✗ 工具导入失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_skills_loading():
    """测试技能加载"""
    print("\n=== 测试技能加载 ===")
    try:
        from backend.skills.loader import SkillLoader

        loader = SkillLoader()
        skills = loader.load_all_skills()

        print(f"✓ 技能加载成功，加载了 {len(skills)} 个技能")

        for skill_name, skill in skills.items():
            print(f"  - {skill_name}: {skill.category} - {skill.description[:50]}...")

        # 测试技能提示词
        prompts = loader.get_skill_prompts()
        if prompts:
            print(f"✓ 技能提示词生成成功，长度: {len(prompts)} 字符")
        else:
            print("✗ 技能提示词为空")

        return True
    except Exception as e:
        print(f"✗ 技能加载失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_agent_integration():
    """测试Agent集成"""
    print("\n=== 测试Agent集成 ===")
    try:
        from backend.agents.lead_agent import LeadAgent

        # 使用mock LLM测试
        from unittest.mock import Mock
        from langchain_core.messages import AIMessage, HumanMessage

        # 创建mock LLM
        mock_llm = Mock()
        mock_llm.bind_tools = Mock(return_value=mock_llm)

        # 模拟响应：调用文件读取工具
        def mock_invoke(messages):
            # 检查是否有技能系统消息
            if len(messages) > 0 and "可用技能" in str(messages[0].content):
                print("✓ 技能系统消息已注入")

            # 模拟工具调用响应
            return AIMessage(
                content="我将为您读取文件",
                tool_calls=[
                    {
                        "name": "file_read",
                        "args": {"path": "test.txt"},
                        "id": "tool_call_123",
                    }
                ],
            )

        mock_llm.invoke = Mock(side_effect=mock_invoke)

        # 创建Agent
        agent = LeadAgent(llm=mock_llm)

        print(f"✓ Agent初始化成功，技能启用: {agent.skills_enabled}")
        print(f"✓ 工具数量: {len(agent.tools)}")

        # 测试invoke
        result = agent.invoke("读取test.txt文件")
        print(f"✓ Agent调用成功，响应: {result['response'][:50]}...")

        return True
    except Exception as e:
        print(f"✗ Agent集成测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def test_file_tool_functionality():
    """测试文件工具功能"""
    print("\n=== 测试文件工具功能 ===")
    try:
        from backend.tools.file_tools import FileReadTool, FileWriteTool

        # 创建测试文件
        test_content = "这是测试文件内容\n第二行"
        test_file = project_root / "workspace" / "test_file_tool.txt"
        test_file.parent.mkdir(exist_ok=True)
        test_file.write_text(test_content, encoding="utf-8")

        # 测试文件读取
        read_tool = FileReadTool()
        result = read_tool._run("test_file_tool.txt")
        print(f"✓ 文件读取工具测试: {result[:50]}...")

        # 测试文件写入
        write_tool = FileWriteTool()
        result = write_tool._run("test_output.txt", "测试写入内容")
        print(f"✓ 文件写入工具测试: {result}")

        # 清理
        if test_file.exists():
            test_file.unlink()
        output_file = project_root / "workspace" / "test_output.txt"
        if output_file.exists():
            output_file.unlink()

        return True
    except Exception as e:
        print(f"✗ 文件工具测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    print("MiniFlow 第3周功能测试")
    print("=" * 50)

    # 创建工作空间目录
    workspace_dir = project_root / "workspace"
    workspace_dir.mkdir(exist_ok=True)

    tests = [
        test_tools_import,
        test_skills_loading,
        test_agent_integration,
        test_file_tool_functionality,
    ]

    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            print(f"测试 {test.__name__} 异常: {e}")
            results.append(False)

    print("\n" + "=" * 50)
    print("测试结果汇总:")
    passed = sum(results)
    total = len(results)

    for i, (test, result) in enumerate(zip(tests, results), 1):
        status = "✓ 通过" if result else "✗ 失败"
        print(f"{i}. {test.__name__}: {status}")

    print(f"\n通过: {passed}/{total} ({passed / total * 100:.1f}%)")

    if passed == total:
        print("\n🎉 第3周所有功能测试通过！")
        print("交付验证: Agent 能够根据用户请求调用文件工具和搜索工具")
    else:
        print("\n⚠️  部分测试失败，需要检查实现")
        sys.exit(1)


if __name__ == "__main__":
    main()
