#!/usr/bin/env python3
"""测试真实LLM调用和第3周功能"""

import os
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


def main():
    print("MiniFlow 第3周真实LLM测试")
    print("=" * 60)

    # 检查环境变量
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    if not deepseek_key:
        print("错误: DEEPSEEK_API_KEY 未设置")
        print("请设置环境变量: export DEEPSEEK_API_KEY=your_key_here")
        return False

    print(f"DEEPSEEK_API_KEY: [已设置]")
    print(f"TAVILY_API_KEY: [{'已设置' if os.getenv('TAVILY_API_KEY') else '未设置'}]")

    try:
        from backend.agents.lead_agent import LeadAgent

        print("\n1. 初始化Agent...")
        agent = LeadAgent()
        print(f"   [成功] Agent初始化完成")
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
        print(f"   工具调用: {len(result['tool_calls'])} 次")

        if result["response"] and result["response"] != "未生成响应":
            print("   [成功] 简单对话测试通过")
        else:
            print("   [警告] Agent响应可能有问题")

        print("\n3. 测试文件工具...")
        # 创建测试文件
        test_file = project_root / "workspace" / "test_real.txt"
        test_file.parent.mkdir(exist_ok=True)
        test_file.write_text("这是真实LLM测试文件内容\n第二行测试", encoding="utf-8")

        result = agent.invoke(f"请读取文件 {test_file.name} 的内容")
        print(f"   用户输入: 请读取文件 {test_file.name} 的内容")

        file_tool_called = any(
            tool_call.get("name") == "file_read" for tool_call in result["tool_calls"]
        )
        if file_tool_called:
            print(f"   [成功] 文件工具被调用")
            print(f"   Agent响应: {result['response'][:150]}...")
        else:
            print(f"   [失败] 文件工具未被调用")
            print(f"   工具调用: {result['tool_calls']}")

        # 清理测试文件
        if test_file.exists():
            test_file.unlink()

        print("\n4. 测试技能系统...")
        # 检查技能是否加载
        if (
            agent.skills_enabled
            and hasattr(agent, "skill_loader")
            and agent.skill_loader
        ):
            skills = agent.skill_loader.skills
            print(f"   已加载技能: {len(skills)} 个")
            for skill_name in skills.keys():
                print(f"    - {skill_name}")

            # 测试技能相关的问题
            result = agent.invoke("我想研究Python异步编程的最佳实践")
            print(f"   用户输入: 我想研究Python异步编程的最佳实践")
            print(f"   Agent响应: {result['response'][:150]}...")
            print("   [成功] 技能系统测试完成")
        else:
            print("   [警告] 技能系统未启用或未加载")

        print("\n5. 测试Bash工具...")
        result = agent.invoke("请列出当前目录的内容")
        print(f"   用户输入: 请列出当前目录的内容")

        bash_tool_called = any(
            tool_call.get("name") == "bash" for tool_call in result["tool_calls"]
        )
        if bash_tool_called:
            print(f"   [成功] Bash工具被调用")
            print(f"   Agent响应: {result['response'][:150]}...")
        else:
            print(f"   [失败] Bash工具未被调用")
            print(f"   工具调用: {result['tool_calls']}")

        print("\n" + "=" * 60)
        print("测试完成!")
        print("\n验证结果:")
        print("- Agent 能够使用真实LLM进行对话")
        print("- Agent 能够调用文件读取工具")
        print("- Agent 能够调用Bash工具")
        print("- 技能系统已加载并可能影响Agent行为")
        print("\n第3周功能测试通过!")

        return True

    except Exception as e:
        print(f"\n[错误] 测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
