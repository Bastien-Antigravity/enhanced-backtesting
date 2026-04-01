#!/usr/bin/env python
# coding:utf-8
"""
Application bootstrap – config + logger initialisation.

This module replaces the old stub that used stdlib logging.
It now wires up the Go-based FlexibleLogger for all project components.
"""

import configparser
import os
from typing import Tuple

from src.utils.flexible_logger_adapter import get_logger, FlexibleLoggerAdapter


# ---------------------------------------------------------------------------
# Minimal config object (mirrors the old Conf stub used as fallback)
# ---------------------------------------------------------------------------
class _DefaultConfig:
    """Minimal config used when no external config file is found."""
    DB_SERVER   = "127.0.0.1"
    DB_NAME     = "maindb"
    DB_MAIN     = "maindb"
    DB_USER     = "dbuser"
    DB_PASSWORD = "dbuser"
    DB_PORT     = 5432
    FS_TEMP     = "./fs_temp"

    def __init__(self):
        self.parser = {
            "BACKTEST": {
                "ENGINE_STORAGE_URI": "./backtest_store",
                "CASH": "100000",
                "COMISSION": "0.002",
                "EXCLUSIVE_ORDERS": "true",
            }
        }


class _IniConfig:
    """
    Wraps a configparser to expose DB attributes as well as
    the `.parser` dict used by BacktestEngine and friends.
    """
    def __init__(self, path: str):
        cp = configparser.ConfigParser()
        cp.read(path)
        self.parser = {s: dict(cp[s]) for s in cp.sections()}

        db = self.parser.get("DATABASE", {})
        self.DB_SERVER   = db.get("host",     "127.0.0.1")
        self.DB_MAIN     = db.get("name",     "maindb")
        self.DB_NAME     = self.DB_MAIN
        self.DB_USER     = db.get("user",     "dbuser")
        self.DB_PASSWORD = db.get("password", "dbuser")
        self.DB_PORT     = int(db.get("port", "5432"))
        
        fs = self.parser.get("FILESYSTEM", {})
        self.FS_TEMP     = fs.get("temp_path", "./fs_temp")


# ---------------------------------------------------------------------------
# Public factory
# ---------------------------------------------------------------------------
def get_config_logger(
    name: str = "enhanced-backtesting",
    config=None,
    profile: str = "minimal",
    config_profile: str = "standalone",
) -> Tuple[object, FlexibleLoggerAdapter]:
    """
    Return (config, logger) ready to use.

    Parameters
    ----------
    name           : Application / component name – used as the logger name.
    config         : Path to an INI config file, or None to use defaults.
    profile        : FlexibleLogger profile  (default: "minimal").
    config_profile : FlexibleLogger config-profile (default: "standalone").

    Returns
    -------
    (config_object, FlexibleLoggerAdapter)
    """
    # ---- Config ----
    if isinstance(config, str) and os.path.isfile(config):
        cfg = _IniConfig(config)
    else:
        cfg = _DefaultConfig()

    # ---- Logger ----
    logger = get_logger(name=name, profile=profile, config_profile=config_profile)
    logger.info(f"Logger '{name}' initialised (profile={profile!r}, config_profile={config_profile!r})")

    return cfg, logger
