from time import monotonic


class SubmissionRateLimiter:
    """Single-event-loop, per-process admission control. Status and OPTIONS pass through."""

    def __init__(self, submit_path: str, limit: int) -> None:
        self._submit_path = submit_path
        self._submissions_per_minute = limit
        self._submissions_by_client: dict[str, int] = {}
        self._minute = 0

    def accepts(self, method: str, path: str, client: str) -> bool:
        if method != "POST" or path != self._submit_path:
            return True
        minute = int(monotonic() // 60)
        if minute != self._minute:
            self._submissions_by_client.clear()
            self._minute = minute
        if client not in self._submissions_by_client and len(self._submissions_by_client) >= 10000:
            return False
        submission_count = self._submissions_by_client.get(client, 0)
        if submission_count >= self._submissions_per_minute:
            return False
        self._submissions_by_client[client] = submission_count + 1
        return True


# Preserve the original import for existing callers.
Traffic = SubmissionRateLimiter
