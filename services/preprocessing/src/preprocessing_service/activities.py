import logging
import tempfile
from pathlib import Path

import cv2
from temporalio import activity

from bodyscript_contracts import PrepareInput, PrepareResult
from bodyscript_contracts.queues import Activity
from bodyscript_core.extraction import prepare_sheet
from bodyscript_kit.storage import ObjectStore

log = logging.getLogger(__name__)


class PreprocessingActivities:
    def __init__(self, store: ObjectStore):
        self.store = store

    @activity.defn(name=Activity.PREPARE_SHEET)
    def prepare(self, job: PrepareInput) -> PrepareResult:
        """Download the upload, clean it up, and store what the extraction step needs."""
        suffix = Path(job.object_key).suffix
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"sheet{suffix}"
            path.write_bytes(self.store.get(job.object_key))
            prepared = prepare_sheet(path)  # raises InBodyReadError with a message for the user

        prefix = f"prepared/{job.scan_id}"
        if prepared.text is not None:
            key = f"{prefix}/text.txt"
            self.store.put(key, prepared.text.encode(), "text/plain; charset=utf-8")
            log.info("scan %s: PDF text layer found", job.scan_id)
            return PrepareResult(source=prepared.source, text_key=key)

        keys = []
        for number, image in enumerate(prepared.images, start=1):
            ok, png = cv2.imencode(".png", image)
            if not ok:
                raise RuntimeError("could not encode a prepared image")
            key = f"{prefix}/version-{number}.png"
            self.store.put(key, png.tobytes(), "image/png")
            keys.append(key)
        log.info("scan %s: %s prepared as %d images", job.scan_id, prepared.source, len(keys))
        return PrepareResult(source=prepared.source, image_keys=keys)
