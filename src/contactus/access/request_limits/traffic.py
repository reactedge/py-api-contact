from time import monotonic


class Traffic:
    """Single-event-loop, per-process admission control. Status and OPTIONS pass through."""

    def __init__(self, submit_path: str, limit: int) -> None:
        self._submit_path = submit_path
        self._limit = limit
        self._counts: dict[str, int] = {}
        self._minute = 0

    def accepts(self, method: str, path: str, client: str) -> bool:
        if method != "POST" or path != self._submit_path:
            return True
        minute = int(monotonic() // 60)
        if minute != self._minute:
            self._counts.clear()
            self._minute = minute
        if client not in self._counts and len(self._counts) >= 10000:
            return False
        used = self._counts.get(client, 0)
        if used >= self._limit:
            return False
        self._counts[client] = used + 1
        return True
