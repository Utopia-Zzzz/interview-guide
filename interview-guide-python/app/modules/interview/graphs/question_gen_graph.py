"""Interview question generation LangGraph workflow.

Mirrors Java InterviewQuestionService with parallel generation:
- With resume: 60% resume-based + 40% skill-based questions
- Without resume: 100% skill-based questions

Uses LangGraph Send API for parallel question generation (replaces
CompletableFuture + virtual threads pattern in Java).
"""

import logging
from typing import Optional, TypedDict

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Send
from pydantic import BaseModel, Field

from app.ai.structured_output import StructuredOutputInvoker
from app.ai.prompt_loader import render_prompt

logger = logging.getLogger(__name__)


# ── Pydantic models ────────────────────────────────────────────────

class FollowUpQuestion(BaseModel):
    question: str = Field(description="追问内容")
    expectedPoints: list[str] = Field(default_factory=list, description="期望的答题要点")


class InterviewQuestion(BaseModel):
    questionIndex: int = Field(description="题号 (1-based)")
    question: str = Field(description="题目内容")
    type: str = Field(description="分类 key (如 JAVA, MYSQL, REDIS)")
    category: str = Field(description="分类标签")
    topicSummary: str = Field(description="10字内知识点摘要")
    difficulty: str = Field(default="进阶", description="难度: 基础/进阶/专家")
    followUps: list[FollowUpQuestion] = Field(default_factory=list)


class QuestionGenerationResult(BaseModel):
    questions: list[InterviewQuestion]


# ── Graph state ────────────────────────────────────────────────────

class QuestionGenerationState(TypedDict, total=False):
    session_id: str
    skill_id: str
    skill_name: str
    skill_description: str
    difficulty: str
    resume_text: Optional[str]
    question_count: int
    follow_up_count: int
    historical_topics: list[str]
    allocation: dict[str, int]  # category → count
    reference_section: str
    jd_section: str

    # Parallel outputs
    resume_questions: Optional[list[InterviewQuestion]]
    direction_questions: Optional[list[InterviewQuestion]]

    # Final output
    merged_questions: list[InterviewQuestion]
    fallback_questions: list[InterviewQuestion]
    status: str  # GENERATING → COMPLETED | FAILED
    error_message: Optional[str]


# ── Node implementations ────────────────────────────────────────────

async def allocate_categories(state: QuestionGenerationState) -> QuestionGenerationState:
    """Build allocation table from skill config (simplified: uses provided allocation)."""
    has_resume = bool(state.get("resume_text") and state["resume_text"].strip())
    total = state.get("question_count", 10)

    if has_resume:
        resume_count = max(1, int(total * 0.6))
        direction_count = total - resume_count
        return {
            "status": "GENERATING",
            "question_count": total,
            "resume_question_count": resume_count,
            "direction_question_count": direction_count,
        }

    return {
        "status": "GENERATING",
        "question_count": total,
        "direction_question_count": total,
    }


def build_allocation_table(state: QuestionGenerationState) -> str:
    """Build markdown table from allocation dict."""
    allocation = state.get("allocation", {})
    if not allocation:
        return "均匀分配"
    rows = [f"| {k} | {v} | - |" for k, v in allocation.items()]
    return "\n".join(rows)


def build_historical_section(state: QuestionGenerationState) -> str:
    topics = state.get("historical_topics", [])
    if not topics:
        return "无（首轮面试）"
    return "\n".join(f"- {t}" for t in topics)


