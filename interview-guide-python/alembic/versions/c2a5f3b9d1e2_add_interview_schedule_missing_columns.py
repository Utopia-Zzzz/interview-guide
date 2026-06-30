"""add interview schedule missing columns

Revision ID: c2a5f3b9d1e2
Revises: b1f4e2a8c9d0
Create Date: 2026-06-30 13:30:00.000000

补齐 interview_schedules 表缺失的列，使其与 InterviewScheduleEntity 模型
及 Java 后端 / 前端契约（meetingLink / interviewType / roundNumber / interviewer）保持一致。
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c2a5f3b9d1e2'
down_revision: Union[str, None] = 'b1f4e2a8c9d0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'interview_schedules',
        sa.Column('meeting_link', sa.String(length=500), nullable=True),
    )
    op.add_column(
        'interview_schedules',
        sa.Column('interview_type', sa.String(length=100), nullable=True),
    )
    op.add_column(
        'interview_schedules',
        sa.Column('round_number', sa.Integer(), nullable=True),
    )
    op.add_column(
        'interview_schedules',
        sa.Column('interviewer', sa.String(length=100), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('interview_schedules', 'interviewer')
    op.drop_column('interview_schedules', 'round_number')
    op.drop_column('interview_schedules', 'interview_type')
    op.drop_column('interview_schedules', 'meeting_link')
