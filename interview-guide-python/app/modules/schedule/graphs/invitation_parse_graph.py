"""JD parse / invitation parse LangGraph workflow.

Simple linear graph: sanitize → parse → validate.
Mirrors Java InterviewParseService.
"""

import logging
from typing import Optional, TypedDict

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from pydantic import BaseModel, Field

from app.ai.structured_output import StructuredOutputInvoker
from app.ai.prompt_loader import render_prompt

logger = logging.getLogger(__name__)


class ParseResult(BaseModel):
    companyName: str = Field(default="", description="公司名称")
    position: str = Field(default="", description="职位")
    interviewTime: str = Field(default="", description="面试时间")
    location: str = Field(default="", description="面试地点/方式")
    notes: str = Field(default="", description="备注")


class JdParseState(TypedDict, total=False):
    raw_text: str
    parsed: Optional[ParseResult]
    status: str
    error_message: Optional[str]


async def sanitize_input(state: JdParseState) -> JdParseState:
    text = state.get("raw_text", "").strip()
    if not text:
        return {"status": "FAILED", "error_message": "输入文本为空"}
    if len(text) > 5000:
        text = text[:5000]
    return {"raw_text": text, "status": "PARSING"}


async def parse_with_llm(state: JdParseState) -> JdParseState:
    try:
        system_prompt = render_prompt("schedule/jd_parse_system")
        user_prompt = state["raw_text"]
        result = await StructuredOutputInvoker.invoke(
            schema=ParseResult,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
        )
        return {"parsed": result, "status": "VALIDATING"}
    except Exception as e:
        logger.error(f"JD parse failed: {e}")
        return {"status": "FAILED", "error_message": str(e)}


async def validate_result(state: JdParseState) -> JdParseState:
    parsed = state.get("parsed")
    if parsed is None:
        return {"status": "FAILED", "error_message": "解析结果为空"}
    if not parsed.companyName and not parsed.position:
        return {"status": "FAILED", "error_message": "未能识别公司名称或职位"}
    return {"status": "COMPLETED"}


def after_sanitize(state: JdParseState) -> str:
    return END if state["status"] == "FAILED" else "parse_with_llm"


def after_parse(state: JdParseState) -> str:
    return END if state["status"] == "FAILED" else "validate_result"


def build_jd_parse_graph() -> StateGraph:
    builder = StateGraph(JdParseState)
    builder.add_node("sanitize_input", sanitize_input)
    builder.add_node("parse_with_llm", parse_with_llm)
    builder.add_node("validate_result", validate_result)
    builder.set_entry_point("sanitize_input")
    builder.add_conditional_edges("sanitize_input", after_sanitize)
    builder.add_conditional_edges("parse_with_llm", after_parse)
    builder.add_edge("validate_result", END)
    return builder.compile(checkpointer=MemorySaver())
