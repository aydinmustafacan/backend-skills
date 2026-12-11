"""Add users and refresh tokens, and give every to-do list an owner.

Lists created before this revision have no owner, so they move to a placeholder account
that cannot log in. The README explains how to hand them to a real user.

Revision ID: 0002_users_and_auth
Revises: 0001_initial
"""

from __future__ import annotations

from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

from todo_app.repositories.sql import UtcDateTime

revision = "0002_users_and_auth"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

LEGACY_OWNER_ID = "00000000-0000-0000-0000-000000000000"
# `.invalid` is a reserved domain, so registration can never claim this address.
LEGACY_OWNER_EMAIL = "legacy-owner@example.invalid"
# Not a valid Argon2 hash, so no password can ever match it.
UNUSABLE_PASSWORD_HASH = "!"


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("email", sa.String(length=254), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", UtcDateTime(), nullable=False),
        sa.Column("updated_at", UtcDateTime(), nullable=False),
    )
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("family_id", sa.String(length=36), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("expires_at", UtcDateTime(), nullable=False),
        sa.Column("revoked_at", UtcDateTime(), nullable=True),
        sa.Column("created_at", UtcDateTime(), nullable=False),
        sa.Column("updated_at", UtcDateTime(), nullable=False),
    )
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])
    op.create_index("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"])

    with op.batch_alter_table("todo_lists") as batch:
        batch.add_column(sa.Column("owner_id", sa.String(length=36), nullable=True))

    _assign_existing_lists_to_legacy_owner()

    with op.batch_alter_table("todo_lists") as batch:
        batch.alter_column("owner_id", existing_type=sa.String(length=36), nullable=False)
        batch.drop_index("ix_todo_lists_created_at_id")
        batch.create_index("ix_todo_lists_owner_id_created_at_id", ["owner_id", "created_at", "id"])
        batch.create_foreign_key(
            "fk_todo_lists_owner_id_users", "users", ["owner_id"], ["id"], ondelete="CASCADE"
        )


def _assign_existing_lists_to_legacy_owner() -> None:
    connection = op.get_bind()
    lists = sa.table("todo_lists", sa.column("id"), sa.column("owner_id"))
    if connection.execute(sa.select(lists.c.id).limit(1)).first() is None:
        return

    users = sa.table(
        "users",
        sa.column("id"),
        sa.column("email"),
        sa.column("password_hash"),
        sa.column("created_at", UtcDateTime()),
        sa.column("updated_at", UtcDateTime()),
    )
    now = datetime.now(UTC)
    connection.execute(
        users.insert().values(
            id=LEGACY_OWNER_ID,
            email=LEGACY_OWNER_EMAIL,
            password_hash=UNUSABLE_PASSWORD_HASH,
            created_at=now,
            updated_at=now,
        )
    )
    connection.execute(lists.update().values(owner_id=LEGACY_OWNER_ID))


def downgrade() -> None:
    with op.batch_alter_table("todo_lists") as batch:
        batch.drop_constraint("fk_todo_lists_owner_id_users", type_="foreignkey")
        batch.drop_index("ix_todo_lists_owner_id_created_at_id")
        batch.create_index("ix_todo_lists_created_at_id", ["created_at", "id"])
        batch.drop_column("owner_id")
    op.drop_index("ix_refresh_tokens_expires_at", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_family_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")
    op.drop_table("users")
