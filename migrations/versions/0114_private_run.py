"""A turn of a person's conversation is marked private, and so is a request it raises
(ADR-0325 §7, DEC-0248).

Revision: 0114
Revises: 0113

What this adds: two columns. `run.private`, false unless set: the conversation sets it when it
starts a turn's run, and no reader sees a run that carries it, whatever the conversation
process is called at the time. `decision_request.private_to`, empty unless set: the person
whose turn raised the request, its one reader.

The previous release neither reads nor writes either column (ADR-0093). A run it creates takes
the default, false, and a request it raises none; a row it writes again keeps the value stored,
because a write names only the columns it knows. Runs stored before this revision are marked
when an instance of this release starts with the conversation process named
(`mark_earlier_turns`, ADR-0325 §7): the migration does not know that name.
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
    op.add_column("decision_request", sa.Column("private_to", sa.Text))


def downgrade() -> None:
    # Potentially destructive: never without asking (CLAUDE.md §9).
    op.drop_column("decision_request", "private_to")
    op.drop_column("run", "private")
