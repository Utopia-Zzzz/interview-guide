"""Answer evaluation LangGraph workflow.

Mirrors Java AnswerEvaluationService + UnifiedEvaluationService:
batch evaluation → summarization → final report.
"""

import logging
from typing import Optional, TypedDict

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel, Field

from app.ai.structured_output import StructuredOutputInvoker
from app.ai.prompt_loader import render_prompt

logger = logging.getLogger(__name__)


# ── Pydantic models ────────────────────────────────────────────────

class QaRecord(BaseModel):
    question: str = Field(description="面试问题")
    userAnswer: str = Field(description="用户回答")
    category: str = Field(description="问题分类")
    type: str = Field(default="GENERAL", description="问题类型")
    questionIndex: int = Field(default=0)


class BatchEvaluationResult(BaseModel):
    questionIndex: int
    score: int = Field(ge=0, le=100, description="单题评分")
    feedback: str = Field(description="评语")
    referenceAnswer: str = Field(description="参考答案")
    keyPoints: list[str] = Field(default_factory=list, description="关键知识点")


class BatchResults(BaseModel):
    evaluations: list[BatchEvaluationResult]


class EvaluationSummary(BaseModel):
    overallScore: int = Field(ge=0, le=100, description="总分")
    overallFeedback: str = Field(description="总体评价")
    strengths: list[str] = Field(description="优势")
    improvements: list[str] = Field(description="改进建议")
    referenceAnswers: list[dict] = Field(default_factory=list)


class EvaluationReport(BaseModel):
    sessionId: str
    totalQuestions: int
    overallScore: int
    categoryScores: dict[str, int] = Field(default_factory=dict)
    questionDetails: list[BatchEvaluationResult] = Field(default_factory=list)
    overallFeedback: str
    strengths: list[str]
    improvements: list[str]
    referenceAnswers: list[dict]


# ── Graph state ────────────────────────────────────────────────────

class EvaluationState(TypedDict, total=False):
    session_id: str
    qa_records: list[QaRecord]
    resume_text: Optional[str]
    reference_context: Optional[str]
    batch_size: int

    batch_results: list[BatchEvaluationResult]
    current_batch_index: int
    summary: Optional[EvaluationSummary]
    final_report: Optional[EvaluationReport]
    status: str
    error_message: Optional[str]


# ── Node implementations ────────────────────────────────────────────

async def evaluate_batch(state: EvaluationState) -> EvaluationState:
    """Evaluate one batch of QA records."""
    batch_size = state.get("batch_size", 5)
    current = state.get("current_batch_index", 0)
    qa_records = state["qa_records"]
    batches = [qa_records[i:i + batch_size] for i in range(0, len(qa_records), batch_size)]

    if current >= len(batches):
        return {"status": "SUMMARIZING"}

    batch = batches[current]
    batch_text = "\n\n".join(
        f"Q{q.questionIndex}: {q.question}\nA: {q.userAnswer}\nCategory: {q.category}"
        for q in batch
    )

    try:
        system_prompt = render_prompt("interview/evaluation_system")
        user_prompt = render_prompt(
            "interview/evaluation_user",
            qa_batch=batch_text,
            resume_context=state.get("resume_text") or "无",
        )
        result = await StructuredOutputInvoker.invoke(
            schema=BatchResults,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
        existing = list(state.get("batch_results", []))
        existing.extend(result.evaluations)
        return {
            "batch_results": existing,
            "current_batch_index": current + 1,
        }
    except Exception as e:
        logger.error(f"Batch evaluation failed: {e}")
        return {
            "current_batch_index": current + 1,
            "error_message": str(e),
        }


def after_evaluate_batch(state: EvaluationState) -> str:
    batch_size = state.get("batch_size", 5)
    current = state.get("current_batch_index", 0)
    qa_records = state["qa_records"]
    batches = [qa_records[i:i + batch_size] for i in range(0, len(qa_records), batches)]

    if current >= len(batches):
        return "summarize_evaluation"
    return "evaluate_batch"


async def summarize_evaluation(state: EvaluationState) -> EvaluationState:
    """Summarize batch results into final report."""
    batch_results = state.get("batch_results", [])
    if not batch_results:
        return {"status": "FAILED", "error_message": "没有评估结果"}

    # Build category scores
    category_scores: dict[str, list[int]] = {}
    for r in batch_results:
        # Derive category from qa_records
        qa = next((q for q in state["qa_records"] if q.questionIndex == r.questionIndex), None)
        cat = qa.category if qa else "综合"
        category_scores.setdefault(cat, []).append(r.score)

    avg_scores = {k: sum(v) // len(v) for k, v in category_scores.items()}
    overall = sum(r.score for r in batch_results) // len(batch_results)

    try:
        system_prompt = render_prompt("interview/evaluation_summary_system")
        user_prompt = render_prompt(
            "interview/evaluation_summary_user",
            overall_score=overall,
            category_scores=avg_scores,
            evaluations=batch_results,
            total_questions=len(state["qa_records"]),
        )
        summary = await StructuredOutputInvoker.invoke(
            schema=EvaluationSummary,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

        report = EvaluationReport(
            sessionId=state.get("session_id", ""),
            totalQuestions=len(state["qa_records"]),
            overallScore=overall,
            categoryScores=avg_scores,
            questionDetails=batch_results,
            overallFeedback=summary.overallFeedback,
            strengths=summary.strengths,
            improvements=summary.improvements,
            referenceAnswers=summary.referenceAnswers,
        )

        return {"final_report": report, "summary": summary, "status": "COMPLETED"}
    except Exception as e:
        logger.error(f"Evaluation summarization failed: {e}")
        return {"status": "FAILED", "error_message": str(e)}


# ── Graph construction ─────────────────────────────────────────────

def build_evaluation_graph() -> StateGraph:
    """Build and compile the evaluation LangGraph."""
    builder = StateGraph(EvaluationState)

    builder.add_node("evaluate_batch", evaluate_batch)
    builder.add_node("summarize_evaluation", summarize_evaluation)

    builder.set_entry_point("evaluate_batch")

    builder.add_conditional_edges("evaluate_batch", after_evaluate_batch)
    builder.add_edge("summarize_evaluation", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)
