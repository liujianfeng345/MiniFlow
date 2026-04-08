"""Bash 命令执行工具"""

import os
import subprocess
import shlex
from typing import List
from langchain_core.tools import BaseTool
from backend.config.config import load_config


class BashTool(BaseTool):
    """Bash 命令执行工具"""

    name: str = "bash"
    description: str = """执行 Bash 命令。支持白名单命令: ls, cat, echo, grep, find, python, pip, mkdir, cp, mv。
    示例: "ls -la", "cat test.txt", "python --version"
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

    def _run(self, command: str, sandbox=None) -> str:
        """执行 Bash 命令

        Args:
            command: 要执行的命令
            sandbox: 可选的沙箱实例，如果提供则使用沙箱的工作目录
        """
        # 加载配置
        config = load_config()

        # 检查命令是否允许执行
        if not self._is_command_allowed(command, config):
            # 获取配置
            allowed = config.tools.bash.get(
                "allowed_commands", ["ls", "cat", "echo", "grep", "find", "python"]
            )
            blacklisted = config.tools.bash.get(
                "blacklisted_commands",
                ["rm", "sudo", "dd", "shutdown", "reboot", "halt"],
            )

            # 检查是否在黑名单中
            try:
                parts = shlex.split(command)
                if parts and parts[0] in blacklisted:
                    return f"错误: 命令 '{command}' 在黑名单中，禁止执行。"
            except:
                # 如果解析失败，进行简单检查
                for blacklisted_cmd in blacklisted:
                    if (
                        command.startswith(blacklisted_cmd + " ")
                        or command == blacklisted_cmd
                    ):
                        return f"错误: 命令 '{command}' 在黑名单中，禁止执行。"

            # 如果不在黑名单，则是不在白名单
            return (
                f"错误: 命令 '{command}' 不在白名单中。允许的命令: {', '.join(allowed)}"
            )

        # 设置超时（在 try 块外部定义）
        timeout = config.tools.bash.get("timeout_seconds", 10)

        try:
            # 确定工作目录
            if sandbox:
                workspace_root = str(sandbox.session_dir)
            else:
                workspace_root = config.sandbox.workspace_root

            os.makedirs(workspace_root, exist_ok=True)

            # 执行命令
            result = subprocess.run(
                command,
                shell=True,
                cwd=workspace_root,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            # 构建输出
            output = []
            if result.stdout:
                output.append(f"标准输出:\n{result.stdout}")
            if result.stderr:
                output.append(f"标准错误:\n{result.stderr}")
            output.append(f"返回码: {result.returncode}")

            return "\n---\n".join(output)

        except subprocess.TimeoutExpired:
            return f"错误: 命令执行超时 ({timeout}秒)"
        except Exception as e:
            return f"错误: 执行命令时出错: {str(e)}"

    def _is_command_allowed(self, command: str, config) -> bool:
        """检查命令是否允许执行"""
        # 获取黑名单命令
        blacklisted_commands = config.tools.bash.get(
            "blacklisted_commands", ["rm", "sudo", "dd", "shutdown", "reboot", "halt"]
        )

        # 获取白名单命令
        allowed_commands = config.tools.bash.get(
            "allowed_commands", ["ls", "cat", "echo", "grep", "find", "python"]
        )

        # 解析命令的第一个单词（命令名）
        try:
            # 使用 shlex 安全地分割命令
            parts = shlex.split(command)
            if not parts:
                return False
            cmd_name = parts[0]

            # 首先检查黑名单（安全第一）
            if cmd_name in blacklisted_commands:
                return False

            # 检查命令是否在白名单中
            return cmd_name in allowed_commands
        except:
            # 如果解析失败，进行简单检查
            # 先检查黑名单
            for blacklisted in blacklisted_commands:
                if command.startswith(blacklisted + " ") or command == blacklisted:
                    return False

            # 再检查白名单
            for allowed in allowed_commands:
                if command.startswith(allowed + " ") or command == allowed:
                    return True
            return False
