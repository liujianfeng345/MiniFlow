"""技能路由"""

from typing import List
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.skills.loader import SkillLoader
from backend.config.config import load_config


class SkillInfo(BaseModel):
    """技能信息模型"""

    name: str
    description: str
    enabled: bool
    metadata: dict = {}


class SkillsResponse(BaseModel):
    """技能响应模型"""

    skills: List[SkillInfo]
    count: int


# 创建路由
router = APIRouter(prefix="/skills", tags=["skills"])

# 全局技能加载器实例
_skill_loader = None


def get_skill_loader():
    """获取技能加载器实例"""
    global _skill_loader
    if _skill_loader is None:
        config = load_config()
        if config.skills.enabled:
            _skill_loader = SkillLoader()
            try:
                _skill_loader.load_all_skills()
            except Exception as e:
                print(f"警告: 加载技能失败: {e}")
                _skill_loader = None
    return _skill_loader


@router.get("/", response_model=SkillsResponse)
async def list_skills():
    """获取所有可用技能"""
    skill_loader = get_skill_loader()

    if not skill_loader:
        return SkillsResponse(skills=[], count=0)

    skills = []
    for skill_name, skill_data in skill_loader.skills.items():
        skill_info = SkillInfo(
            name=skill_name,
            description=skill_data.description,
            enabled=skill_data.metadata.get("enabled", True),
            metadata={
                "tags": skill_data.metadata.get("tags", []),
                "version": skill_data.metadata.get("version", "1.0"),
                "author": skill_data.metadata.get("author", ""),
            },
        )
        skills.append(skill_info)

    return SkillsResponse(skills=skills, count=len(skills))


@router.get("/{skill_name}")
async def get_skill(skill_name: str):
    """获取特定技能的详细信息"""
    skill_loader = get_skill_loader()

    if not skill_loader:
        raise HTTPException(status_code=404, detail="技能系统未启用")

    if skill_name not in skill_loader.skills:
        raise HTTPException(status_code=404, detail=f"技能 '{skill_name}' 不存在")

    skill_data = skill_loader.skills[skill_name]

    return {
        "name": skill_name,
        "description": skill_data.description,
        "content": skill_data.content,
        "enabled": skill_data.metadata.get("enabled", True),
        "metadata": {
            "tags": skill_data.metadata.get("tags", []),
            "version": skill_data.metadata.get("version", "1.0"),
            "author": skill_data.metadata.get("author", ""),
            "created_at": skill_data.metadata.get("created_at", ""),
        },
    }
