"""complete migration gaps

补齐 Java → Python 迁移中缺失的表和字段。

Revision ID: d3b6c4e5f6g7
Revises: c2a5f3b9d1e2
Create Date: 2026-06-30
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd3b6c4e5f6g7'
down_revision: Union[str, None] = 'c2a5f3b9d1e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── resumes: last_accessed_at ──────────────────────────
    op.add_column('resumes',
        sa.Column('last_accessed_at', sa.DateTime(timezone=True), nullable=True))

    # ── knowledge_bases: last_accessed_at ──────────────────
    op.add_column('knowledge_bases',
        sa.Column('last_accessed_at', sa.DateTime(timezone=True), nullable=True))

    # ── interview_answers: answered_at + unique constraint ─
    op.add_column('interview_answers',
        sa.Column('answered_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True))
    op.execute("UPDATE interview_answers SET answered_at = now() WHERE answered_at IS NULL")
    op.alter_column('interview_answers', 'answered_at', nullable=False)
    op.create_unique_constraint(
        'uk_interview_answer_session_question',
        'interview_answers',
        ['session_id', 'question_index'],
    )

    # ── rag_chat_messages: created_at, updated_at ──────────
    op.add_column('rag_chat_messages',
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True))
    op.add_column('rag_chat_messages',
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True))
    op.execute("UPDATE rag_chat_messages SET created_at = now(), updated_at = now() WHERE created_at IS NULL")
    op.alter_column('rag_chat_messages', 'created_at', nullable=False)
    op.alter_column('rag_chat_messages', 'updated_at', nullable=False)

    # ── rag_chat_sessions: status ──────────────────────────
    op.add_column('rag_chat_sessions',
        sa.Column('status', sa.String(length=20), nullable=True))
    op.execute("UPDATE rag_chat_sessions SET status = 'ACTIVE' WHERE status IS NULL")
    op.alter_column('rag_chat_sessions', 'status', nullable=False)

    # ── voice_interview_sessions: 缺失字段 ────────────────
    op.add_column('voice_interview_sessions',
        sa.Column('role_type', sa.String(length=100), nullable=True))
    op.execute("UPDATE voice_interview_sessions SET role_type = 'TECH' WHERE role_type IS NULL")
    op.alter_column('voice_interview_sessions', 'role_type', nullable=False)

    op.add_column('voice_interview_sessions',
        sa.Column('custom_jd_text', sa.Text(), nullable=True))
    op.add_column('voice_interview_sessions',
        sa.Column('intro_enabled', sa.Boolean(), nullable=True))
    op.execute("UPDATE voice_interview_sessions SET intro_enabled = true WHERE intro_enabled IS NULL")
    op.alter_column('voice_interview_sessions', 'intro_enabled', nullable=False)

    op.add_column('voice_interview_sessions',
        sa.Column('tech_enabled', sa.Boolean(), nullable=True))
    op.execute("UPDATE voice_interview_sessions SET tech_enabled = true WHERE tech_enabled IS NULL")
    op.alter_column('voice_interview_sessions', 'tech_enabled', nullable=False)

    op.add_column('voice_interview_sessions',
        sa.Column('project_enabled', sa.Boolean(), nullable=True))
    op.execute("UPDATE voice_interview_sessions SET project_enabled = true WHERE project_enabled IS NULL")
    op.alter_column('voice_interview_sessions', 'project_enabled', nullable=False)

    op.add_column('voice_interview_sessions',
        sa.Column('hr_enabled', sa.Boolean(), nullable=True))
    op.execute("UPDATE voice_interview_sessions SET hr_enabled = true WHERE hr_enabled IS NULL")
    op.alter_column('voice_interview_sessions', 'hr_enabled', nullable=False)

    op.add_column('voice_interview_sessions',
        sa.Column('paused_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('voice_interview_sessions',
        sa.Column('resumed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('voice_interview_sessions',
        sa.Column('evaluate_error', sa.String(length=500), nullable=True))
    op.add_column('voice_interview_sessions',
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True))
    op.add_column('voice_interview_sessions',
        sa.Column('updated_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True))
    op.execute("UPDATE voice_interview_sessions SET created_at = started_at, updated_at = started_at WHERE created_at IS NULL")
    op.alter_column('voice_interview_sessions', 'created_at', nullable=False)
    op.alter_column('voice_interview_sessions', 'updated_at', nullable=False)

    # ── voice_interview_messages: timestamp ────────────────
    op.add_column('voice_interview_messages',
        sa.Column('timestamp', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=True))
    op.execute("UPDATE voice_interview_messages SET timestamp = created_at WHERE timestamp IS NULL")
    op.alter_column('voice_interview_messages', 'timestamp', nullable=False)

    # ── 新建 voice_interview_evaluations 表 ────────────────
    op.create_table('voice_interview_evaluations',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('session_id', sa.BigInteger(), nullable=False),
        sa.Column('overall_score', sa.Integer(), nullable=True),
        sa.Column('overall_feedback', sa.Text(), nullable=True),
        sa.Column('question_evaluations_json', sa.Text(), nullable=True),
        sa.Column('strengths_json', sa.Text(), nullable=True),
        sa.Column('improvements_json', sa.Text(), nullable=True),
        sa.Column('reference_answers_json', sa.Text(), nullable=True),
        sa.Column('interviewer_role', sa.String(length=100), nullable=True),
        sa.Column('interview_date', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True),
                  server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_voice_interview_evaluations_session_id',
                    'voice_interview_evaluations', ['session_id'], unique=True)


def downgrade() -> None:
    op.drop_index('ix_voice_interview_evaluations_session_id',
                  table_name='voice_interview_evaluations')
    op.drop_table('voice_interview_evaluations')

    op.drop_column('voice_interview_messages', 'timestamp')
    op.drop_column('voice_interview_sessions', 'updated_at')
    op.drop_column('voice_interview_sessions', 'created_at')
    op.drop_column('voice_interview_sessions', 'evaluate_error')
    op.drop_column('voice_interview_sessions', 'resumed_at')
    op.drop_column('voice_interview_sessions', 'paused_at')
    op.drop_column('voice_interview_sessions', 'hr_enabled')
    op.drop_column('voice_interview_sessions', 'project_enabled')
    op.drop_column('voice_interview_sessions', 'tech_enabled')
    op.drop_column('voice_interview_sessions', 'intro_enabled')
    op.drop_column('voice_interview_sessions', 'custom_jd_text')
    op.drop_column('voice_interview_sessions', 'role_type')
    op.drop_column('rag_chat_sessions', 'status')
    op.drop_column('rag_chat_messages', 'updated_at')
    op.drop_column('rag_chat_messages', 'created_at')
    op.drop_constraint('uk_interview_answer_session_question', 'interview_answers')
    op.drop_column('interview_answers', 'answered_at')
    op.drop_column('knowledge_bases', 'last_accessed_at')
    op.drop_column('resumes', 'last_accessed_at')
