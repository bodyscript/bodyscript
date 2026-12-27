"""Rate limits per account, counted in Valkey so every container shares the same numbers.

The counters belong to the signed-in account, not to the network address: people in one room (a classroom, an event)
usually share one address, and a limit on that would block them all. The gateway has a much higher limit per address
against floods (infra/compose/traefik/dynamic.yml).

If Valkey is down, requests are let through: a missing counter must not take the app down with it.
"""

import logging
import time
from typing import Protocol

from fastapi import HTTPException, Request, status

log = logging.getLogger(__name__)

TOO_FAST = "You're going a little fast. Please wait a moment and try again."


class Counter(Protocol):
    async def hit(self, key: str, seconds: int) -> tuple[int, int]:
        """Count one use of `key`. Returns the uses in the current window and the seconds until it ends."""
        ...


class MemoryCounter:
    """For tests and single-process runs."""

    def __init__(self) -> None:
        self.windows: dict[str, tuple[int, float]] = {}

    async def hit(self, key: str, seconds: int) -> tuple[int, int]:
        now = time.monotonic()
        count, ends = self.windows.get(key, (0, 0.0))
        if ends <= now:
            count, ends = 0, now + seconds
        self.windows[key] = (count + 1, ends)
        return count + 1, max(1, round(ends - now))


class ValkeyCounter:
    def __init__(self, url: str) -> None:
        import valkey.asyncio as valkey  # imported lazily: services without a limit don't need it

        # Short timeouts: a slow counter may not slow the app down.
        self.client = valkey.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5)

    async def hit(self, key: str, seconds: int) -> tuple[int, int]:
        async with self.client.pipeline(transaction=True) as pipe:
            pipe.incr(key)
            pipe.expire(key, seconds, nx=True)  # only the first use starts the window
            pipe.ttl(key)
            count, _, left = await pipe.execute()
        return count, max(1, left)


def counter_for(url: str | None) -> Counter | None:
    return ValkeyCounter(url) if url else None


async def limit(request: Request, name: str, who: str, allowed: int, seconds: int, message: str = TOO_FAST) -> None:
    """Answer 429 once `who` has used `name` more than `allowed` times in the window. 0 switches a limit off."""
    counter: Counter | None = request.app.state.counter
    if counter is None or allowed <= 0:
        return
    try:
        count, left = await counter.hit(f"limit:{name}:{who}", seconds)
    except Exception as error:  # the client raises many error types; none of them may block a user
        log.warning("rate limit %s not counted: %s", name, error)
        return
    if count > allowed:
        if count == allowed + 1:  # once per window, so a flood does not fill the log too
            log.warning("rate limit %s reached by %s", name, who)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, message, {"Retry-After": str(left)})
