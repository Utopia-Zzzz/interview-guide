"""Schedule REST API router — matches Java InterviewScheduleController."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.result import Result
from app.common.rate_limit import rate_limit
from app.infrastructure.database import get_db
from app.modules.schedule.schemas import (
    ParseRequest, ParseResponse, ParseResultData,
    InterviewScheduleItem, CreateScheduleRequest, UpdateStatusRequest,
)

router = APIRouter(prefix="/api/interview-schedule", tags=["面试日程"])


@router.post("/parse")
@rate_limit(max_requests=5, window_seconds=1, dimension="ip")
async def parse_invitation(request: ParseRequest) -> Result[ParseResponse]:
    """Parse interview invitation text using JD parse graph.

    前端发送 rawText（camelCase），ParseRequest 通过 validation_alias 同时接受 text 和 rawText。
    """
    from app.modules.schedule.graphs.invitation_parse_graph import build_jd_parse_graph
    graph = build_jd_parse_graph()
    result = await graph.ainvoke({"raw_text": request.rawText})
    parsed = result.get("parsed")
    if parsed:
        data = ParseResultData(
            companyName=getattr(parsed, "companyName", ""),
            position=getattr(parsed, "position", ""),
            interviewTime=getattr(parsed, "interviewTime", ""),
            notes=getattr(parsed, "notes", ""),
        )
        return Result.success(data=ParseResponse(
            success=True,
            data=data,
            confidence=0.8,
            parseMethod="ai",
            log="解析成功",
        ))
    return Result.success(data=ParseResponse(
        success=False,
        confidence=0.0,
        parseMethod="ai",
        log="未能解析出面试信息",
    ))


@router.get("")
async def list_schedules(
    status: str | None = None,
    start: str | None = Query(None),
    end: str | None = Query(None),
    session: AsyncSession = Depends(get_db),
) -> Result[list[InterviewScheduleItem]]:
    from app.modules.schedule.repository import find_all as find_all_schedules
    entities = await find_all_schedules(session)
    items = [
        InterviewScheduleItem(
            id=e.id,
            companyName=e.company_name,
            position=e.position,
            interviewTime=e.interview_time,
            interviewType=e.interview_type,
            meetingLink=e.meeting_link,
            roundNumber=e.round_number,
            interviewer=e.interviewer,
            status=e.status,
            notes=e.notes,
            createdAt=e.created_at,
            updatedAt=e.updated_at,
        )
        for e in entities
    ]
    # Filter by status if provided
    if status:
        items = [i for i in items if i.status == status]
    return Result.success(data=items)


@router.post("")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def create_schedule(
    request: CreateScheduleRequest, session: AsyncSession = Depends(get_db)
) -> Result[InterviewScheduleItem]:
    from app.modules.schedule.models import InterviewScheduleEntity
    from app.modules.schedule.repository import save as save_schedule
    entity = InterviewScheduleEntity(
        company_name=request.companyName,
        position=request.position,
        interview_time=request.interviewTime,
        meeting_link=request.meetingLink,
        interview_type=request.interviewType,
        round_number=request.roundNumber,
        interviewer=request.interviewer,
        notes=request.notes,
        status="PENDING",
    )
    saved = await save_schedule(session, entity)
    return Result.success(data=InterviewScheduleItem(
        id=saved.id,
        companyName=saved.company_name,
        position=saved.position,
        interviewTime=saved.interview_time,
        interviewType=saved.interview_type,
        meetingLink=saved.meeting_link,
        roundNumber=saved.round_number,
        interviewer=saved.interviewer,
        status=saved.status,
        notes=saved.notes,
        createdAt=saved.created_at,
        updatedAt=saved.updated_at,
    ))


@router.get("/{schedule_id}")
async def get_schedule(
    schedule_id: int, session: AsyncSession = Depends(get_db)
) -> Result[InterviewScheduleItem]:
    from app.modules.schedule.repository import find_by_id as find_schedule_by_id
    from app.common.error_code import ErrorCode
    from app.common.exceptions import BusinessException
    e = await find_schedule_by_id(session, schedule_id)
    if not e:
        raise BusinessException(ErrorCode.NOT_FOUND, "面试日程不存在")
    return Result.success(data=InterviewScheduleItem(
        id=e.id, companyName=e.company_name, position=e.position,
        interviewTime=e.interview_time, interviewType=e.interview_type,
        meetingLink=e.meeting_link, roundNumber=e.round_number,
        interviewer=e.interviewer,
        status=e.status, notes=e.notes,
        createdAt=e.created_at, updatedAt=e.updated_at,
    ))


@router.put("/{schedule_id}")
@rate_limit(max_requests=5, window_seconds=1, dimension="global")
async def update_schedule(
    schedule_id: int, request: CreateScheduleRequest,
    session: AsyncSession = Depends(get_db),
) -> Result[InterviewScheduleItem]:
    from app.modules.schedule.repository import find_by_id as find_schedule_by_id
    from app.common.error_code import ErrorCode
    from app.common.exceptions import BusinessException
    e = await find_schedule_by_id(session, schedule_id)
    if not e:
        raise BusinessException(ErrorCode.NOT_FOUND, "面试日程不存在")
    e.company_name = request.companyName
    e.position = request.position
    e.interview_time = request.interviewTime
    e.meeting_link = request.meetingLink
    e.interview_type = request.interviewType
    e.round_number = request.roundNumber
    e.interviewer = request.interviewer
    e.notes = request.notes
    await session.flush()
    return Result.success(data=InterviewScheduleItem(
        id=e.id, companyName=e.company_name, position=e.position,
        interviewTime=e.interview_time, interviewType=e.interview_type,
        meetingLink=e.meeting_link, roundNumber=e.round_number,
        interviewer=e.interviewer,
        status=e.status, notes=e.notes,
        createdAt=e.created_at, updatedAt=e.updated_at,
    ))


@router.patch("/{schedule_id}/status")
async def patch_update_status(
    schedule_id: int, status: str = Query(...),
    session: AsyncSession = Depends(get_db),
) -> Result[InterviewScheduleItem]:
    from app.modules.schedule.repository import find_by_id as find_schedule_by_id
    from app.common.error_code import ErrorCode
    from app.common.exceptions import BusinessException
    e = await find_schedule_by_id(session, schedule_id)
    if not e:
        raise BusinessException(ErrorCode.NOT_FOUND, "面试日程不存在")
    e.status = status
    await session.flush()
    return Result.success(data=InterviewScheduleItem(
        id=e.id, companyName=e.company_name, position=e.position,
        interviewTime=e.interview_time, interviewType=e.interview_type,
        meetingLink=e.meeting_link, roundNumber=e.round_number,
        interviewer=e.interviewer,
        status=e.status, notes=e.notes,
        createdAt=e.created_at, updatedAt=e.updated_at,
    ))


@router.delete("/{schedule_id}")
async def delete_schedule(
    schedule_id: int, session: AsyncSession = Depends(get_db)
) -> Result[None]:
    from app.modules.schedule.repository import delete_by_id
    await delete_by_id(session, schedule_id)
    return Result.success()


@router.put("/{schedule_id}/status")
async def update_status(
    schedule_id: int, request: UpdateStatusRequest,
    session: AsyncSession = Depends(get_db),
) -> Result[InterviewScheduleItem]:
    from app.modules.schedule.repository import find_by_id as find_schedule_by_id
    from app.common.error_code import ErrorCode
    from app.common.exceptions import BusinessException
    e = await find_schedule_by_id(session, schedule_id)
    if not e:
        raise BusinessException(ErrorCode.NOT_FOUND, "面试日程不存在")
    e.status = request.status
    await session.flush()
    return Result.success(data=InterviewScheduleItem(
        id=e.id, companyName=e.company_name, position=e.position,
        interviewTime=e.interview_time, interviewType=e.interview_type,
        meetingLink=e.meeting_link, roundNumber=e.round_number,
        interviewer=e.interviewer,
        status=e.status, notes=e.notes,
        createdAt=e.created_at, updatedAt=e.updated_at,
    ))
