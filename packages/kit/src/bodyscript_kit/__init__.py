"""Shared plumbing for BodyScript services, so each service only holds its own logic."""

from .app import ErrorOut, create_app
from .settings import ServiceSettings

__all__ = ["ErrorOut", "ServiceSettings", "create_app"]
