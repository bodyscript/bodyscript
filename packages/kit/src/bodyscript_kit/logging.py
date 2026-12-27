import logging
import sys


def setup_logging(level: str, service: str) -> None:
    """One log format for every service: easy to read locally, easy to parse in Grafana Loki."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        logging.Formatter(f"%(asctime)s level=%(levelname)s service={service} logger=%(name)s msg=%(message)s")
    )
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level.upper())
    for noisy in ("aio_pika", "aiormq", "botocore", "urllib3", "temporalio.activity"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
