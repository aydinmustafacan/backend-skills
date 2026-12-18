from dataclasses import dataclass, field
from uuid import uuid4


@dataclass(slots=True)
class User:
    email: str
    password_hash: str
    roles: frozenset[str] = frozenset()
    id: str = field(default_factory=lambda: str(uuid4()))


def normalise_email(email: str) -> str:
    return email.strip().lower()
