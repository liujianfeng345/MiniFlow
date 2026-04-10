from typing import List, Optional, Dict, Any
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage

from backend.skills.loader import SkillLoader
from backend.agents.state import AgentState


class SkillIntegrator:
    """技能集成器"""

    def __init__(
        self, skill_loader: Optional[SkillLoader] = None, skills_enabled: bool = True
    ):
        self.skill_loader = skill_loader
        self.skills_enabled = skills_enabled

    def prepare_messages_with_skills(self, state: AgentState) -> List[BaseMessage]:
        """准备包含技能提示词的消息列表"""
        messages = state["messages"]
        context = state.get("context", {})
        skill_selection = context.get("skill_selection")

        if not self.skills_enabled or not self.skill_loader:
            return messages

        # 确定要使用的技能
        skills_to_use = self._determine_skills_to_use(skill_selection, messages)

        if not skills_to_use:
            return messages

        # 构建技能提示词
        skill_prompts_text = self._build_skill_prompts(skills_to_use)

        # 创建技能系统消息
        skill_system_content = self._create_skill_system_content(
            skill_selection, skills_to_use, skill_prompts_text
        )
        skill_system_message = SystemMessage(content=skill_system_content)

        # 总是在消息列表开头添加技能系统消息
        # 这样确保技能信息总是可用
        return [skill_system_message] + messages

    def _determine_skills_to_use(
        self, skill_selection: Optional[str], messages: List[BaseMessage]
    ) -> List[Any]:
        """确定要使用的技能列表"""
        if skill_selection == "auto":
            return self._auto_select_skill(messages)
        elif skill_selection:
            return self._select_specified_skill(skill_selection)
        else:
            return self._use_all_skills()

    def _auto_select_skill(self, messages: List[BaseMessage]) -> List[Any]:
        """自动选择最匹配的技能"""
        if self.skill_loader is None:
            return []
        user_input_text = self._extract_user_input_text(messages)
        if not user_input_text:
            return []

        best_skill = self.skill_loader.find_best_matching_skill(user_input_text)
        if best_skill:
            skill = self.skill_loader.get_skill(best_skill)
            return [skill] if skill else []
        return []

    def _extract_user_input_text(self, messages: List[BaseMessage]) -> str:
        """从消息列表中提取用户输入文本"""
        user_messages = [msg for msg in messages if hasattr(msg, "content")]
        if not user_messages:
            return ""

        last_user_message = user_messages[-1]
        content = last_user_message.content

        if isinstance(content, str):
            return content
        elif isinstance(content, list):
            return self._extract_text_from_list_content(content)
        else:
            return str(content)

    def _extract_text_from_list_content(self, content: List[Any]) -> str:
        """从列表类型的内容中提取文本"""
        text_parts = []
        for item in content:
            if isinstance(item, str):
                text_parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                text_parts.append(item["text"])
            elif isinstance(item, dict) and "content" in item:
                text_parts.append(item["content"])

        return " ".join(text_parts) if text_parts else ""

    def _select_specified_skill(self, skill_selection: str) -> List[Any]:
        """选择指定的技能"""
        if self.skill_loader is None:
            return []
        skill = self.skill_loader.get_skill(skill_selection)
        return [skill] if skill else []

    def _use_all_skills(self) -> List[Any]:
        """使用所有技能"""
        if self.skill_loader is None:
            return []
        return list(self.skill_loader.skills.values())  # type: ignore

    def _build_skill_prompts(self, skills_to_use: List[Any]) -> str:
        """构建技能提示词文本"""
        skill_prompts = []
        for skill in skills_to_use:
            skill_prompts.append(f"## {skill.name}")
            skill_prompts.append(f"分类: {skill.category}")
            skill_prompts.append(f"描述: {skill.description}")
            skill_prompts.append("")
            skill_prompts.append(skill.content)
            skill_prompts.append("---")

        return "\n".join(skill_prompts)

    def _create_skill_system_content(
        self,
        skill_selection: Optional[str],
        skills_to_use: List[Any],
        skill_prompts_text: str,
    ) -> str:
        """创建技能系统消息内容"""
        if skill_selection == "auto" and skills_to_use:
            skill_name = skills_to_use[0].name
            return f"""# 技能选择：{skill_name}

根据您的请求，已自动选择最相关的技能。

{skill_prompts_text}

请使用此技能指导您的工作。"""
        elif skill_selection:
            return f"""# 技能选择：{skill_selection}

用户选择了此技能。

{skill_prompts_text}

请使用此技能指导您的工作。"""
        else:
            return f"""# 可用技能

以下是你可以使用的技能。这些技能提供了专业领域的指导和最佳实践。

{skill_prompts_text}

请根据用户请求选择最相关的技能来指导你的工作。"""
