"""文件读写工具"""

import os
from pathlib import Path
from typing import Optional
from langchain_core.tools import BaseTool
from backend.config.config import load_config


class BaseFileTool:
    """文件工具基类，提供共享功能"""

    @staticmethod
    def sanitize_path(path: str, config) -> str:
        """清理路径，防止目录遍历攻击"""
        # 移除相对路径符号
        clean_path = os.path.normpath(path)

        # 防止目录遍历
        if clean_path.startswith("..") or clean_path.startswith("/"):
            raise ValueError(f"路径 '{path}' 不允许访问工作空间之外的目录")

        # 使用工作空间根目录
        workspace_root = config.sandbox.workspace_root
        os.makedirs(workspace_root, exist_ok=True)

        # 构建完整路径
        full_path = os.path.join(workspace_root, clean_path)

        # 确保路径仍在工作空间内
        full_path = os.path.normpath(full_path)
        if not full_path.startswith(os.path.abspath(workspace_root)):
            raise ValueError(f"路径 '{path}' 试图访问工作空间之外的目录")

        return full_path


class FileReadTool(BaseTool, BaseFileTool):
    """文件读取工具"""

    name: str = "file_read"
    description: str = """读取文件内容。输入应该是文件的相对路径（相对于工作空间）。
    示例: "test.txt", "docs/readme.md"
    """

    def _run(self, path: str, sandbox=None) -> str:
        """读取文件内容

        Args:
            path: 文件路径
            sandbox: 可选的沙箱实例，如果提供则使用沙箱解析路径
        """
        # 加载配置
        config = load_config()

        # 解析路径，限制在工作空间内
        if sandbox:
            try:
                safe_path = sandbox.resolve_path(path)
            except ValueError as e:
                return f"错误: {str(e)}"
            except Exception as e:
                return f"错误: 解析路径失败: {str(e)}"
        else:
            safe_path = self.sanitize_path(path, config)

        try:
            with open(safe_path, "r", encoding="utf-8") as f:
                content = f.read()
            return f"文件 '{path}' 读取成功:\n\n{content}"
        except FileNotFoundError:
            return f"错误: 文件 '{path}' 不存在"
        except PermissionError:
            return f"错误: 没有权限读取文件 '{path}'"
        except UnicodeDecodeError:
            try:
                with open(safe_path, "r", encoding="gbk") as f:
                    content = f.read()
                return f"文件 '{path}' 读取成功 (GBK编码):\n\n{content}"
            except:
                return f"错误: 文件 '{path}' 编码无法识别"
        except Exception as e:
            return f"错误: 读取文件 '{path}' 时出错: {str(e)}"


class FileWriteTool(BaseTool, BaseFileTool):
    """文件写入工具"""

    name: str = "file_write"
    description: str = """写入内容到文件。输入应该是一个包含文件路径和内容的字典。
    示例: {"path": "output.txt", "content": "Hello World"}
    """

    def _run(self, path: str, content: str, sandbox=None) -> str:
        """写入内容到文件

        Args:
            path: 文件路径
            content: 文件内容
            sandbox: 可选的沙箱实例，如果提供则使用沙箱解析路径
        """
        # 加载配置
        config = load_config()

        # 解析路径，限制在工作空间内
        if sandbox:
            try:
                safe_path = sandbox.resolve_path(path)
            except ValueError as e:
                return f"错误: {str(e)}"
            except Exception as e:
                return f"错误: 解析路径失败: {str(e)}"
        else:
            safe_path = self.sanitize_path(path, config)

        try:
            # 确保目录存在
            os.makedirs(os.path.dirname(safe_path), exist_ok=True)

            with open(safe_path, "w", encoding="utf-8") as f:
                f.write(content)

            # 验证文件已写入
            file_size = os.path.getsize(safe_path)
            return f"文件 '{path}' 写入成功，大小: {file_size} 字节"
        except PermissionError:
            return f"错误: 没有权限写入文件 '{path}'"
        except Exception as e:
            return f"错误: 写入文件 '{path}' 时出错: {str(e)}"
