import logging

import cv2
import numpy as np
from temporalio import activity

from bodyscript_contracts import ExtractInput, ExtractResult
from bodyscript_contracts.queues import Activity
from bodyscript_core.extraction import PreparedSheet, sheet_texts, values_from_texts
from bodyscript_core.validation import clean_inbody, validate
from bodyscript_kit.storage import ObjectStore

log = logging.getLogger(__name__)


class ExtractionActivities:
    def __init__(self, store: ObjectStore):
        self.store = store

    def _load(self, job: ExtractInput) -> PreparedSheet:
        prepared = job.prepared
        if prepared.text_key:
            return PreparedSheet(source=prepared.source, text=self.store.get(prepared.text_key).decode())
        images = []
        for key in prepared.image_keys:
            image = cv2.imdecode(np.frombuffer(self.store.get(key), np.uint8), cv2.IMREAD_UNCHANGED)
            if image is None:
                raise RuntimeError(f"prepared image {key} could not be decoded")
            images.append(np.asarray(image))
        return PreparedSheet(source=prepared.source, images=images)

    @activity.defn(name=Activity.EXTRACT_VALUES)
    def extract(self, job: ExtractInput) -> ExtractResult:
        """OCR (if needed), pick values that agree with body physics, and flag what still looks wrong."""
        sheet = self._load(job)
        values = clean_inbody(values_from_texts(sheet_texts(sheet), from_photo=sheet.from_photo))
        flags = validate(values)
        log.info("scan %s: read %s, %d flags", job.scan_id, sheet.source, len(flags))
        return ExtractResult(values=values, flags=flags)
