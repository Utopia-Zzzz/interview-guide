"""Schedule REST API router — matches Java InterviewScheduleController."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.common.rate_limit import rate_limit
from app.infrastructure.database import get_db

router = APIRouter(prefix="/api/interview-schedule", tags=["面试日程"])


@router.post("/parse")
@rate_limit(max_requests=5, window_seconds=1, dimension="ip")
async def parse_invitation(request: dict) -> Result[dict]:
    """Parse interview invitation text using JD parse graph."""
    from app.modules.schedule.graphs.invitation_parse_graph import build_jd_parse_graph
    graph = build_jd_parse_graph()
    result = await graph.ainvoke({"raw_text": request.get("text", "")})
    return Result.success(data={
        "companyName": result.get("parsed", {}).companyName if result.get("parsed") else "",
        "position": result.get("parsed", {}).position if result.get("parsed") else "",
        "interviewTime": result.get("parsed", {}).interviewTime if result.get("parsed") else "",
        "location": result.get("parsed", {}).location if result.get("parsed") else "",
        "notes": result.get("parsed", {}).notes if result.get("parsed") else "",
    })


@router.get("")
async def list_schedules(
    status: str | None = None, session: AsyncSession = Depends(get_db)
) -> Result[list]:
    return Result.success(data=[])
