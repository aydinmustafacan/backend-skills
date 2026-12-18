import pytest

from app.core.errors import BadRequestError
from app.shopping.basket.model import MAX_QUANTITY, Basket


def test_total_is_quantity_times_price_summed_over_items() -> None:
    basket = Basket("ada")

    basket.add("Coffee", 2, 750)
    basket.add("Tea", 1, 325)

    assert basket.total_cents == 1_825


def test_adding_an_item_again_merges_by_name_ignoring_case_and_spaces() -> None:
    basket = Basket("ada")

    basket.add("Coffee", 2, 750)
    basket.add("  coffee ", 3, 750)

    assert [(item.name, item.quantity) for item in basket.items] == [("coffee", 5)]


def test_a_priced_add_fills_in_an_unpriced_item() -> None:
    basket = Basket("ada")

    basket.add("Milk", 1, 0)
    basket.add("Milk", 1, 120)

    assert basket.total_cents == 240


def test_an_unpriced_add_keeps_the_known_price() -> None:
    basket = Basket("ada")

    basket.add("Milk", 1, 120)
    basket.add("Milk", 1, 0)

    assert basket.total_cents == 240


def test_removing_an_item_lowers_the_total() -> None:
    basket = Basket("ada")
    basket.add("Coffee", 2, 750)
    basket.add("Tea", 1, 325)

    removed = basket.remove("TEA")

    assert removed
    assert basket.total_cents == 1_500


def test_a_quantity_over_the_maximum_is_rejected() -> None:
    basket = Basket("ada")
    basket.add("Coffee", MAX_QUANTITY, 1)

    with pytest.raises(BadRequestError):
        basket.add("Coffee", 1, 1)
