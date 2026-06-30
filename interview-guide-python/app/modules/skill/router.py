"""Interview Skill REST API router — matches frontend skill.ts API and Java InterviewSkillController."""

from fastapi import APIRouter

from app.common.result import Result
from app.modules.skill.schemas import SkillDTO, CategoryDTO, ParseJdRequest, DisplayDTO

router = APIRouter(prefix="/api/interview/skills", tags=["面试技能"])


# ── Hardcoded preset skills ──────────────────────────────────────


def _get_preset_skills() -> list[SkillDTO]:
    return [
        SkillDTO(
            id="general",
            name="通用面试",
            description="涵盖自我介绍、行为面试、职业规划等通用面试场景",
            categories=[
                CategoryDTO(key="SELF_INTRO", label="自我介绍", priority="ALWAYS_ONE"),
                CategoryDTO(key="BEHAVIORAL", label="行为面试", priority="CORE"),
                CategoryDTO(key="CAREER_PLAN", label="职业规划", priority="NORMAL"),
                CategoryDTO(key="SALARY_NEGO", label="薪资谈判", priority="NORMAL"),
            ],
            isPreset=True,
            display=DisplayDTO(icon="briefcase", gradient="from-blue-500 to-cyan-500", iconBg="bg-blue-100", iconColor="text-blue-600"),
        ),
        SkillDTO(
            id="technical",
            name="技术面试",
            description="涵盖算法、系统设计、编程语言等技术面试场景",
            categories=[
                CategoryDTO(key="ALGORITHM", label="算法与数据结构", priority="CORE"),
                CategoryDTO(key="SYSTEM_DESIGN", label="系统设计", priority="CORE"),
                CategoryDTO(key="CODING", label="编程能力", priority="CORE"),
                CategoryDTO(key="DATABASE", label="数据库", priority="NORMAL"),
                CategoryDTO(key="NETWORK", label="计算机网络", priority="NORMAL"),
                CategoryDTO(key="OS", label="操作系统", priority="NORMAL"),
            ],
            isPreset=True,
            display=DisplayDTO(icon="code", gradient="from-green-500 to-emerald-500", iconBg="bg-green-100", iconColor="text-green-600"),
        ),
        SkillDTO(
            id="behavioral",
            name="行为面试",
            description="涵盖 STAR 法则、领导力、团队协作等行为面试场景",
            categories=[
                CategoryDTO(key="LEADERSHIP", label="领导力", priority="CORE"),
                CategoryDTO(key="TEAMWORK", label="团队协作", priority="CORE"),
                CategoryDTO(key="CONFLICT", label="冲突处理", priority="CORE"),
                CategoryDTO(key="FAILURE", label="失败经历", priority="ALWAYS_ONE"),
                CategoryDTO(key="ACHIEVEMENT", label="成就展示", priority="NORMAL"),
                CategoryDTO(key="ADAPTABILITY", label="适应能力", priority="NORMAL"),
            ],
            isPreset=True,
            display=DisplayDTO(icon="users", gradient="from-purple-500 to-pink-500", iconBg="bg-purple-100", iconColor="text-purple-600"),
        ),
    ]


_PRESET_MAP = {s.id: s for s in _get_preset_skills()}


# ── Routes ───────────────────────────────────────────────────────


@router.get("")
async def list_skills() -> Result[list[SkillDTO]]:
    """获取所有预设面试技能。"""
    return Result.success(data=_get_preset_skills())


@router.get("/{skill_id}")
async def get_skill(skill_id: str) -> Result[SkillDTO]:
    """根据 ID 获取单个面试技能。"""
    skill = _PRESET_MAP.get(skill_id)
    if skill is None:
        from app.common.error_code import ErrorCode
        from app.common.exceptions import BusinessException
        raise BusinessException(ErrorCode.NOT_FOUND, f"面试技能 '{skill_id}' 不存在")
    return Result.success(data=skill)


@router.post("/parse-jd")
async def parse_jd(request: ParseJdRequest) -> Result[list[CategoryDTO]]:
    """JD 解析（stub：返回预设分类）。"""
    # Stub: return hardcoded categories for now
    categories = [
        CategoryDTO(key="JAVA", label="Java 开发", priority="CORE", ref="java.md", shared=True),
        CategoryDTO(key="SPRING", label="Spring 框架", priority="CORE", ref="spring.md", shared=False),
        CategoryDTO(key="MICROSERVICE", label="微服务架构", priority="CORE", ref="microservice.md", shared=True),
        CategoryDTO(key="DATABASE", label="数据库", priority="NORMAL", ref="database.md", shared=True),
        CategoryDTO(key="SOFT_SKILL", label="软技能", priority="NORMAL"),
    ]
    return Result.success(data=categories)
