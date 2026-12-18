from uuid import UUID

from sqlalchemy import BigInteger, String, delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, Database, is_unique_violation
from app.core.errors import DuplicateError
from app.shopping.items.model import Item
from app.shopping.items.repository import ItemRepository


class CatalogItemRow(Base):
    __tablename__ = "catalog_items"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    unit_price_cents: Mapped[int] = mapped_column(BigInteger)


def _entity(row: CatalogItemRow) -> Item:
    return Item(name=row.name, unit_price_cents=row.unit_price_cents, id=row.id)


class SqlItemRepository(ItemRepository):
    def __init__(self, database: Database) -> None:
        self._database = database

    async def insert(self, item: Item) -> Item:
        try:
            async with self._database.transaction() as session:
                session.add(
                    CatalogItemRow(id=item.id, name=item.name, unit_price_cents=item.unit_price_cents)
                )
        except IntegrityError as error:
            if is_unique_violation(error):
                raise DuplicateError() from None
            raise
        return item

    async def find_all(self) -> list[Item]:
        async with self._database.transaction() as session:
            rows = await session.scalars(select(CatalogItemRow).order_by(CatalogItemRow.name))
            return [_entity(row) for row in rows]

    async def find(self, item_id: UUID) -> Item | None:
        async with self._database.transaction() as session:
            row = await session.get(CatalogItemRow, item_id)
            return _entity(row) if row is not None else None

    async def find_by_name(self, name: str) -> Item | None:
        async with self._database.transaction() as session:
            row = await session.scalar(select(CatalogItemRow).where(CatalogItemRow.name == name))
            return _entity(row) if row is not None else None

    async def update(self, item: Item) -> Item:
        async with self._database.transaction() as session:
            await session.execute(
                update(CatalogItemRow)
                .where(CatalogItemRow.id == item.id)
                .values(name=item.name, unit_price_cents=item.unit_price_cents)
            )
        return item

    async def delete(self, item_id: UUID) -> bool:
        async with self._database.transaction() as session:
            deleted = await session.scalar(
                delete(CatalogItemRow).where(CatalogItemRow.id == item_id).returning(CatalogItemRow.id)
            )
            return deleted is not None
