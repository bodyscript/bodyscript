from bodyscript_kit import ServiceSettings


class ScanSettings(ServiceSettings):
    service_name: str = "scan"
    max_upload_mb: int = 15
    always_confirm: bool = False  # ask users to confirm values even for clean PDFs
    # Each upload costs OCR time and AI requests, so an account gets enough for real use and for trying the app out.
    uploads_per_10_minutes: int = 6
    uploads_per_day: int = 20
    # Everything still being worked on, from everyone. Past this a new sheet would wait too long to be worth taking.
    max_scans_in_progress: int = 150


ALLOWED_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".heic": "image/heic",
    ".heif": "image/heif",
}
