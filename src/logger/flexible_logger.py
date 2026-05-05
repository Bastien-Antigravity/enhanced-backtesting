#!/usr/bin/env python
# coding:utf-8
"""
Logger
------
Implementation of the ILogger protocol using the Go-backed FlexibleLogger library.
Exposes specialized log levels like TRADE, SCHEDULE, and REPORT.
"""

import traceback
from unilog import UniLog, LogLevel

class Logger:
    """
    Standardized project logger implementation.
    Wraps the UniLog (Universal Logger) library and provides all project-specific log levels.
    """

    def __init__(self, name: str, profile: str = "standard",
                 config_profile: str = "standalone"):

        self.name = name
        self._unilog = None

        try:
            self._unilog = UniLog(
                app_name=name,
                config_profile=config_profile,
                logger_profile=profile,
                log_level="info"
            )
        except Exception as e:
            print(f"UniLog initialization failure: {e}. Falling back to standard output.")

    # ------------------------------------------------------------------
    # Public API (ILogger Implementation)
    # ------------------------------------------------------------------
    def debug(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.debug(str(msg))
        else: print(f"DEBUG: {msg}")

    def stream(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog._log(LogLevel.STREAM, str(msg))
        else: print(f"STREAM: {msg}")

    def info(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.info(str(msg))
        else: print(f"INFO: {msg}")

    def logon(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.logon(str(msg))
        else: print(f"LOGON: {msg}")

    def logout(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.logout(str(msg))
        else: print(f"LOGOUT: {msg}")

    def trade(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.trade(str(msg))
        else: print(f"TRADE: {msg}")

    def schedule(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.schedule(str(msg))
        else: print(f"SCHEDULE: {msg}")

    def report(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.report(str(msg))
        else: print(f"REPORT: {msg}")

    def warning(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.warning(str(msg))
        else: print(f"WARNING: {msg}")

    warn = warning

    def error(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.error(str(msg))
        else: print(f"ERROR: {msg}")

    def critical(self, msg, *args, **kwargs):
        if args: msg = msg % args
        if self._unilog: self._unilog.critical(str(msg))
        else: print(f"CRITICAL: {msg}")

    def exception(self, msg, *args, **kwargs):
        """Log ERROR and append current exception info."""
        exc_text = traceback.format_exc()
        if args: msg = msg % args
        full_msg = f"{msg}\n{exc_text}"
        if self._unilog: self._unilog.error(full_msg)
        else: print(f"EXCEPTION: {full_msg}")

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def close(self):
        """Release the underlying Go logger handle."""
        if self._unilog is not None:
            self._unilog.close()
            self._unilog = None

    def __del__(self):
        self.close()

    def __repr__(self):
        backend = "UniLog" if self._unilog is not None else "stdout"
        return f"<Logger name={self.name!r} backend={backend}>"
