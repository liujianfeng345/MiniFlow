"""记忆路由"""

from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.memory.vector_memory import VectorMemory
from backend.config.config import load_config


class MemoryItem(BaseModel):
    """记忆项模型"""

    id: str
    text: str
    metadata: dict = {}
    distance: Optional[float] = None


class MemoryResponse(BaseModel):
    """记忆响应模型"""

    session_id: str
    memories: List[MemoryItem]
    count: int


class MemoryQuery(BaseModel):
    """记忆查询模型"""

    query: str
    top_k: Optional[int] = 5
    session_id: Optional[str] = None


# 创建路由
router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("/{session_id}", response_model=MemoryResponse)
async def get_session_memories(session_id: str, limit: int = 50):
    """获取指定会话的所有记忆"""
    try:
        config = load_config()
        if not config.memory.enabled:
            raise HTTPException(status_code=400, detail="记忆系统未启用")

        memory = VectorMemory(session_id=session_id)
        memories_data = memory.get_session_memories(limit=limit)

        memories = []
        for mem in memories_data:
            memory_item = MemoryItem(
                id=mem.get("id", ""),
                text=mem.get("text", ""),
                metadata=mem.get("metadata", {}),
                distance=None,
            )
            memories.append(memory_item)

        return MemoryResponse(
            session_id=session_id, memories=memories, count=len(memories)
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取记忆失败: {str(e)}")


@router.post("/search", response_model=MemoryResponse)
async def search_memories(query: MemoryQuery):
    """搜索相关记忆"""
    try:
        config = load_config()
        if not config.memory.enabled:
            raise HTTPException(status_code=400, detail="记忆系统未启用")

        memory = VectorMemory(session_id=query.session_id)
        results = memory.search(query=query.query, top_k=query.top_k)

        memories = []
        for mem in results:
            memory_item = MemoryItem(
                id=mem.get("id", ""),
                text=mem.get("text", ""),
                metadata=mem.get("metadata", {}),
                distance=mem.get("distance"),
            )
            memories.append(memory_item)

        session_id = query.session_id or memory.session_id

        return MemoryResponse(
            session_id=session_id, memories=memories, count=len(memories)
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索记忆失败: {str(e)}")


@router.delete("/{session_id}")
async def clear_session_memories(session_id: str):
    """清除指定会话的所有记忆"""
    try:
        config = load_config()
        if not config.memory.enabled:
            raise HTTPException(status_code=400, detail="记忆系统未启用")

        memory = VectorMemory(session_id=session_id)
        memory.clear_session()

        return {"success": True, "message": f"会话 {session_id} 的记忆已清除"}

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"清除记忆失败: {str(e)}")
