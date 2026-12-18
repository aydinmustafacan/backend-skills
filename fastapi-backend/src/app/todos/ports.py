"""What todos needs from outside, declared on todos' own terms.

todos never imports another feature module. ``general`` binds an adapter to this port; when nothing does,
the no-op default keeps todos working on its own.
"""

from abc import ABC, abstractmethod


class ShoppingList(ABC):
    @abstractmethod
    async def add(self, owner_id: str, item: str, quantity: int) -> None:
        """Put ``quantity`` x ``item`` on the owner's shopping list."""


class NoShoppingList(ShoppingList):
    async def add(self, owner_id: str, item: str, quantity: int) -> None:
        pass
