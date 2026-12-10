"""Configuration, injectable as `Settings`. Values come from Java (Spring's Environment), so every context
in the pool sees the same ones.

Read settings in a constructor and validate them there: classes are resolved at boot, so a missing or bad
value stops the app from starting instead of failing the first request that needs it."""


from core.host import from_host


class ConfigurationError(Exception):
    """A setting is missing or invalid. Raised at boot, so the app does not start half-configured."""


class Settings:
    def __init__(self, host=None, values: dict[str, str] | None = None):
        self._host = from_host(host)
        self._values = values or {}  # for tests that build an Application in Python

    def get(self, name: str, default: str | None = None) -> str | None:
        value = self._values.get(name)
        if value is None and self._host is not None:
            value = from_host(self._host.get(name))
        return default if value is None or str(value).strip() == "" else str(value).strip()

    def require(self, name: str) -> str:
        value = self.get(name)
        if value is None:
            raise ConfigurationError(f"missing setting '{name}' "
                                     f"(environment variable {name.upper().replace('.', '_').replace('-', '_')})")
        return value

    def get_list(self, name: str) -> list[str]:
        """Comma-separated values; an empty list if not set."""
        return [v.strip() for v in (self.get(name) or "").split(",") if v.strip()]

    def get_int(self, name: str, default: int | None = None) -> int | None:
        value = self.get(name)
        if value is None:
            return default
        try:
            return int(value)
        except ValueError:
            raise ConfigurationError(f"setting '{name}' must be an integer, got '{value}'") from None
