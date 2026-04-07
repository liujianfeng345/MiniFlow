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
        skills_to_use = []

        if skill_selection == "auto":
            # 自动选择最匹配的技能
            # 从最后一条用户消息中提取文本
            user_messages = [msg for msg in messages if hasattr(msg, "content")]
            if user_messages:
                last_user_message = user_messages[-1]
                # 提取消息内容（处理字符串或列表类型）
                content = last_user_message.content
                if isinstance(content, str):
                    user_input_text = content
                elif isinstance(content, list):
                    # 提取第一个文本元素
                    text_parts = []
                    for item in content:
                        if isinstance(item, str):
                            text_parts.append(item)
                        elif isinstance(item, dict) and "text" in item:
                            text_parts.append(item["text"])
                        elif isinstance(item, dict) and "content" in item:
                            text_parts.append(item["content"])
                    user_input_text = " ".join(text_parts) if text_parts else ""
                else:
                    user_input_text = str(content)

                if user_input_text:
                    best_skill = self.skill_loader.find_best_matching_skill(
                        user_input_text
                    )
                    if best_skill:
                        skill = self.skill_loader.get_skill(best_skill)
                        if skill:
                            skills_to_use = [skill]
        elif skill_selection:
            # 使用指定的技能
            skill = self.skill_loader.get_skill(skill_selection)
            if skill:
                skills_to_use = [skill]
        else:
            # 未指定技能选择，使用所有技能（向后兼容）
            skills_to_use = list(self.skill_loader.skills.values())

        if not skills_to_use:
            return messages

        # 构建技能提示词
        skill_prompts = []
        for skill in skills_to_use:
            skill_prompts.append(f"## {skill.name}")
            skill_prompts.append(f"分类: {skill.category}")
            skill_prompts.append(f"描述: {skill.description}")
            skill_prompts.append("")
            skill_prompts.append(skill.content)
            skill_prompts.append("---")

        skill_prompts_text = "\n".join(skill_prompts)

        # 创建技能系统消息
        if skill_selection == "auto" and skills_to_use:
            skill_name = skills_to_use[0].name
            skill_system_content = f"""# 技能选择：{skill_name}

根据您的请求，已自动选择最相关的技能。

{skill_prompts_text}

请使用此技能指导您的工作。"""
        elif skill_selection:
            skill_system_content = f"""# 技能选择：{skill_selection}

用户选择了此技能。

{skill_prompts_text}

请使用此技能指导您的工作。"""
        else:
            skill_system_content = f"""# 可用技能

以下是你可以使用的技能。这些技能提供了专业领域的指导和最佳实践。

{skill_prompts_text}

请根据用户请求选择最相关的技能来指导你的工作。"""

        skill_system_message = SystemMessage(content=skill_system_content)

        # 总是在消息列表开头添加技能系统消息
        # 这样确保技能信息总是可用
        return [skill_system_message] + messages
