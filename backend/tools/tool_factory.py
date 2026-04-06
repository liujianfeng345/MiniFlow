"""工具工厂，根据配置创建工具实例"""

from typing import List
from langchain_core.tools import BaseTool
from backend.config.config import load_config
from backend.tools import FileReadTool, FileWriteTool, BashTool, WebSearchTool


class ToolFactory:
    """工具工厂类"""

    @staticmethod
    def create_tools() -> List[BaseTool]:
        """根据配置创建工具实例"""
        config = load_config()
        tools_enabled = config.tools.enabled
        tools = []

        # 创建文件读取工具
        if "file_read" in tools_enabled:
            tools.append(FileReadTool())

        # 创建文件写入工具
        if "file_write" in tools_enabled:
            tools.append(FileWriteTool())

        # 创建 Bash 工具
        if "bash" in tools_enabled:
            tools.append(BashTool())

        # 创建网页搜索工具
        if "web_search" in tools_enabled:
            tools.append(WebSearchTool())

        return tools

    @staticmethod
    def get_tool_names() -> List[str]:
        """获取所有可用工具名称"""
        return ["file_read", "file_write", "bash", "web_search"]

    @staticmethod
    def get_tool_descriptions() -> str:
        """获取工具描述（用于提示词）"""
        descriptions = []

        # 文件读取工具
        descriptions.append("file_read: 读取文件内容。输入应该是文件的相对路径。")

        # 文件写入工具
        descriptions.append(
            "file_write: 写入内容到文件。输入应该是包含路径和内容的字典。"
        )

        # Bash 工具
        descriptions.append(
            "bash: 执行 Bash 命令。支持白名单命令: ls, cat, echo, grep, find, python 等。"
        )

        # 网页搜索工具
        descriptions.append("web_search: 搜索网络信息。输入应该是搜索查询字符串。")

        return "\n".join(descriptions)
