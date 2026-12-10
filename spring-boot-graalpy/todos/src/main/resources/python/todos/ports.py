"""What todos needs from outside, declared on todos' own terms.

todos never imports another feature module. A composing module (general) binds an adapter to this port;
when none does, the no-op default keeps todos working on its own.
"""
from abc import ABC, abstractmethod


class ShoppingList(ABC):
    @abstractmethod
    def add(self, owner_id: int, item: str, quantity: int) -> None:
        """Put `quantity` x `item` on the owner's shopping list."""


class NoShoppingList(ShoppingList):
    def add(self, owner_id: int, item: str, quantity: int) -> None:
        pass
