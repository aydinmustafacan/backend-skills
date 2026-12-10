from core import Repository
from shopping.basket.models.basket import OPEN, Basket


class BasketRepository(Repository[Basket]):
    collection = "baskets"

    def find_open(self, owner_id: int) -> Basket | None:
        return next(iter(self.find_all(owner_id=owner_id, status=OPEN)), None)
