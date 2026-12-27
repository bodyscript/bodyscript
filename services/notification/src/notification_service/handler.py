import logging

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from bodyscript_contracts import Event, EventType

from . import messages
from .models import Device, Notification, UserSetting
from .push import PushSender

log = logging.getLogger(__name__)


class EventHandler:
    def __init__(self, sessions: async_sessionmaker, sender: PushSender):
        self.sessions = sessions
        self.sender = sender

    async def __call__(self, event: Event) -> None:
        if event.type == EventType.PROFILE_UPDATED:
            await self._remember_language(event)
            return
        if event.type == EventType.ACCOUNT_DELETED:
            await self._forget(event.subject)
            return
        kind = messages.kind_for(event.type, event.data)
        if kind is None:
            return

        async with self.sessions() as session:
            if await session.scalar(select(Notification.id).where(Notification.id == event.id)):
                return  # this event was already handled (RabbitMQ may deliver twice)
            setting = await session.get(UserSetting, event.subject)
            title, body = messages.text(kind, setting.language if setting else "en")
            data = {"kind": kind, "scan_id": str(event.data.get("scan_id", ""))}
            note = Notification(id=event.id, user_id=event.subject, type=kind, title=title, body=body, data=data)
            session.add(note)
            tokens = list(await session.scalars(select(Device.token).where(Device.user_id == event.subject)))
            if tokens:
                note.pushed, invalid = await self.sender.send(tokens, title, body, data)
                if invalid:
                    await session.execute(delete(Device).where(Device.token.in_(invalid)))
            await session.commit()
        log.info("notified %s: %s (%d device(s))", event.subject, kind, len(tokens))

    async def _forget(self, user_id: str) -> None:
        async with self.sessions() as session:
            for table in (Notification, Device, UserSetting):
                await session.execute(delete(table).where(table.user_id == user_id))
            await session.commit()

    async def _remember_language(self, event: Event) -> None:
        language = event.data.get("language")
        if language not in ("en", "tr"):
            return
        async with self.sessions() as session:
            await session.merge(UserSetting(user_id=event.subject, language=language))
            await session.commit()
