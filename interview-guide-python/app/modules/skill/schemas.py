"""Interview Skill Pydantic schemas — matching frontend skill.ts types."""

from typing import Optional

from pydantic import BaseModel, Field


class DisplayDTO(BaseModel):
    """展示配置，与前端 DisplayDTO 对齐。"""
    icon: str = ""
    gradient: str = ""
    iconBg: str = ""
    iconColor: str = ""


class CategoryDTO(BaseModel):
    """技能分类，与前端 CategoryDTO 对齐。"""
    key: str
    label: str
    priority: str = "NORMAL"  # CORE | NORMAL | ALWAYS_ONE
    ref: Optional[str] = None
    shared: Optional[bool] = None


class SkillDTO(BaseModel):
    """技能详情，与前端 SkillDTO 对齐。"""
    id: str
    name: str
    description: str = ""
    categories: list[CategoryDTO] = Field(default_factory=list)
    isPreset: bool = True
    sourceJd: Optional[str] = None
    persona: Optional[str] = None
    display: Optional[DisplayDTO] = None


class ParseJdRequest(BaseModel):
    """JD 解析请求，匹配前端 POST /parse-jd body。"""
    jdText: str = Field(..., validation_alias="jdText")

    model_config = {"populate_by_name": True, "extra": "ignore"}
