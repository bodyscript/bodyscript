"""Notification texts in English and Turkish (decision D3)."""

from bodyscript_contracts import EventType

TEXTS: dict[str, dict[str, tuple[str, str]]] = {
    "scan_needs_confirmation": {
        "en": ("Check your scan values", "Please confirm the values we read from your InBody sheet."),
        "tr": ("Tarama değerlerini kontrol et", "InBody sonucundan okuduğumuz değerleri lütfen onayla."),
    },
    "plan_ready": {
        "en": ("Your plan is ready", "Your new workout and meal plan are ready."),
        "tr": ("Planın hazır", "Yeni antrenman ve beslenme planın hazır."),
    },
    "targets_ready": {
        "en": ("Your results are ready", "Your daily calorie and protein targets are ready."),
        "tr": ("Sonuçların hazır", "Günlük kalori ve protein hedeflerin hazır."),
    },
    "scan_failed": {
        "en": ("We couldn't read your sheet", "Please upload a clearer photo or the PDF of your InBody sheet."),
        "tr": ("Sonucunu okuyamadık", "Lütfen InBody sonucunun daha net bir fotoğrafını ya da PDF'ini yükle."),
    },
}


def kind_for(event_type: str, data: dict) -> str | None:
    if event_type == EventType.SCAN_NEEDS_CONFIRMATION:
        return "scan_needs_confirmation"
    if event_type == EventType.SCAN_COMPLETED:
        return "plan_ready" if data.get("has_plan") else "targets_ready"
    if event_type == EventType.SCAN_FAILED:
        return "scan_failed"
    return None


def text(kind: str, language: str) -> tuple[str, str]:
    texts = TEXTS[kind]
    return texts.get(language, texts["en"])