async def generate_skill_questions(state: QuestionGenerationState) -> QuestionGenerationState:
    """Generate skill/direction-based questions."""
    try:
        system_prompt = render_prompt("interview/question_skill_system")
        user_prompt = render_prompt(
            "interview/question_skill_user",
            question_count=state.get("direction_question_count", state["question_count"]),
            follow_up_count=state.get("follow_up_count", 2),
            difficulty_description=state.get("difficulty", "中等"),
            skill_name=state.get("skill_name", ""),
            skill_description=state.get("skill_description", ""),
            allocation_table=build_allocation_table(state),
            historical_section=build_historical_section(state),
            reference_section=state.get("reference_section", "无"),
            jd_section=state.get("jd_section", "无"),
        )
        result = await StructuredOutputInvoker.invoke(
            schema=QuestionGenerationResult,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
        return {"direction_questions": result.questions}
    except Exception as e:
        logger.error(f"Skill question generation failed: {e}")
        return {"direction_questions": []}


async def generate_resume_questions(state: QuestionGenerationState) -> QuestionGenerationState:
    """Generate resume-based questions."""
    resume_text = state.get("resume_text")
    if not resume_text:
        return {"resume_questions": []}

    resume_count = state.get("resume_question_count", 0)
    if resume_count == 0:
        return {"resume_questions": []}

    try:
        system_prompt = render_prompt("interview/question_resume_system")
        user_prompt = render_prompt(
            "interview/question_resume_user",
            question_count=resume_count,
            follow_up_count=state.get("follow_up_count", 2),
            skill_name=state.get("skill_name", ""),
            skill_description=state.get("skill_description", ""),
            difficulty_description=state.get("difficulty", "中等"),
            resume_text=resume_text,
            historical_section=build_historical_section(state),
        )
        result = await StructuredOutputInvoker.invoke(
            schema=QuestionGenerationResult,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
        return {"resume_questions": result.questions}
    except Exception as e:
        logger.error(f"Resume question generation failed: {e}")
        return {"resume_questions": []}


async def merge_questions(state: QuestionGenerationState) -> QuestionGenerationState:
    """Merge and interleave resume + direction questions."""
    resume_qs = state.get("resume_questions") or []
    direction_qs = state.get("direction_questions") or []

    # Interleave: 2 resume, 1 direction, 2 resume, 1 direction...
    merged = []
    di, ri = 0, 0
    while ri < len(resume_qs) or di < len(direction_qs):
        for _ in range(2):
            if ri < len(resume_qs):
                q = resume_qs[ri]
                q.questionIndex = len(merged) + 1
                merged.append(q)
                ri += 1
        if di < len(direction_qs):
            q = direction_qs[di]
            q.questionIndex = len(merged) + 1
            merged.append(q)
            di += 1

    # Re-index remaining
    for q in merged:
        q.questionIndex = merged.index(q) + 1

    if not merged:
        return {"status": "FAILED", "error_message": "未能生成任何面试问题"}

    return {"merged_questions": merged, "status": "COMPLETED"}


async def generate_fallback_questions(state: QuestionGenerationState) -> QuestionGenerationState:
    """Generate hardcoded fallback questions when LLM fails."""
    fallback = [
        InterviewQuestion(
            questionIndex=i + 1,
            question=f"请介绍一下你最熟悉的项目和技术栈（第{i + 1}题）",
            type="GENERAL",
            category="通用",
            topicSummary="项目经验介绍",
            difficulty="基础",
            followUps=[
                FollowUpQuestion(question="你在项目中遇到的最大技术挑战是什么？"),
                FollowUpQuestion(question="如果重新做这个项目，你会如何改进？"),
            ],
        )
        for i in range(state.get("question_count", 5))
    ]
    return {
        "merged_questions": fallback,
        "fallback_questions": fallback,
        "status": "COMPLETED",
    }


# ── Routing ────────────────────────────────────────────────────────

def after_allocate(state: QuestionGenerationState) -> list[Send]:
    """Fan-out: generate resume and skill questions in parallel."""
    has_resume = bool(state.get("resume_text") and state["resume_text"].strip())
    sends = [Send("generate_skill_questions", {})]
    if has_resume and state.get("resume_question_count", 0) > 0:
        sends.append(Send("generate_resume_questions", {}))
    return sends


def after_merge(state: QuestionGenerationState) -> str:
    if state["status"] == "COMPLETED":
        return END
    return "generate_fallback_questions"


# ── Graph construction ─────────────────────────────────────────────

def build_question_generation_graph() -> StateGraph:
    """Build and compile the question generation LangGraph."""
    builder = StateGraph(QuestionGenerationState)

    builder.add_node("allocate_categories", allocate_categories)
    builder.add_node("generate_skill_questions", generate_skill_questions)
    builder.add_node("generate_resume_questions", generate_resume_questions)
    builder.add_node("merge_questions", merge_questions)
    builder.add_node("generate_fallback_questions", generate_fallback_questions)

    builder.set_entry_point("allocate_categories")

    builder.add_conditional_edges("allocate_categories", after_allocate, [
        "generate_skill_questions",
        "generate_resume_questions",
    ])
    builder.add_edge("generate_skill_questions", "merge_questions")
    builder.add_edge("generate_resume_questions", "merge_questions")
    builder.add_conditional_edges("merge_questions", after_merge)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)
