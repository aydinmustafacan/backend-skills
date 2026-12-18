from typing import Any
from uuid import UUID

from sqlalchemy import Index, String, select, text, update
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, Database, is_unique_violation
from app.core.errors import ConcurrentModificationError, DuplicateError
from app.shopping.basket.model import Basket, BasketItem, BasketStatus
from app.shopping.basket.repository import BasketRepository


class BasketRow(Base):
    """The basket is one aggregate, so its items are a JSONB column: one row, one version, one write."""

    __tablename__ = "baskets"
    __table_args__ = (
        # One open basket per owner. A concurrent second insert fails, and the service reads the winner.
        Index(
            "uq_baskets_open_owner",
            "owner_id",
            unique=True,
            postgresql_where=text("status = 'open'"),
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(36), index=True)
    status: Mapped[str] = mapped_column(String(20))
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    version: Mapped[int]


def _items(basket: Basket) -> list[dict[str, Any]]:
    return [
        {"name": item.name, "quantity": item.quantity, "unit_price_cents": item.unit_price_cents}
        for item in basket.items
    ]


def _entity(row: BasketRow) -> Basket:
    return Basket(
        owner_id=row.owner_id,
        items=[BasketItem(**item) for item in row.items],
        status=BasketStatus(row.status),
        version=row.version,
        id=row.id,
    )


class SqlBasketRepository(BasketRepository):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def find_open(self, owner_id: str) -> Basket | None:
        async with self._database.transaction() as session:
            row = await session.scalar(
                select(BasketRow).where(
                    BasketRow.owner_id == owner_id, BasketRow.status == BasketStatus.OPEN.value
                )
            )
            return _entity(row) if row is not None else None

    async def insert(self, basket: Basket) -> Basket:
        try:
            async with self._database.transaction() as session:
                session.add(
                    BasketRow(
                        id=basket.id,
                        owner_id=basket.owner_id,
                        status=basket.status.value,
                        items=_items(basket),
                        version=basket.version,
                    )
                )
        except IntegrityError as error:
            if is_unique_violation(error):
                raise DuplicateError("an open basket already exists") from None
            raise
        return basket

    async def update(self, basket: Basket) -> Basket:
        async with self._database.transaction() as session:
            new_version = await session.scalar(
                update(BasketRow)
                .where(BasketRow.id == basket.id, BasketRow.version == basket.version)
                .values(status=basket.status.value, items=_items(basket), version=BasketRow.version + 1)
                .returning(BasketRow.version)
            )
        if new_version is None:
            raise ConcurrentModificationError()
        basket.version = new_version
        return basket

    async def find_checked_out(self, owner_id: str) -> list[Basket]:
        async with self._database.transaction() as session:
            rows = await session.scalars(
                select(BasketRow).where(
                    BasketRow.owner_id == owner_id, BasketRow.status == BasketStatus.CHECKED_OUT.value
                )
            )
            return [_entity(row) for row in rows]
