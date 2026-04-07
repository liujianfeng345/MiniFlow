#!/usr/bin/env python3
"""只测试LLM调用，不测试工具"""

import os
import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))


def main():
    print("测试LLM调用")
    print("=" * 60)

    # 检查环境变量
    deepseek_key = os.getenv("DEEPSEEK_API_KEY")
    if not deepseek_key:
        print("错误: DEEPSEEK_API_KEY 未设置")
        return False

    print(f"DEEPSEEK_API_KEY: [已设置]")

    try:
        from backend.config.config import load_config
        from backend.agents.llm_factory import create_llm
        from langchain_core.messages import HumanMessage

        print("\n1. 加载配置...")
        config = load_config()
        print(f"   LLM提供商: {config.llm.provider}")
        print(f"   模型: {config.llm.model}")
        print(f"   Base URL: {config.llm.base_url}")

        print("\n2. 创建LLM实例...")
        llm = create_llm(config.llm)
        print("   [成功] LLM实例创建完成")

        print("\n3. 测试简单对话...")
        messages = [HumanMessage(content="你好，请回复'测试成功'")]

        print("   正在调用LLM API...（可能需要几秒钟）")
        response = llm.invoke(messages)

        print(f"   LLM响应: {response.content}")
        print("   [成功] LLM调用测试通过")

        print("\n4. 测试工具绑定...")
        # 创建一个简单的工具
        from langchain_core.tools import tool

        @tool
        def test_tool():
            """测试工具"""
            return "工具测试成功"

        llm_with_tools = llm.bind_tools([test_tool])
        print("   [成功] 工具绑定完成")

        print("\n5. 测试带工具的LLM调用...")
        messages = [HumanMessage(content="请调用测试工具")]
        response = llm_with_tools.invoke(messages)

        print(f"   LLM响应: {response.content[:100]}...")
        if hasattr(response, "tool_calls") and response.tool_calls:
            print(f"   工具调用: {response.tool_calls}")
            print("   [成功] 工具调用测试通过")
        else:
            print("   [警告] LLM未调用工具")

        print("\n" + "=" * 60)
        print("LLM测试完成!")
        print("DeepSeek API 工作正常")

        return True

    except Exception as e:
        print(f"\n[错误] 测试失败: {e}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
