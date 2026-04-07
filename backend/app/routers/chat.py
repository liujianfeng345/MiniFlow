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

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)


class ChatRequest(BaseModel):
    """聊天请求模型"""

    message: str
    session_id: Optional[str] = None
    stream: Optional[bool] = False
    skill_selection: Optional[str] = None  # "auto" 或具体的技能名称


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
            f"处理聊天请求: session_id={session_id}, message={request.message[:100]}, skill_selection={request.skill_selection}"
        )
        result = agent.invoke(
            input_text=request.message,
            session_id=session_id,
            skill_selection=request.skill_selection,
        )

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
    agent = get_agent()
    session_id = request.session_id or str(uuid.uuid4())

    logger.info(
        f"处理流式聊天请求: session_id={session_id}, message={request.message[:100]}, skill_selection={request.skill_selection}"
    )

    async def event_generator():
        try:
            # 使用真正的流式方法
            async for event in agent.stream(
                input_text=request.message,
                session_id=session_id,
                skill_selection=request.skill_selection,
            ):
                event_type = event.get("type")
                content = event.get("content")
                done = event.get("done", False)

                # 根据事件类型构建 SSE 数据
                sse_data = {
                    "type": event_type,
                    "content": content,
                    "session_id": session_id,
                    "done": done,
                }

                # 兼容前端格式（保留 chunk 字段用于文本事件）
                if event_type == "text":
                    sse_data["chunk"] = content
                elif event_type == "complete":
                    # 完成事件包含最终响应和工具调用
                    if isinstance(content, dict):
                        sse_data["response"] = content.get("response", "")
                        sse_data["tool_calls"] = content.get("tool_calls", [])
                        sse_data["chunk"] = ""

                yield f"data: {json.dumps(sse_data, ensure_ascii=False)}\n\n"

                # 如果是完成事件，结束流
                if done:
                    break

        except Exception as e:
            logger.error(f"流式处理失败: {str(e)}", exc_info=True)
            # 发送错误事件
            error_data = {
                "type": "error",
                "content": f"流式处理失败: {str(e)}",
                "session_id": session_id,
                "done": True,
            }
            yield f"data: {json.dumps(error_data, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
