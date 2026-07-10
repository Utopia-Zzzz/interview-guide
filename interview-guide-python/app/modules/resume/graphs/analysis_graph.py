"""Resume analysis LangGraph workflow.

Replaces the Java Redis Stream-based async analysis pattern with a
LangGraph StateGraph that provides built-in checkpointing and state persistence.

State flow:
  [validate_resume] → [grade_resume] → [store_results] → END
  Retry is handled internally by StructuredOutputInvoker.
"""

import logging
from typing import Optional, TypedDict

from langgraph.graph import StateGraph, END
from pydantic import BaseModel, Field, field_validator

from app.ai.structured_output import StructuredOutputInvoker
from app.ai.prompt_loader import render_prompt

logger = logging.getLogger(__name__)


# ── Pydantic models for structured LLM output ──────────────────────

class ScoreDetail(BaseModel):
    contentScore: int = Field(ge=0, le=15, description="内容完整性评分 (0-15)")
    structureScore: int = Field(ge=0, le=15, description="结构清晰度评分 (0-15)")
    skillMatchScore: int = Field(ge=0, le=20, description="技能匹配度评分 (0-20)")
    expressionScore: int = Field(ge=0, le=10, description="表达专业性评分 (0-10)")
    projectScore: int = Field(ge=0, le=40, description="项目经验评分 (0-40)")

    @field_validator("contentScore", mode="before")
    @classmethod
    def clamp_content(cls, v: int) -> int:
        return max(0, min(15, v)) if isinstance(v, int) else v

    @field_validator("structureScore", mode="before")
    @classmethod
    def clamp_structure(cls, v: int) -> int:
        return max(0, min(15, v)) if isinstance(v, int) else v

    @field_validator("skillMatchScore", mode="before")
    @classmethod
    def clamp_skill(cls, v: int) -> int:
        return max(0, min(20, v)) if isinstance(v, int) else v

    @field_validator("expressionScore", mode="before")
    @classmethod
    def clamp_expression(cls, v: int) -> int:
        return max(0, min(10, v)) if isinstance(v, int) else v

    @field_validator("projectScore", mode="before")
    @classmethod
    def clamp_project(cls, v: int) -> int:
        return max(0, min(40, v)) if isinstance(v, int) else v


class Suggestion(BaseModel):
    category: str = Field(description="建议类别: 内容/格式/技能/项目")
    priority: str = Field(description="优先级: 高/中/低")
    issue: str = Field(description="问题描述")
    recommendation: str = Field(description="具体改进建议")


class ResumeAnalysisResult(BaseModel):
    overallScore: int = Field(ge=0, le=100, description="总分 (0-100)")
    scoreDetail: ScoreDetail
    summary: str = Field(description="一句话总结简历的整体情况")
    strengths: list[str] = Field(description="简历的优势点")
    suggestions: list[Suggestion] = Field(description="改进建议列表")


# ── Graph state ────────────────────────────────────────────────────

class ResumeAnalysisState(TypedDict, total=False):
    resume_id: int
    resume_text: str
    analysis_result: Optional[ResumeAnalysisResult]
    status: str  # VALIDATING → ANALYZING → COMPLETED | FAILED
    error_message: Optional[str]
    retry_count: int


# ── Node implementations ────────────────────────────────────────────

async def validate_resume(state: ResumeAnalysisState) -> ResumeAnalysisState:
    """Validate that resume text is non-empty and parseable."""
    text = state.get("resume_text", "")
    if not text or not text.strip():
        return {
            "status": "FAILED",
            "error_message": "简历文本为空，无法进行分析",
            "retry_count": 0,
        }
    if len(text) < 50:
        return {
            "status": "FAILED",
            "error_message": "简历文本过短（<50字符），可能不是有效的简历",
            "retry_count": 0,
        }
    return {"status": "ANALYZING", "retry_count": 0}


async def grade_resume(state: ResumeAnalysisState) -> ResumeAnalysisState:
    """Call LLM to grade the resume with structured output."""
    text = state["resume_text"]

    system_prompt = render_prompt("resume/analysis_system")
    user_prompt = render_prompt("resume/analysis_user", resume_text=text)

    try:
        result = await StructuredOutputInvoker.invoke(
            schema=ResumeAnalysisResult,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
        return {"analysis_result": result, "status": "COMPLETED"}
    except Exception as e:
        logger.error(f"Resume analysis failed: {e}")
        return {
            "status": "FAILED",
            "error_message": f"分析失败: {e}",
        }


async def store_results(state: ResumeAnalysisState) -> ResumeAnalysisState:
    """Store analysis results to database. Called after successful grading."""
    # Database persistence is handled by the caller (service layer)
    # The graph's role is to produce the structured result.
    logger.info(
        f"Resume {state.get('resume_id')} analysis complete: "
        f"score={state['analysis_result'].overallScore}"
    )
    return state


# ── Routing ────────────────────────────────────────────────────────

def after_validate(state: ResumeAnalysisState) -> str:
    if state["status"] == "FAILED":
        return END
    return "grade_resume"


def after_grade(state: ResumeAnalysisState) -> str:
    if state["status"] == "COMPLETED":
        return "store_results"
    return END


# ── Graph construction ─────────────────────────────────────────────

def build_resume_analysis_graph() -> StateGraph:
    """Build and compile the resume analysis LangGraph."""
    builder = StateGraph(ResumeAnalysisState)

    builder.add_node("validate_resume", validate_resume)
    builder.add_node("grade_resume", grade_resume)
    builder.add_node("store_results", store_results)

    builder.set_entry_point("validate_resume")

    builder.add_conditional_edges("validate_resume", after_validate)
    builder.add_conditional_edges("grade_resume", after_grade)
    builder.add_edge("store_results", END)

    return builder.compile()
