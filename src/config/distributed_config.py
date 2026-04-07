#!/usr/bin/env python
# coding:utf-8
"""
DistributedConfigAdapter
------------------------
Wraps the Go-based DistributedConfig library to provide 
environment-aware configuration settings.
"""

from typing import Dict, Any
from src.interfaces.config import IConfig

class DistributedConfig(IConfig):
    """
    Config object backed by the Distributed Config Go library.
    Implementation of the IConfig protocol.
    """
    def __init__(self, profile: str = "test"):
        self.profile = profile
        
        # Hardcoded defaults as fallbacks
        self.DB_SERVER   = "127.0.0.1"
        self.DB_MAIN     = "maindb"
        self.DB_NAME     = self.DB_MAIN
        self.DB_USER     = "dbuser"
        self.DB_PASSWORD = "dbuser"
        self.DB_PORT     = 5432
        self.FS_TEMP     = "./fs_temp"
        
        self.parser: Dict[str, Dict[str, Any]] = {
            "BACKTEST": {
                "ENGINE_STORAGE_URI": "./backtest_store",
                "CASH": "100000",
                "COMISSION": "0.002",
                "EXCLUSIVE_ORDERS": "true",
            },
            "DATABASE": {
                "host": self.DB_SERVER,
                "name": self.DB_MAIN,
                "user": self.DB_USER,
                "password": self.DB_PASSWORD,
                "port": str(self.DB_PORT),
            },
            "FILESYSTEM": {
                "temp_path": self.FS_TEMP,
            }
        }
        
        # Override with DistributedConfig if available
        try:
            from distributed_config import DistributedConfig
            with DistributedConfig(self.profile) as dc:
                raw_config = dc.get_config()
                if raw_config:
                    self._populate_from_raw(raw_config)
        except Exception:
            # Fallback will be used if DistributedConfig package is missing or errors occur
            pass

    def _populate_from_raw(self, raw: dict):
        """Map the Go-backed JSON structure to the expected Python attributes."""
        capabilities = raw.get("capabilities", {})
        
        # Database
        db = capabilities.get("database", {})
        self.DB_SERVER   = db.get("ip", self.DB_SERVER)
        self.DB_MAIN     = db.get("db_name", self.DB_MAIN)
        self.DB_NAME     = self.DB_MAIN
        self.DB_USER     = db.get("user", self.DB_USER)
        self.DB_PASSWORD = db.get("password", self.DB_PASSWORD)
        self.DB_PORT     = int(db.get("port", self.DB_PORT))
        
        # Filesystem
        fs = capabilities.get("file_system", {})
        self.FS_TEMP     = fs.get("temp_path", self.FS_TEMP)
        
        # Re-build parser for compatibility
        self.parser["DATABASE"] = {
            "host": self.DB_SERVER,
            "name": self.DB_MAIN,
            "user": self.DB_USER,
            "password": self.DB_PASSWORD,
            "port": str(self.DB_PORT),
        }
        self.parser["FILESYSTEM"] = {
            "temp_path": self.FS_TEMP,
        }
        
        # Backtest (Custom section from config_test.yaml)
        bt = raw.get("backtest", {})
        if bt:
            self.parser["BACKTEST"] = {
                "ENGINE_STORAGE_URI": bt.get("engine_storage_uri", self.parser["BACKTEST"]["ENGINE_STORAGE_URI"]),
                "CASH": bt.get("cash", self.parser["BACKTEST"]["CASH"]),
                "COMISSION": bt.get("comission", self.parser["BACKTEST"]["COMISSION"]),
                "EXCLUSIVE_ORDERS": bt.get("exclusive_orders", self.parser["BACKTEST"]["EXCLUSIVE_ORDERS"]),
            }
