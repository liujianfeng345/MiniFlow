"""向量记忆模块，使用 ChromaDB 存储对话历史"""

import json
from typing import List, Dict, Any, Optional
from datetime import datetime
import uuid

import chromadb
from chromadb.config import Settings
from backend.config.config import load_config


class VectorMemory:
    """向量记忆类，使用 ChromaDB 存储对话 embedding"""

    def __init__(self, session_id: Optional[str] = None):
        """初始化向量记忆

        Args:
            session_id: 会话ID，如果为None则创建新的会话
        """
        self.config = load_config()

        # 生成或使用提供的会话ID
        self.session_id = session_id or str(uuid.uuid4())

        # 初始化 ChromaDB 客户端
        storage_path = "./chroma_db"  # 默认路径
        self.client = chromadb.PersistentClient(
            path=storage_path, settings=Settings(anonymized_telemetry=False)
        )

        # 获取集合名称
        collection_name = self.config.memory.collection_name

        # 获取或创建集合
        try:
            self.collection = self.client.get_collection(collection_name)
        except:
            # 集合不存在，创建新的
            self.collection = self.client.create_collection(
                name=collection_name, metadata={"description": "MiniFlow Agent Memory"}
            )

        # 初始化 embedding 模型
        self._init_embedding_model()

    def _init_embedding_model(self):
        """初始化 embedding 模型"""
        # 使用 ChromaDB 默认的 embedding 函数
        # ChromaDB 默认使用 sentence-transformers/all-MiniLM-L6-v2
        self.embeddings = None
        self.embedding_function = None

    def add(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        document_id: Optional[str] = None,
    ) -> str:
        """添加文本到记忆

        Args:
            text: 要记忆的文本
            metadata: 附加元数据
            document_id: 可选的文档ID，如果为None则自动生成

        Returns:
            存储的文档ID
        """
        # 生成文档ID
        doc_id = document_id or str(uuid.uuid4())

        # 准备元数据
        if metadata is None:
            metadata = {}

        # 添加标准字段
        metadata.update(
            {
                "session_id": self.session_id,
                "timestamp": datetime.now().isoformat(),
                "type": "memory",
            }
        )

        # 添加到 ChromaDB
        self.collection.add(documents=[text], metadatas=[metadata], ids=[doc_id])

        return doc_id

    def search(
        self,
        query: str,
        top_k: Optional[int] = None,
        filter_metadata: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """搜索相关记忆

        Args:
            query: 查询文本
            top_k: 返回结果数量，默认使用配置中的 top_k
            filter_metadata: 过滤元数据

        Returns:
            相关记忆列表，每个元素包含 text, metadata, distance
        """
        # 确定 top_k 值
        if top_k is None:
            top_k = self.config.memory.top_k

        # 准备过滤条件
        filters = {}
        if filter_metadata:
            filters = filter_metadata

        # 添加会话过滤（如果指定）
        if self.session_id:
            filters["session_id"] = self.session_id

        # 确保 top_k 是整数
        n_results = int(top_k) if top_k is not None else self.config.memory.top_k

        # 执行查询
        results = self.collection.query(
            query_texts=[query], n_results=n_results, where=filters if filters else None
        )

        # 格式化结果
        memories = []
        if results["documents"] and len(results["documents"]) > 0:
            for i in range(len(results["documents"][0])):
                memory = {
                    "text": results["documents"][0][i],
                    "metadata": results["metadatas"][0][i]
                    if results["metadatas"]
                    else {},
                    "distance": results["distances"][0][i]
                    if results["distances"]
                    else 0.0,
                    "id": results["ids"][0][i] if results["ids"] else None,
                }
                memories.append(memory)

        return memories

    def add_conversation_turn(
        self,
        user_input: str,
        agent_response: str,
        tools_used: Optional[List[str]] = None,
        additional_metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """添加对话轮次到记忆

        Args:
            user_input: 用户输入
            agent_response: Agent响应
            tools_used: 使用的工具列表
            additional_metadata: 附加元数据

        Returns:
            存储的文档ID
        """
        # 构建记忆文本
        memory_text = f"用户: {user_input}\n助手: {agent_response}"

        # 准备元数据
        metadata = {
            "user_input": user_input,
            "agent_response": agent_response,
            "type": "conversation_turn",
        }

        if tools_used:
            metadata["tools_used"] = json.dumps(tools_used)

        if additional_metadata:
            metadata.update(additional_metadata)

        return self.add(memory_text, metadata)

    def get_session_memories(self, limit: int = 50) -> List[Dict[str, Any]]:
        """获取当前会话的所有记忆

        Args:
            limit: 返回的最大数量

        Returns:
            记忆列表
        """
        results = self.collection.get(
            where={"session_id": self.session_id},
            limit=limit,
            include=["documents", "metadatas"],
        )

        memories = []
        if results["documents"]:
            for i in range(len(results["documents"])):
                memory = {
                    "text": results["documents"][i],
                    "metadata": results["metadatas"][i] if results["metadatas"] else {},
                    "id": results["ids"][i] if results["ids"] else None,
                }
                memories.append(memory)

        # 按时间戳排序（最新的在前）
        memories.sort(key=lambda x: x["metadata"].get("timestamp", ""), reverse=True)

        return memories

    def clear_session(self):
        """清除当前会话的所有记忆"""
        self.collection.delete(where={"session_id": self.session_id})

    def clear_all(self):
        """清除所有记忆（谨慎使用）"""
        self.collection.delete()


# 异步版本的内存中间件
class MemoryMiddleware:
    """内存中间件，用于 LangGraph 工作流"""

    def __init__(self, memory: VectorMemory):
        self.memory = memory

    async def add_memory_async(
        self, text: str, metadata: Optional[Dict[str, Any]] = None
    ) -> str:
        """异步添加记忆"""
        # 在实际实现中，这里可以运行在单独的线程中
        return self.memory.add(text, metadata)

    async def search_memory_async(
        self, query: str, top_k: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """异步搜索记忆"""
        return self.memory.search(query, top_k)
