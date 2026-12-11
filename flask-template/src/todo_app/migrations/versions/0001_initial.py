"""Create to-do lists and items.

Revision ID: 0001_initial
Revises:
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

from todo_app.repositories.sql import UtcDateTime

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "todo_lists",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("created_at", UtcDateTime(), nullable=False),
        sa.Column("updated_at", UtcDateTime(), nullable=False),
    )
    op.create_index("ix_todo_lists_created_at_id", "todo_lists", ["created_at", "id"])
    op.create_table(
        "todo_items",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "list_id",
            sa.String(length=36),
            sa.ForeignKey("todo_lists.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("completed", sa.Boolean(), nullable=False),
        sa.Column("created_at", UtcDateTime(), nullable=False),
        sa.Column("updated_at", UtcDateTime(), nullable=False),
    )
    op.create_index(
        "ix_todo_items_list_id_created_at_id", "todo_items", ["list_id", "created_at", "id"]
    )


def downgrade() -> None:
    op.drop_index("ix_todo_items_list_id_created_at_id", table_name="todo_items")
    op.drop_table("todo_items")
    op.drop_index("ix_todo_lists_created_at_id", table_name="todo_lists")
    op.drop_table("todo_lists")
