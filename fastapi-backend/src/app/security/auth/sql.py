from datetime import datetime

from sqlalchemy import ForeignKey, String, select, update
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, Database, UtcDateTime
from app.security.auth.model import RefreshToken
from app.security.auth.repository import RefreshTokenRepository


class RefreshTokenRow(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True)
    family_id: Mapped[str] = mapped_column(String(36), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    used: Mapped[bool]
    revoked: Mapped[bool]


class SqlRefreshTokenRepository(RefreshTokenRepository):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def insert(self, token: RefreshToken) -> None:
        async with self._database.transaction() as session:
            session.add(
                RefreshTokenRow(
                    id=token.id,
                    user_id=token.user_id,
                    family_id=token.family_id,
                    token_hash=token.token_hash,
                    expires_at=token.expires_at,
                    used=token.used,
                    revoked=token.revoked,
                )
            )

    async def find_by_hash(self, token_hash: str) -> RefreshToken | None:
        async with self._database.transaction() as session:
            row = await session.scalar(
                select(RefreshTokenRow).where(RefreshTokenRow.token_hash == token_hash)
            )
            if row is None:
                return None
            return RefreshToken(
                user_id=row.user_id,
                family_id=row.family_id,
                token_hash=row.token_hash,
                expires_at=row.expires_at,
                used=row.used,
                revoked=row.revoked,
                id=row.id,
            )

    async def mark_used(self, token_id: str) -> bool:
        # A conditional UPDATE is the compare-and-set: of two concurrent refreshes, one changes the row.
        async with self._database.transaction() as session:
            used_id = await session.scalar(
                update(RefreshTokenRow)
                .where(RefreshTokenRow.id == token_id, RefreshTokenRow.used.is_(False))
                .values(used=True)
                .returning(RefreshTokenRow.id)
            )
            return used_id is not None

    async def revoke_family(self, family_id: str) -> None:
        async with self._database.transaction() as session:
            await session.execute(
                update(RefreshTokenRow).where(RefreshTokenRow.family_id == family_id).values(revoked=True)
            )
