#!/usr/bin/env python
# coding:utf-8
"""
FlexibleLoggerAdapter
---------------------
Wraps the Go-based FlexibleLogger (installed via wheel) to provide
an interface fully compatible with Python's stdlib logging.Logger.

All existing code that calls  self.logger.info / .debug / .warning / .error
will work without any modification.
"""

import logging
import sys

try:
    from flexible_logger import FlexibleLogger as _FlexibleLogger
    _FLEXIBLE_AVAILABLE = True
except ImportError:
    _FLEXIBLE_AVAILABLE = False


class FlexibleLoggerAdapter:
    """
    Drop-in replacement for a stdlib logging.Logger.

    Delegates to the Go-based FlexibleLogger when available;
    gracefully falls back to stdlib logging otherwise.

    Usage
    -----
    from src.utils.flexible_logger_adapter import get_logger

    logger = get_logger("enhanced-backtesting")
    logger.info("Hello, world!")
    """

    # Map stdlib log levels ↔ FlexibleLogger int levels
    _LEVEL_MAP = {
        logging.DEBUG:    0,   # FlexibleLogger.DEBUG
        logging.INFO:     1,   # FlexibleLogger.INFO
        logging.WARNING:  2,   # FlexibleLogger.WARNING
        logging.ERROR:    3,   # FlexibleLogger.ERROR
        logging.CRITICAL: 3,   # treat CRITICAL as ERROR
    }

    def __init__(
        self,
        name: str,
        profile: str = "minimal",
        config_profile: str = "standalone",
        fallback_level: int = logging.DEBUG,
    ):
        self.name = name
        self._fl = None
        self._fallback: logging.Logger = logging.getLogger(name)

        if _FLEXIBLE_AVAILABLE:
            try:
                self._fl = _FlexibleLogger(
                    name=name,
                    profile=profile,
                    config_profile=config_profile,
                )
            except RuntimeError as exc:
                self._fallback.warning(
                    "FlexibleLogger init failed (%s) – falling back to stdlib logging.", exc
                )
        else:
            self._fallback.warning(
                "flexible_logger wheel not found – using stdlib logging."
            )

    # ------------------------------------------------------------------
    # Core log method
    # ------------------------------------------------------------------
    def _log(self, stdlib_level: int, message: str):
        if self._fl is not None:
            fl_level = self._LEVEL_MAP.get(stdlib_level, 1)
            self._fl.log(fl_level, message)
        else:
            self._fallback.log(stdlib_level, message)

    # ------------------------------------------------------------------
    # Public API  (mirrors logging.Logger)
    # ------------------------------------------------------------------
    def debug(self, msg, *args, **kwargs):
        if args:
            msg = msg % args
        self._log(logging.DEBUG, str(msg))

    def info(self, msg, *args, **kwargs):
        if args:
            msg = msg % args
        self._log(logging.INFO, str(msg))

    def warning(self, msg, *args, **kwargs):
        if args:
            msg = msg % args
        self._log(logging.WARNING, str(msg))

    # alias
    warn = warning

    def error(self, msg, *args, **kwargs):
        if args:
            msg = msg % args
        self._log(logging.ERROR, str(msg))

    def critical(self, msg, *args, **kwargs):
        if args:
            msg = msg % args
        self._log(logging.CRITICAL, str(msg))

    def exception(self, msg, *args, **kwargs):
        """Log ERROR and append current exception info."""
        import traceback
        exc_text = traceback.format_exc()
        if args:
            msg = msg % args
        full_msg = f"{msg}\n{exc_text}"
        self._log(logging.ERROR, full_msg)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def close(self):
        """Release the underlying Go logger handle."""
        if self._fl is not None:
            self._fl.close()
            self._fl = None

    def __del__(self):
        self.close()

    # ------------------------------------------------------------------
    # Repr
    # ------------------------------------------------------------------
    def __repr__(self):
        backend = "FlexibleLogger" if self._fl is not None else "stdlib"
        return f"<FlexibleLoggerAdapter name={self.name!r} backend={backend}>"


# ---------------------------------------------------------------------------
# Factory helper
# ---------------------------------------------------------------------------
def get_logger(
    name: str,
    profile: str = "minimal",
    config_profile: str = "standalone",
) -> FlexibleLoggerAdapter:
    """
    Return a FlexibleLoggerAdapter for *name*.

    Parameters
    ----------
    name           : Logical name of the component (e.g. "enhanced-backtesting").
    profile        : FlexibleLogger profile ("minimal", "standard", ...).
    config_profile : FlexibleLogger config-profile ("standalone", ...).
    """
    return FlexibleLoggerAdapter(
        name=name,
        profile=profile,
        config_profile=config_profile,
    )
