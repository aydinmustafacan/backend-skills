from sqlalchemy import String, select, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, Database, is_unique_violation
from app.core.errors import DuplicateError
from app.security.users.model import User
from app.security.users.repository import UserRepository


class UserRow(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    roles: Mapped[list[str]] = mapped_column(JSONB)


def _entity(row: UserRow) -> User:
    return User(email=row.email, password_hash=row.password_hash, roles=frozenset(row.roles), id=row.id)


class SqlUserRepository(UserRepository):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def insert(self, user: User) -> User:
        try:
            async with self._database.transaction() as session:
                session.add(
                    UserRow(
                        id=user.id,
                        email=user.email,
                        password_hash=user.password_hash,
                        roles=sorted(user.roles),
                    )
                )
        except IntegrityError as error:
            if is_unique_violation(error):
                raise DuplicateError("a user with this email already exists") from None
            raise
        return user

    async def update(self, user: User) -> User:
        async with self._database.transaction() as session:
            await session.execute(
                update(UserRow)
                .where(UserRow.id == user.id)
                .values(email=user.email, password_hash=user.password_hash, roles=sorted(user.roles))
            )
        return user

    async def find(self, user_id: str) -> User | None:
        async with self._database.transaction() as session:
            row = await session.get(UserRow, user_id)
            return _entity(row) if row is not None else None

    async def find_by_email(self, email: str) -> User | None:
        async with self._database.transaction() as session:
            row = await session.scalar(select(UserRow).where(UserRow.email == email))
            return _entity(row) if row is not None else None
