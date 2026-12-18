"""Configuration from environment variables.

Settings are optional at boot: a feature whose setting is missing answers 503 (``NotConfiguredError``). A
value that is set but invalid stops the boot. Error messages name the setting, never its value.
"""

import os
from collections.abc import Mapping


class Environment:
    def __init__(self, values: Mapping[str, str] | None = None) -> None:
        self._values = dict(os.environ if values is None else values)

    def get(self, name: str) -> str | None:
        """The value, or None when it is unset or empty."""
        return self._values.get(name) or None

    def get_int(self, name: str, default: int, *, minimum: int = 1) -> int:
        raw = self.get(name)
        if raw is None:
            return default
        try:
            value = int(raw)
        except ValueError:
            raise ValueError(f"{name} must be an integer") from None
        if value < minimum:
            raise ValueError(f"{name} must be at least {minimum}")
        return value
