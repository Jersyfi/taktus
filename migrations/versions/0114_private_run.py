"""A run that is a turn of a person's conversation is marked private (ADR-0325 §7, DEC-0248).

Revision: 0114
Revises: 0113

What this adds: one column, `run.private`, false unless set. The conversation sets it when it
starts a turn's run, and no reader sees a run that carries it, whatever the conversation
process is called at the time.

The previous release neither reads nor writes the column (ADR-0093). A run it creates takes the
default, false; a run it writes again keeps the value stored, because a write names only the
columns it knows. Runs stored before this revision stay false: those turns are hidden by the
process the operator names for the conversation, as ADR-0325 §7 says.
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0114"
down_revision = "0113"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "run", sa.Column("private", sa.Boolean, nullable=False, server_default=sa.false())
    )


def downgrade() -> None:
    # Potentially destructive: never without asking (CLAUDE.md §9).
    op.drop_column("run", "private")
