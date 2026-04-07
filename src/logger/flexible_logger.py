#!/usr/bin/env python
# coding:utf-8
"""
Logger
------
Implementation of the ILogger protocol using the Go-backed FlexibleLogger library.
Exposes specialized log levels like TRADE, SCHEDULE, and REPORT.
"""

import traceback

from sys.stderr import write as stderrWrite
from flexible_logger import FlexibleLogger as _FlexibleLogger



class Logger:
    """
    Native project logger implementation.
    Wraps the FlexibleLogger library and provides all project-specific log levels.
    """

    def __init__(self, name: str, profile: str = "minimal",
                 config_profile: str = "standalone"):

        self.name = name
        self._fl = None

        self._fl = _FlexibleLogger(
            name=name,
            profile=profile,
            config_profile=config_profile,
        )


    # ------------------------------------------------------------------
    # Core log method
    # ------------------------------------------------------------------
    def _log(self, level: int, message: str):
        if self._fl is not None:
            self._fl.log(level, message)
        else:
            # Emergency fallback when library is missing
           stderrWrite(f"[{self.name}] [LV:{level}]: {message}\n")

    # ------------------------------------------------------------------
    # Public API (ILogger Implementation)
    # ------------------------------------------------------------------
    def debug(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.DEBUG if _FLEXIBLE_AVAILABLE else 1, str(msg))

    #-----------------------------------------------------------------------------------------------

    def stream(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.STREAM if _FLEXIBLE_AVAILABLE else 2, str(msg))

    #-----------------------------------------------------------------------------------------------

    def info(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.INFO if _FLEXIBLE_AVAILABLE else 3, str(msg))

    #-----------------------------------------------------------------------------------------------

    def logon(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.LOGON if _FLEXIBLE_AVAILABLE else 4, str(msg))

    #-----------------------------------------------------------------------------------------------

    def logout(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.LOGOUT if _FLEXIBLE_AVAILABLE else 5, str(msg))

    #-----------------------------------------------------------------------------------------------

    def trade(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.TRADE if _FLEXIBLE_AVAILABLE else 6, str(msg))

    #-----------------------------------------------------------------------------------------------

    def schedule(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.SCHEDULE if _FLEXIBLE_AVAILABLE else 7, str(msg))

    #-----------------------------------------------------------------------------------------------

    def report(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.REPORT if _FLEXIBLE_AVAILABLE else 8, str(msg))

    #-----------------------------------------------------------------------------------------------

    def warning(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.WARNING if _FLEXIBLE_AVAILABLE else 9, str(msg))

    #-----------------------------------------------------------------------------------------------

    # alias
    warn = warning

    #-----------------------------------------------------------------------------------------------

    def error(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.ERROR if _FLEXIBLE_AVAILABLE else 10, str(msg))

    #-----------------------------------------------------------------------------------------------

    def critical(self, msg, *args, **kwargs):
        if args: msg = msg % args
        self._log(_FlexibleLogger.CRITICAL if _FLEXIBLE_AVAILABLE else 11, str(msg))

    #-----------------------------------------------------------------------------------------------

    def exception(self, msg, *args, **kwargs):
        """Log ERROR and append current exception info."""
        exc_text = traceback.format_exc()
        if args: msg = msg % args
        full_msg = f"{msg}\n{exc_text}"
        self._log(_FlexibleLogger.ERROR if _FLEXIBLE_AVAILABLE else 10, full_msg)

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def close(self):
        """Release the underlying Go logger handle."""
        if self._fl is not None:
            self._fl.close()
            self._fl = None

    #-----------------------------------------------------------------------------------------------

    def __del__(self):
        self.close()

    #-----------------------------------------------------------------------------------------------
    # Repr
    # ------------------------------------------------------------------
    def __repr__(self):
        backend = "FlexibleLogger" if self._fl is not None else "stderr"
        return f"<Logger name={self.name!r} backend={backend}>"
