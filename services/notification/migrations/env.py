from bodyscript_kit.db import Base
from bodyscript_kit.migrations import run_migrations
from notification_service import models  # noqa: F401 (registers the tables)

run_migrations(Base.metadata)
