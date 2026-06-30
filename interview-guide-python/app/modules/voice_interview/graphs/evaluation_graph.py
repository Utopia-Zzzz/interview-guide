"""Voice interview evaluation LangGraph workflow.

Reuses UnifiedEvaluationService logic:
extract QA pairs → evaluate answers → build report.
"""

import logging
from typing import Optional, TypedDict

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel, Field

from app.ai.structured_output import StructuredOutputInvoker
from app.ai.prompt_loader import render_prompt

logger = logging.getLogger(__name__)


class VoiceMessage(BaseModel):
    messageType: str  # USER | ASSISTANT
    userRecognizedText: Optional[str] = None
    aiGeneratedText: Optional[str] = None
    phase: str = "TECH"
    sequenceNum: int = 0


class VoiceQaRecord(BaseModel):
    question: str
    userAnswer: str
    phase: str = "TECH"


class VoiceEvaluationReport(BaseModel):
    sessionId: str
    overallScore: int = Field(ge=0, le=100)
    overallFeedback: str
    questionEvaluations: list[dict] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    referenceAnswers: list[dict] = Field(default_factory=list)


class VoiceEvaluationState(TypedDict, total=False):
    session_id: str
    transcript: list[VoiceMessage]
    qa_records: list[VoiceQaRecord]
    report: Optional[VoiceEvaluationReport]
    status: str
    error_message: Optional[str]


async def extract_qa_pairs(state: VoiceEvaluationState) -> VoiceEvaluationState:
    """Extract question-answer pairs from voice transcript."""
    transcript = state.get("transcript", [])
    qa_records = []
    current_question = None

    for msg in sorted(transcript, key=lambda m: m.sequenceNum):
        if msg.messageType == "ASSISTANT" and msg.aiGeneratedText:
            current_question = msg.aiGeneratedText
        elif msg.messageType == "USER" and msg.userRecognizedText and current_question:
            qa_records.append(VoiceQaRecord(
                question=current_question,
                userAnswer=msg.userRecognizedText,
                phase=msg.phase,
            ))
            current_question = None

    if not qa_records:
        return {"status": "FAILED", "error_message": "未能从语音记录中提取问答对"}

    return {"qa_records": qa_records, "status": "EVALUATING"}


async def evaluate_answers(state: VoiceEvaluationState) -> VoiceEvaluationState:
    """Evaluate extracted QA pairs using LLM."""
    qa_records = state.get("qa_records", [])
    if not qa_records:
        return {"status": "FAILED", "error_message": "无问答对可评估"}

    try:
        system_prompt = render_prompt("interview/evaluation_system")
        qa_text = "\n\n".join(
            f"Q: {r.question}\nA: {r.userAnswer}\nPhase: {r.phase}"
            for r in qa_records
        )
        user_prompt = render_prompt(
            "interview/evaluation_user",
            qa_batch=qa_text,
            resume_context="语音面试",
        )

        # Use a simpler Pydantic model for the evaluation result
        from pydantic import BaseModel as PydanticBase
        class EvalResult(PydanticBase):
            overallScore: int = Field(ge=0, le=100)
            overallFeedback: str
            strengths: list[str] = Field(default_factory=list)
            improvements: list[str] = Field(default_factory=list)
            referenceAnswers: list[dict] = Field(default_factory=list)

        result = await StructuredOutputInvoker.invoke(
            schema=EvalResult,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )

        report = VoiceEvaluationReport(
            sessionId=state.get("session_id", ""),
            overallScore=result.overallScore,
            overallFeedback=result.overallFeedback,
            strengths=result.strengths,
            improvements=result.improvements,
            referenceAnswers=result.referenceAnswers,
        )
        return {"report": report, "status": "COMPLETED"}
    except Exception as e:
        logger.error(f"Voice evaluation failed: {e}")
        return {"status": "FAILED", "error_message": str(e)}


def after_extract(state: VoiceEvaluationState) -> str:
    return END if state["status"] == "FAILED" else "evaluate_answers"


def build_voice_evaluation_graph() -> StateGraph:
    builder = StateGraph(VoiceEvaluationState)
    builder.add_node("extract_qa_pairs", extract_qa_pairs)
    builder.add_node("evaluate_answers", evaluate_answers)
    builder.set_entry_point("extract_qa_pairs")
    builder.add_conditional_edges("extract_qa_pairs", after_extract)
    builder.add_edge("evaluate_answers", END)
    return builder.compile(checkpointer=MemorySaver())
