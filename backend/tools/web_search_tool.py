"""网页搜索工具"""

import os
from typing import List, Dict, Any
from langchain_core.tools import BaseTool
from backend.config.config import load_config


class WebSearchTool(BaseTool):
    """网页搜索工具（使用 Tavily API）"""

    name: str = "web_search"
    description: str = """搜索网络信息。输入应该是搜索查询字符串。
    示例: "Python 教程", "最新的 AI 新闻"
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._client = None

    def _run(self, query: str) -> str:
        """执行网页搜索"""
        # 加载配置
        config = load_config()

        try:
            # 尝试导入 Tavily
            from tavily import TavilyClient

            # 获取 API 密钥
            api_key = self._get_api_key(config)
            if not api_key:
                return "错误: Tavily API 密钥未设置。请设置 TAVILY_API_KEY 环境变量。"

            # 初始化客户端
            if self._client is None:
                self._client = TavilyClient(api_key=api_key)

            # 执行搜索
            max_results = config.tools.web_search.get("max_results", 5)

            response = self._client.search(
                query=query, max_results=max_results, search_depth="advanced"
            )

            # 格式化结果
            return self._format_results(response, query)

        except ImportError:
            return "错误: Tavily 库未安装。请运行 'uv add tavily-python' 安装。"
        except Exception as e:
            return f"错误: 搜索时出错: {str(e)}"

    def _get_api_key(self, config) -> str:
        """获取 Tavily API 密钥"""
        # 首先检查环境变量
        api_key = os.getenv("TAVILY_API_KEY")
        if api_key:
            return api_key

        # 然后检查配置文件
        config_api_key = config.tools.web_search.get("api_key", "")
        if config_api_key and not config_api_key.startswith("${"):
            return config_api_key

        return ""

    def _format_results(self, response: Dict[str, Any], query: str) -> str:
        """格式化搜索结果"""
        if "results" not in response:
            return f"搜索 '{query}' 未找到结果。"

        results = response["results"]
        if not results:
            return f"搜索 '{query}' 未找到结果。"

        formatted = [f"搜索 '{query}' 的结果 ({len(results)} 个):\n"]

        for i, result in enumerate(results, 1):
            title = result.get("title", "无标题")
            url = result.get("url", "无链接")
            content = result.get("content", "无内容")

            # 截断过长的内容
            if len(content) > 500:
                content = content[:500] + "..."

            formatted.append(f"{i}. {title}")
            formatted.append(f"   链接: {url}")
            formatted.append(f"   摘要: {content}")
            formatted.append("")

        return "\n".join(formatted)
