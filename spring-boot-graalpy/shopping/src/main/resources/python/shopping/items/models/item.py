from dataclasses import dataclass


@dataclass
class Item:
    name: str          # normalised: stripped, lower case (see normalise_name)
    unit_price: float
    id: int | None = None


def normalise_name(name: str) -> str:
    return name.strip().lower()
