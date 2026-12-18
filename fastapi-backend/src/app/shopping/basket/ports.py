"""What the basket needs from outside the shopping module, declared on its own terms.

shopping never imports another feature module. ``general`` binds an adapter to this port; when nothing does,
the no-op default keeps the basket working on its own.
"""

from abc import ABC, abstractmethod

from app.shopping.basket.model import Basket


class CheckoutListener(ABC):
    @abstractmethod
    async def basket_checked_out(self, basket: Basket) -> None:
        """Called after a basket has been checked out."""


class NoCheckoutListener(CheckoutListener):
    async def basket_checked_out(self, basket: Basket) -> None:
        pass
