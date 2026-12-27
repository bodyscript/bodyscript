"""Domain events on RabbitMQ (decision D7)."""

import json
import logging
from collections.abc import Awaitable, Callable
from typing import Protocol

import aio_pika

from bodyscript_contracts import EVENTS_EXCHANGE, Event

log = logging.getLogger(__name__)


class EventPublisher(Protocol):
    async def publish(self, event: Event) -> None: ...


class MemoryPublisher:
    """Keeps events in a list. Used in tests and when RabbitMQ is not configured."""

    def __init__(self) -> None:
        self.events: list[Event] = []

    async def publish(self, event: Event) -> None:
        self.events.append(event)
        log.info("event %s for %s (not sent: no RabbitMQ configured)", event.type, event.subject)


class RabbitPublisher:
    def __init__(self, url: str):
        self.url = url
        self._connection: aio_pika.abc.AbstractRobustConnection | None = None
        self._exchange: aio_pika.abc.AbstractExchange | None = None

    async def _get_exchange(self) -> aio_pika.abc.AbstractExchange:
        if self._exchange is None:
            self._connection = await aio_pika.connect_robust(self.url)
            channel = await self._connection.channel(publisher_confirms=True)
            self._exchange = await channel.declare_exchange(EVENTS_EXCHANGE, aio_pika.ExchangeType.TOPIC, durable=True)
        return self._exchange

    async def publish(self, event: Event) -> None:
        exchange = await self._get_exchange()
        message = aio_pika.Message(
            body=event.model_dump_json().encode(),
            content_type="application/json",
            message_id=str(event.id),
            type=event.type,
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        )
        await exchange.publish(message, routing_key=event.type)

    async def close(self) -> None:
        if self._connection is not None:
            await self._connection.close()


def publisher_for(url: str | None) -> EventPublisher:
    return RabbitPublisher(url) if url else MemoryPublisher()


async def consume(
    url: str, queue: str, routing_keys: list[str], handler: Callable[[Event], Awaitable[None]]
) -> aio_pika.abc.AbstractRobustConnection:
    """Listen for events. A failing handler sends the message back once, then drops it with a log line."""
    connection = await aio_pika.connect_robust(url)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=10)
    exchange = await channel.declare_exchange(EVENTS_EXCHANGE, aio_pika.ExchangeType.TOPIC, durable=True)
    q = await channel.declare_queue(queue, durable=True)
    for key in routing_keys:
        await q.bind(exchange, routing_key=key)

    async def on_message(message: aio_pika.abc.AbstractIncomingMessage) -> None:
        try:
            event = Event.model_validate(json.loads(message.body))
            await handler(event)
            await message.ack()
        except Exception:
            log.exception("could not handle event %s", message.message_id)
            await message.reject(requeue=not message.redelivered)

    await q.consume(on_message)
    return connection
