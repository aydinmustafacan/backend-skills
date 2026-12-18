from app.core.clock import Clock


class DescriptionService:
    """Shared by lists and items. The schema has already trimmed it and checked its length."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock

    def process(self, description: str) -> str:
        timestamp = self._clock.now().isoformat(timespec="seconds")
        return f"{description}\nProcessed at: {timestamp}"
