"""文件上传路由"""

import os
import uuid
from typing import List, Optional
from fastapi import APIRouter, File, UploadFile, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.config.config import load_config
from backend.sandbox.local_sandbox import LocalSandbox


class UploadResponse(BaseModel):
    """上传响应模型"""

    success: bool
    session_id: str
    files: List[str] = []
    message: str = ""


# 创建路由
router = APIRouter(prefix="/upload", tags=["upload"])


@router.post("/", response_model=UploadResponse)
async def upload_files(
    session_id: Optional[str] = Query(None, description="会话ID，如未提供将自动生成"),
    files: List[UploadFile] = File(..., description="要上传的文件列表"),
):
    """上传文件到沙箱工作空间"""
    try:
        print(f"上传文件请求: session_id={session_id}, files={files}")
        config = load_config()

        # 生成或使用提供的会话ID
        if not session_id:
            session_id = str(uuid.uuid4())

        # 初始化沙箱（如果启用）
        sandbox = None
        if config.sandbox.mode == "local":
            sandbox = LocalSandbox(session_id=session_id)

        uploaded_files = []

        for file in files:
            # 检查文件名是否存在
            filename = file.filename
            if not filename:
                raise HTTPException(status_code=400, detail="文件名不能为空")

            # 确保filename是字符串类型
            filename_str = str(filename)

            # 检查文件大小
            content = await file.read()
            max_size = config.tools.file.get("max_file_size_mb", 10) * 1024 * 1024
            if len(content) > max_size:
                raise HTTPException(
                    status_code=400, detail=f"文件 {filename_str} 超过最大大小限制"
                )

            # 检查文件扩展名
            allowed_extensions = config.tools.file.get(
                "allowed_extensions", [".txt", ".md", ".py", ".json", ".yaml", ".yml"]
            )
            file_ext = os.path.splitext(filename_str)[1].lower()
            if file_ext not in allowed_extensions:
                raise HTTPException(
                    status_code=400,
                    detail=f"文件类型 {file_ext} 不允许。允许的类型: {allowed_extensions}",
                )

            # 确定保存路径
            if sandbox:
                save_path = sandbox.resolve_path(filename_str)
            else:
                # 使用全局工作空间
                workspace_root = config.sandbox.workspace_root
                os.makedirs(workspace_root, exist_ok=True)
                save_path = os.path.join(workspace_root, filename_str)

            # 确保目录存在
            os.makedirs(os.path.dirname(save_path), exist_ok=True)

            # 保存文件
            with open(save_path, "wb") as f:
                f.write(content)

            uploaded_files.append(filename_str)

        response = UploadResponse(
            success=True,
            session_id=session_id,
            files=uploaded_files,
            message=f"成功上传 {len(uploaded_files)} 个文件",
        )

        return response

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"文件上传失败: {str(e)}")
