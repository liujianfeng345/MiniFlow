"""本地沙箱实现，为每个会话提供隔离的工作空间"""

import os
import shutil
import time
from pathlib import Path
from typing import Optional, Union
from datetime import datetime, timedelta
import uuid

from backend.config.config import load_config

# 全局变量，记录上次清理时间
_last_cleanup_time = 0


class LocalSandbox:
    """本地沙箱，为每个会话创建隔离的工作目录"""

    def __init__(self, session_id: Optional[str] = None):
        """初始化本地沙箱

        Args:
            session_id: 会话ID，如果为None则生成新的UUID
        """
        self.config = load_config()
        self.session_id = session_id or str(uuid.uuid4())

        # 获取工作空间根目录
        self.workspace_root = Path(self.config.sandbox.workspace_root)
        self.workspace_root.mkdir(parents=True, exist_ok=True)

        # 创建会话目录
        self.session_dir = self.workspace_root / self.session_id
        self.session_dir.mkdir(exist_ok=True)

        # 初始化会话信息
        self.session_info = {
            "created_at": datetime.now().isoformat(),
            "last_accessed": datetime.now().isoformat(),
            "file_count": 0,
            "total_size_bytes": 0,
        }

        # 保存会话信息
        self._save_session_info()

        print(f"沙箱已初始化，会话ID: {self.session_id}")
        print(f"工作目录: {self.session_dir}")

        # 定期清理过期沙箱（每小时最多一次）
        global _last_cleanup_time
        current_time = time.time()
        if current_time - _last_cleanup_time > 3600:  # 1小时
            # 检查配置是否启用自动清理
            auto_clean_hours = self.config.sandbox.local.get("auto_cleanup_hours", 24)
            if auto_clean_hours > 0:
                print(f"触发定期清理，auto_cleanup_hours={auto_clean_hours}")
                self.cleanup_all(max_age_hours=auto_clean_hours)

    def _save_session_info(self):
        """保存会话信息到元数据文件"""
        info_file = self.session_dir / ".session_info.json"
        import json

        with open(info_file, "w", encoding="utf-8") as f:
            json.dump(self.session_info, f, ensure_ascii=False, indent=2)

    def _update_access(self):
        """更新最后访问时间"""
        self.session_info["last_accessed"] = datetime.now().isoformat()
        self._save_session_info()

    def resolve_path(self, relative_path: Union[str, Path]) -> Path:
        """解析相对路径为沙箱内的绝对路径

        Args:
            relative_path: 相对于会话目录的路径

        Returns:
            解析后的绝对路径

        Raises:
            ValueError: 如果路径试图逃逸沙箱
        """
        # 转换为 Path 对象
        if isinstance(relative_path, str):
            relative_path = Path(relative_path)

        # 检查是否为绝对路径
        if relative_path.is_absolute():
            raise ValueError(f"路径 '{relative_path}' 必须是相对路径，不能是绝对路径")

        # 检查路径遍历攻击（如 ../../etc/passwd）
        # 规范化路径，解析 . 和 ..
        normalized = relative_path.absolute()

        # 检查规范化后的路径是否包含父目录引用
        # 通过检查relative_path的parts是否包含'..'
        if ".." in relative_path.parts:
            # 进一步检查是否试图逃逸沙箱
            # 计算最终路径
            abs_path = (self.session_dir / relative_path).resolve()
            session_abs = self.session_dir.resolve()

            # 确保绝对路径在会话目录内
            try:
                # 使用os.path.commonpath检查
                common_path = os.path.commonpath([str(abs_path), str(session_abs)])
                if common_path != str(session_abs):
                    raise ValueError(f"路径 '{relative_path}' 试图逃逸沙箱目录")
            except (ValueError, Exception):
                # 备用检查：比较路径组件
                abs_parts = abs_path.parts
                session_parts = session_abs.parts
                if abs_parts[: len(session_parts)] != session_parts:
                    raise ValueError(f"路径 '{relative_path}' 试图逃逸沙箱目录")
        else:
            # 没有..，直接构建路径
            abs_path = (self.session_dir / relative_path).resolve()

        # 更新访问时间
        self._update_access()

        return abs_path

    def get_absolute_path(self, relative_path: Union[str, Path]) -> str:
        """获取沙箱内的绝对路径（字符串形式）"""
        return str(self.resolve_path(relative_path))

    def get_relative_path(self, absolute_path: Union[str, Path]) -> str:
        """获取相对于会话目录的路径"""
        abs_path = Path(absolute_path).resolve()
        session_dir = self.session_dir.resolve()

        try:
            # 检查是否在会话目录内
            common_path = os.path.commonpath([str(abs_path), str(session_dir)])
            if common_path != str(session_dir):
                raise ValueError(f"路径 '{absolute_path}' 不在沙箱目录内")
        except ValueError:
            raise ValueError(f"路径 '{absolute_path}' 不在沙箱目录内")

        # 计算相对路径
        relative = abs_path.relative_to(session_dir)
        return str(relative)

    def list_files(self, pattern: str = "**/*") -> list:
        """列出沙箱内的文件

        Args:
            pattern: 文件匹配模式，默认为所有文件

        Returns:
            文件相对路径列表
        """
        files = []
        for file_path in self.session_dir.glob(pattern):
            if file_path.is_file():
                relative = file_path.relative_to(self.session_dir)
                files.append(str(relative))

        # 更新文件统计
        self._update_file_stats()

        return files

    def _update_file_stats(self):
        """更新文件统计信息"""
        file_count = 0
        total_size = 0

        for file_path in self.session_dir.rglob("*"):
            if file_path.is_file():
                file_count += 1
                total_size += file_path.stat().st_size

        self.session_info["file_count"] = file_count
        self.session_info["total_size_bytes"] = total_size
        self._save_session_info()

    def cleanup(self, max_age_hours: Optional[int] = None, force: bool = False):
        """清理沙箱

        Args:
            max_age_hours: 最大年龄（小时），超过此时间的会话将被清理
            force: 是否强制清理（忽略年龄限制）
        """
        if force:
            # 强制清理当前会话目录
            if self.session_dir.exists():
                shutil.rmtree(self.session_dir)
                print(f"沙箱已强制清理: {self.session_id}")
        elif max_age_hours is not None:
            # 基于年龄的清理
            cleanup_hours = int(max_age_hours)
            if cleanup_hours <= 0:
                return
            last_accessed = datetime.fromisoformat(self.session_info["last_accessed"])
            age_hours = (datetime.now() - last_accessed).total_seconds() / 3600

            if age_hours > cleanup_hours:
                if self.session_dir.exists():
                    shutil.rmtree(self.session_dir)
                    print(f"沙箱已清理（年龄 {age_hours:.1f} 小时）: {self.session_id}")

    @classmethod
    def cleanup_all(cls, max_age_hours: Optional[int] = None):
        """清理所有过期的沙箱

        Args:
            max_age_hours: 最大年龄（小时），如果为None则从配置读取
        """
        global _last_cleanup_time

        # 确定清理小时数
        if max_age_hours is None:
            config = load_config()
            max_age_hours = config.sandbox.local.get("auto_cleanup_hours", 24)

        # 确保 max_age_hours 是整数
        cleanup_hours = int(max_age_hours) if max_age_hours is not None else 24

        # 如果 cleanup_hours 为0或负数，跳过清理
        if cleanup_hours <= 0:
            print(f"跳过清理，cleanup_hours={cleanup_hours}")
            return

        config = load_config()
        workspace_root = Path(config.sandbox.workspace_root)

        if not workspace_root.exists():
            return

        cleaned_count = 0
        for session_dir in workspace_root.iterdir():
            if session_dir.is_dir():
                # 检查会话信息文件
                info_file = session_dir / ".session_info.json"
                if info_file.exists():
                    try:
                        with open(info_file, "r", encoding="utf-8") as f:
                            import json

                            session_info = json.load(f)

                        last_accessed = datetime.fromisoformat(
                            session_info.get("last_accessed", "2000-01-01")
                        )
                        age_hours = (
                            datetime.now() - last_accessed
                        ).total_seconds() / 3600
                        # print(f"会话 {session_dir.name} 年龄: {age_hours:.1f} 小时")
                        if age_hours > cleanup_hours:
                            shutil.rmtree(session_dir)
                            cleaned_count += 1
                            print(
                                f"清理过期沙箱: {session_dir.name} (年龄 {age_hours:.1f} 小时)"
                            )
                    except Exception as e:
                        print(f"清理沙箱 {session_dir.name} 时出错: {e}")
                else:
                    # 没有会话信息文件，使用目录修改时间
                    mtime = datetime.fromtimestamp(session_dir.stat().st_mtime)
                    age_hours = (datetime.now() - mtime).total_seconds() / 3600

                    if age_hours > cleanup_hours:
                        shutil.rmtree(session_dir)
                        cleaned_count += 1
                        print(
                            f"清理无信息沙箱: {session_dir.name} (年龄 {age_hours:.1f} 小时)"
                        )

        # 更新最后清理时间
        _last_cleanup_time = time.time()
        if cleaned_count > 0:
            print(f"清理完成，共清理 {cleaned_count} 个沙箱目录")
        else:
            print("未发现过期的沙箱目录")

    def __enter__(self):
        """上下文管理器入口"""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        # 可选：自动清理（基于配置）
        # 检查配置中是否有自动清理设置
        print(
            f"检查自动清理设置: {self.config.sandbox.local.get('auto_cleanup_hours')}"
        )
        auto_clean = None
        if hasattr(self.config.sandbox, "local") and isinstance(
            self.config.sandbox.local, dict
        ):
            auto_clean = self.config.sandbox.local.get("auto_cleanup_hours")
        if auto_clean:
            self.cleanup(max_age_hours=auto_clean)
