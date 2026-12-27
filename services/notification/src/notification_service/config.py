from bodyscript_kit import ServiceSettings


class NotificationSettings(ServiceSettings):
    service_name: str = "notification"
    fcm_credentials_file: str | None = None  # Firebase service account JSON; without it pushes are only logged
    fcm_project_id: str | None = None
