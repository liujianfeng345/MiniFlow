"""技能加载器，解析 SKILL.md 文件"""

import os
import re
import yaml
from pathlib import Path
from typing import Dict, List, Optional, Any
from backend.config.config import load_config


class Skill:
    """技能类"""

    def __init__(
        self, name: str, metadata: Dict[str, Any], content: str, skill_dir: str
    ):
        self.name = name
        self.metadata = metadata
        self.content = content
        self.skill_dir = skill_dir

    @property
    def description(self) -> str:
        """技能描述"""
        return self.metadata.get("description", "")

    @property
    def category(self) -> str:
        """技能分类"""
        return self.metadata.get("category", "general")

    @property
    def prompt(self) -> str:
        """技能提示词（Markdown 内容）"""
        return self.content

    def __repr__(self) -> str:
        return f"Skill(name='{self.name}', category='{self.category}')"


class SkillLoader:
    """技能加载器"""

    def __init__(self, skills_dir: Optional[str] = None):
        self.config = load_config()
        self.skills_dir = skills_dir or self.config.skills.skills_dir
        self.skills: Dict[str, Skill] = {}

    def load_all_skills(self) -> Dict[str, Skill]:
        """加载所有技能"""
        skills_path = Path(self.skills_dir)
        if not skills_path.exists():
            print(f"警告: 技能目录不存在: {skills_path}")
            return {}

        self.skills = {}

        # 遍历技能目录
        for skill_dir in skills_path.iterdir():
            if skill_dir.is_dir():
                skill_file = skill_dir / "SKILL.md"
                if skill_file.exists():
                    try:
                        skill = self._load_skill(skill_dir.name, skill_file)
                        self.skills[skill.name] = skill
                    except Exception as e:
                        print(f"警告: 加载技能 '{skill_dir.name}' 失败: {e}")

        print(f"已加载 {len(self.skills)} 个技能")
        return self.skills

    def _load_skill(self, skill_name: str, skill_file: Path) -> Skill:
        """加载单个技能文件"""
        content = skill_file.read_text(encoding="utf-8")

        # 解析 frontmatter (YAML 格式，以 --- 分隔)
        metadata = {}
        skill_content = content

        # 检查是否有 frontmatter
        if content.startswith("---"):
            parts = re.split(r"^---\s*$", content, 2, flags=re.MULTILINE)
            if len(parts) >= 3:
                frontmatter_text = parts[1].strip()
                skill_content = parts[2].strip()

                try:
                    metadata = yaml.safe_load(frontmatter_text)
                    if metadata is None:
                        metadata = {}
                except yaml.YAMLError as e:
                    print(f"警告: 技能 '{skill_name}' 的 frontmatter 解析失败: {e}")
                    metadata = {}

        # 确保有基本元数据
        if "name" not in metadata:
            metadata["name"] = skill_name
        if "description" not in metadata:
            metadata["description"] = skill_content[:100] + "..."
        if "category" not in metadata:
            metadata["category"] = "general"

        return Skill(
            name=skill_name,
            metadata=metadata,
            content=skill_content,
            skill_dir=str(skill_file.parent),
        )

    def get_skill(self, skill_name: str) -> Optional[Skill]:
        """获取指定技能"""
        if not self.skills:
            self.load_all_skills()
        return self.skills.get(skill_name)

    def get_skills_by_category(self, category: str) -> List[Skill]:
        """按分类获取技能"""
        if not self.skills:
            self.load_all_skills()
        return [skill for skill in self.skills.values() if skill.category == category]

    def get_skill_prompts(self) -> str:
        """获取所有技能的提示词（合并）"""
        if not self.skills:
            self.load_all_skills()

        if not self.skills:
            return ""

        prompts = ["# 可用技能"]
        for skill in self.skills.values():
            prompts.append(f"## {skill.name}")
            prompts.append(f"分类: {skill.category}")
            prompts.append(f"描述: {skill.description}")
            prompts.append("")
            prompts.append(skill.content)
            prompts.append("---")

        return "\n".join(prompts)

    def get_skill_names(self) -> List[str]:
        """获取所有技能名称"""
        if not self.skills:
            self.load_all_skills()
        return list(self.skills.keys())
