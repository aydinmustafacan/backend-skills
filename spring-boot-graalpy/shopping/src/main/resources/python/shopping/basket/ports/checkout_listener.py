"""What the basket needs from outside the shopping module, declared on its own terms.

shopping never imports another feature module. A composing module (general) binds an adapter to this port;
when none does, the no-op default keeps the basket working on its own.
"""
from abc import ABC, abstractmethod

from shopping.basket.models.basket import Basket


class CheckoutListener(ABC):
    @abstractmethod
    def basket_checked_out(self, basket: Basket) -> None:
        """Called after a basket has been checked out."""


class NoCheckoutListener(CheckoutListener):
    def basket_checked_out(self, basket: Basket) -> None:
        pass
