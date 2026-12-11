"""UserRepository on the Django ORM (SQLite, PostgreSQL, MySQL via DATABASE_URL)."""

from uuid import UUID

from django.db import IntegrityError, transaction

from users import models as orm
from users.domain import User, UsernameAlreadyTaken
from users.repositories.user_repository import UserRepository


def _to_entity(row: orm.User) -> User:
    return User(
        id=row.id,
        username=row.username,
        password_hash=row.password,
        created_at=row.date_joined,
    )


class DjangoUserRepository(UserRepository):
    def add(self, user: User) -> None:
        row = orm.User(
            id=user.id,
            username=user.username,
            password=user.password_hash,
            date_joined=user.created_at,
        )
        try:
            with transaction.atomic():
                row.save(force_insert=True)
        except IntegrityError as exc:
            raise UsernameAlreadyTaken() from exc

    def find_by_id(self, user_id: UUID) -> User | None:
        row = orm.User.objects.filter(pk=user_id).first()
        return _to_entity(row) if row else None

    def find_by_username(self, username: str) -> User | None:
        row = orm.User.objects.filter(username=username).first()
        return _to_entity(row) if row else None
