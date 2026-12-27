import uuid

from bodyscript_contracts import ScanStatus, ScanUpdate
from bodyscript_kit.db import Database
from bodyscript_kit.events import MemoryPublisher
from scan_service.activities import ScanActivities
from scan_service.models import Scan


async def test_updates_are_saved_and_announced(tmp_path):
    db = Database(f"sqlite+aiosqlite:///{tmp_path}/a.db")
    await db.create_all()
    scan_id = uuid.uuid4()
    async with db.sessions() as session:
        session.add(
            Scan(
                id=scan_id,
                user_id="u1",
                status="uploaded",
                filename="a.pdf",
                content_type="application/pdf",
                object_key="k",
                answers={"goal": "lose_fat"},
                flags=[],
                values={
                    "weight_kg": 89.7,
                    "bfm_kg": 31.6,
                    "smm_kg": 29.9,
                    "pbf_percent": 35.2,
                    "ffm_kg": 58.1,
                    "bmr_kcal": 1624,
                },
                nutrition={"calories_kcal": 1913, "adjustment_percent": -5},
            )
        )
        await session.commit()

    publisher = MemoryPublisher()
    acts = ScanActivities(db.sessions, publisher)
    await acts.record_scan_update(ScanUpdate(scan_id=scan_id, status=ScanStatus.EXTRACTING, source="pdf"))
    assert publisher.events == []  # in-between steps are not events
    await acts.record_scan_update(ScanUpdate(scan_id=scan_id, status=ScanStatus.COMPLETED, plan={"days": []}))

    async with db.sessions() as session:
        scan = await session.get(Scan, scan_id)
        assert scan.status == "completed"
        assert scan.source == "pdf"
        assert scan.plan == {"days": []}
        assert scan.completed_at is not None
    event = publisher.events[0]
    assert (event.type, event.subject, event.data["has_plan"]) == ("scan.completed", "u1", True)
    assert event.data["goal"] == "lose_fat"
    assert event.data["values"]["bfm_kg"] == 31.6
    assert (event.data["calories_kcal"], event.data["adjustment_percent"]) == (1913, -5)
    assert event.data["measured_at"]

    # a scan deleted mid-way is skipped quietly
    await acts.record_scan_update(ScanUpdate(scan_id=uuid.uuid4(), status=ScanStatus.COMPLETED))
    await db.dispose()
