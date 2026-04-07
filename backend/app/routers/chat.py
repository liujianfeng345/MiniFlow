"""聊天路由"""

import json
import uuid
import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.agents.lead_agent import LeadAgent
from backend.config.config import load_config

logger = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    """聊天请求模型"""

    message: str
    session_id: Optional[str] = None
    stream: Optional[bool] = False


class ChatResponse(BaseModel):
    """聊天响应模型"""

    response: str
    session_id: str
    tool_calls: list = []
    memory_used: bool = False


# 创建路由
router = APIRouter(prefix="/chat", tags=["chat"])

# 全局 Agent 实例（单例）
_agent_instance = None


def get_agent():
    """获取全局 Agent 实例（懒加载）"""
    global _agent_instance
    if _agent_instance is None:
        config = load_config()
        _agent_instance = LeadAgent()
    return _agent_instance


@router.post("/", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """处理聊天请求"""
    try:
        agent = get_agent()

        # 生成或使用提供的会话ID
        session_id = request.session_id or str(uuid.uuid4())

        # 调用 Agent
        logger.info(
            f"处理聊天请求: session_id={session_id}, message={request.message[:100]}"
        )
        result = agent.invoke(input_text=request.message, session_id=session_id)

        # 构建响应
        response = ChatResponse(
            response=result.get("response", "未生成响应"),
            session_id=session_id,
            tool_calls=result.get("tool_calls", []),
            memory_used=agent.memory_enabled,
        )

        logger.info(
            f"聊天请求处理完成: session_id={session_id}, 响应长度={len(response.response)}"
        )
        return response

    except Exception as e:
        logger.error(f"Agent 处理失败: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Agent 处理失败: {str(e)}")


@router.post("/stream")
async def chat_stream(request: ChatRequest):
    """流式聊天端点（SSE）"""
    # 注意：当前 LeadAgent 的 stream 方法未实现
    # 这里返回一个简单的模拟流式响应

    agent = get_agent()
    session_id = request.session_id or str(uuid.uuid4())

    async def event_generator():
        # 模拟流式响应
        result = agent.invoke(input_text=request.message, session_id=session_id)

        response_text = result.get("response", "未生成响应")

        # 将响应分块发送
        chunk_size = 20
        for i in range(0, len(response_text), chunk_size):
            chunk = response_text[i : i + chunk_size]
            data = {"chunk": chunk, "session_id": session_id, "done": False}
            yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

        # 发送完成信号
        data = {
            "chunk": "",
            "session_id": session_id,
            "done": True,
            "tool_calls": result.get("tool_calls", []),
        }
        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
