"""yosr-data-check: audit supervised fine-tuning datasets before training."""
from importlib.metadata import PackageNotFoundError, version as _version

try:
    __version__ = _version("yosr-data-check")
except PackageNotFoundError:  # pragma: no cover - source tree without install
    __version__ = "0.0.0+unknown"


def __getattr__(name):
    if name == "run_audit":
        from .audit import run_audit

        return run_audit
    raise AttributeError(name)


__all__ = ["__version__", "run_audit"]
