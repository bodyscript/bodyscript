"""BodyScript data science core: read InBody sheets, check values, compute nutrition, build plans.

Originally written by Faraz Faiyazazar as standalone scripts; packaged so every service
uses the same tested code (decision D15). `validation` and `nutrition` have no heavy
dependencies; `extraction` needs the [extraction] extra and `planning` the [planning] extra.
"""

from typing import TYPE_CHECKING, Any

__version__ = "0.1.0"
__all__ = ["process", "process_data"]

if TYPE_CHECKING:
    from .pipeline import process, process_data


def __getattr__(name: str) -> Any:
    # imported on first use, so `import bodyscript_core.validation` doesn't load OpenCV
    if name in __all__:
        from . import pipeline

        return getattr(pipeline, name)
    raise AttributeError(name)
