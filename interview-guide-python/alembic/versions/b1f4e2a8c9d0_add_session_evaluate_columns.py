"""add session evaluate columns

Revision ID: b1f4e2a8c9d0
Revises: a3db933c71f5
Create Date: 2026-06-30 12:30:00.000000
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b1f4e2a8c9d0'
down_revision: Union[str, None] = 'a3db933c71f5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'interview_sessions',
        sa.Column('evaluate_error', sa.Text(), nullable=True),
    )
    op.add_column(
        'interview_sessions',
        sa.Column('category_scores_json', sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column('interview_sessions', 'category_scores_json')
    op.drop_column('interview_sessions', 'evaluate_error')
