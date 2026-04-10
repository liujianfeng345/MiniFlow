"""对话总结中间件，用于管理长对话上下文"""

import logging
from typing import List, Dict, Any, Optional, cast
import tiktoken
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.language_models import BaseChatModel

from backend.agents.state import AgentState

logger = logging.getLogger(__name__)


class SummaryMiddleware:
    """对话总结中间件，防止上下文窗口溢出"""

    def __init__(
        self,
        llm: Optional[BaseChatModel] = None,
        max_messages: int = 20,
        max_tokens: Optional[int] = None,
        summary_model: Optional[str] = None,
        summary_temperature: float = 0.1,
        token_count_model: str = "gpt-3.5-turbo",
    ):
        """初始化总结中间件

        Args:
            llm: 用于生成摘要的LLM实例，如果为None则使用默认配置创建
            max_messages: 触发总结的最大消息数量
            max_tokens: 触发总结的最大token数量（暂未实现）
            summary_model: 摘要生成使用的模型（如果与主模型不同）
            summary_temperature: 摘要生成的temperature
            token_count_model: 用于token计数的模型名称（tiktoken编码）
        """
        self.llm = llm
        self.max_messages = max_messages
        self.max_tokens = max_tokens
        self.summary_model = summary_model
        self.summary_temperature = summary_temperature
        self.token_count_model = token_count_model
        self._encoding = None  # 懒加载编码

        # 用于跟踪是否已经添加过摘要消息
        self.has_summary_in_context = False

    def _get_encoding(self):
        """获取tiktoken编码（懒加载）"""
        if self._encoding is None:
            try:
                self._encoding = tiktoken.encoding_for_model(self.token_count_model)
            except KeyError:
                logger.warning(
                    f"未知的token计数模型{self.token_count_model}，回退到cl100k_base编码"
                )
                self._encoding = tiktoken.get_encoding("cl100k_base")
        return self._encoding

    def _count_tokens(self, messages: List[BaseMessage]) -> int:
        """计算消息列表的总token数"""
        encoding = self._get_encoding()
        total_tokens = 0
        for msg in messages:
            content = str(msg.content)
            total_tokens += len(encoding.encode(content))
            total_tokens += 4  # 每条消息的额外token（角色等）
        return total_tokens

    def maybe_summarize(self, state: AgentState) -> AgentState:
        """检查并执行对话总结

        Args:
            state: Agent状态

        Returns:
            可能修改后的状态
        """
        messages = state.get("messages", [])
        if not messages:
            return state

        # 检查是否需要总结
        if not self._needs_summarization(messages):
            return state

        logger.info(f"对话历史过长（{len(messages)}条消息），触发总结机制")

        try:
            # 执行总结
            summarized_messages = self._summarize_messages(messages)

            # 更新状态
            new_state = state.copy()
            new_state["messages"] = summarized_messages

            # 记录总结操作
            if "context" not in new_state:
                new_state["context"] = {}
            new_state["context"]["summarized"] = True
            new_state["context"]["original_message_count"] = len(messages)
            new_state["context"]["summarized_message_count"] = len(summarized_messages)

            logger.info(
                f"对话总结完成：{len(messages)} -> {len(summarized_messages)} 条消息"
            )
            return cast(AgentState, new_state)

        except Exception as e:
            logger.error(f"对话总结失败: {e}")
            # 总结失败时，采用简单的截断策略作为后备方案
            return self._fallback_truncate(state)

    def _needs_summarization(self, messages: List[BaseMessage]) -> bool:
        """检查是否需要执行总结

        Args:
            messages: 消息列表

        Returns:
            如果需要总结返回True
        """
        # 基于消息数量的检查

        print("len(messages)", len(messages))

        if len(messages) > self.max_messages:
            return True

        # 基于token数量的检查
        if self.max_tokens:
            token_count = self._count_tokens(messages)
            if token_count > self.max_tokens:
                logger.info(
                    f"对话历史token数超出限制：{token_count} > {self.max_tokens}，触发总结"
                )
                return True

        return False

    def _summarize_messages(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """总结消息列表

        策略：
        1. 保留最近的重要消息（最近5条用户-AI对话）
        2. 将较早的对话总结为摘要
        3. 保持系统消息和工具消息的完整性

        Args:
            messages: 原始消息列表

        Returns:
            总结后的消息列表
        """
        if len(messages) <= self.max_messages:
            return messages

        # 分离系统消息和对话消息
        system_messages = []
        conversation_messages = []

        for msg in messages:
            if isinstance(msg, SystemMessage):
                system_messages.append(msg)
            else:
                conversation_messages.append(msg)

        # 确定保留的对话消息数量（保留最近的）
        keep_count = min(10, len(conversation_messages) // 2)  # 至少保留最近10条或一半
        if keep_count < 4:  # 确保至少保留2轮对话（用户+AI各2条）
            keep_count = 4

        # 分割消息：保留最近的消息，总结较早的消息
        recent_messages = conversation_messages[-keep_count:]
        older_messages = conversation_messages[:-keep_count]

        if not older_messages:
            # 没有需要总结的旧消息
            return system_messages + recent_messages

        # 生成旧消息的摘要
        summary_text = self._generate_summary(older_messages)
        summary_message = SystemMessage(
            content=f"# 对话摘要\n\n以下是之前对话的摘要：\n\n{summary_text}"
        )

        # 构建新的消息列表：系统消息 + 摘要 + 最近消息
        new_messages = system_messages + [summary_message] + recent_messages

        return new_messages

    def _generate_summary(self, messages: List[BaseMessage]) -> str:
        """使用LLM生成对话摘要

        Args:
            messages: 需要总结的消息列表

        Returns:
            生成的摘要文本
        """
        if not self.llm:
            # 如果没有LLM，生成简单摘要
            return self._generate_simple_summary(messages)

        # 格式化消息用于总结
        formatted_conversation = self._format_messages_for_summary(messages)

        # 构建总结提示词
        summary_prompt = f"""请总结以下对话历史，提取关键信息、决策和行动。

对话历史：
{formatted_conversation}

请生成简洁的摘要，包括：
1. 讨论的主要话题
2. 做出的关键决策
3. 执行的行动或工具调用
4. 重要的事实或信息

摘要："""

        try:
            # 调用LLM生成摘要
            from langchain_core.messages import HumanMessage

            response = self.llm.invoke([HumanMessage(content=summary_prompt)])
            content = response.content if hasattr(response, "content") else response

            # 处理可能的列表类型内容（多模态消息）
            if isinstance(content, list):
                # 提取所有文本部分
                text_parts = []
                for item in content:
                    if isinstance(item, str):
                        text_parts.append(item)
                    elif isinstance(item, dict) and "text" in item:
                        text_parts.append(item["text"])
                    elif isinstance(item, dict) and "content" in item:
                        text_parts.append(item["content"])
                    else:
                        text_parts.append(str(item))
                summary = " ".join(text_parts)
            else:
                summary = str(content)

            # 确保摘要不是空字符串
            if not summary or summary.strip() == "":
                summary = self._generate_simple_summary(messages)

            return summary.strip()

        except Exception as e:
            logger.error(f"LLM摘要生成失败: {e}")
            # 回退到简单摘要
            return self._generate_simple_summary(messages)

    def _generate_simple_summary(self, messages: List[BaseMessage]) -> str:
        """生成简单摘要（LLM不可用时使用）

        Args:
            messages: 需要总结的消息列表

        Returns:
            简单摘要文本
        """
        # 提取关键信息
        user_count = sum(1 for msg in messages if isinstance(msg, HumanMessage))
        ai_count = sum(1 for msg in messages if isinstance(msg, AIMessage))

        # 提取最近的一些对话内容
        recent_content = []
        for msg in messages[-6:]:  # 最近6条消息
            if isinstance(msg, HumanMessage):
                recent_content.append(
                    f"用户: {self._truncate_text(str(msg.content), 100)}"
                )
            elif isinstance(msg, AIMessage):
                recent_content.append(
                    f"助手: {self._truncate_text(str(msg.content), 100)}"
                )

        summary = f"包含 {user_count} 条用户消息和 {ai_count} 条助手消息。"
        if recent_content:
            summary += f"\n\n最近对话片段：\n" + "\n".join(recent_content[-4:])

        return summary

    def _format_messages_for_summary(self, messages: List[BaseMessage]) -> str:
        """格式化消息用于总结提示词

        Args:
            messages: 消息列表

        Returns:
            格式化的对话文本
        """
        formatted = []
        for i, msg in enumerate(messages):
            if isinstance(msg, HumanMessage):
                role = "用户"
            elif isinstance(msg, AIMessage):
                role = "助手"
            elif isinstance(msg, SystemMessage):
                role = "系统"
            else:
                role = "未知"

            content = str(msg.content)
            # 截断过长的内容
            if len(content) > 500:
                content = content[:500] + "..."

            formatted.append(f"{i + 1}. [{role}] {content}")

        return "\n".join(formatted)

    def _truncate_text(self, text: str, max_length: int) -> str:
        """截断文本到指定长度

        Args:
            text: 原始文本
            max_length: 最大长度

        Returns:
            截断后的文本
        """
        if len(text) <= max_length:
            return text
        return text[:max_length] + "..."

    def _fallback_truncate(self, state: AgentState) -> AgentState:
        """后备方案：简单截断消息

        Args:
            state: Agent状态

        Returns:
            修改后的状态
        """
        messages = state.get("messages", [])
        if len(messages) <= self.max_messages:
            return state

        # 计算需要保留的消息数量
        # 保留系统消息和最近的一些对话
        system_messages = [msg for msg in messages if isinstance(msg, SystemMessage)]
        other_messages = [msg for msg in messages if not isinstance(msg, SystemMessage)]

        # 保留最近的其他消息
        keep_other = max(
            self.max_messages - len(system_messages), 8
        )  # 至少保留8条非系统消息
        if len(other_messages) > keep_other:
            truncated_other = other_messages[-keep_other:]
        else:
            truncated_other = other_messages

        new_messages = system_messages + truncated_other

        new_state = state.copy()
        new_state["messages"] = new_messages

        logger.info(f"后备截断：{len(messages)} -> {len(new_messages)} 条消息")

        return new_state
