from enum import StrEnum


class TaskQueue(StrEnum):
    """Temporal task queues. Each worker service listens on its own queue."""

    SCAN = "scan"  # the scan workflow and its bookkeeping activities (scan service)
    PREPROCESSING = "preprocessing"
    EXTRACTION = "extraction"  # photos: OCR, many seconds each
    EXTRACTION_TEXT = "extraction-text"  # PDFs with a text layer: instant, so they never wait behind photos
    NUTRITION = "nutrition"
    PLANNER = "planner"
    CATALOG = "catalog"
    PROGRESS = "progress"


class Activity(StrEnum):
    """Activity names, so the workflow never imports worker code."""

    PREPARE_SHEET = "prepare_sheet"
    EXTRACT_VALUES = "extract_values"
    CALCULATE_NUTRITION = "calculate_nutrition"
    GENERATE_PLAN = "generate_plan"
    RECORD_SCAN_UPDATE = "record_scan_update"
    LIST_ALLOWED_EXERCISES = "list_allowed_exercises"
    GET_ADAPTATION = "get_adaptation"
