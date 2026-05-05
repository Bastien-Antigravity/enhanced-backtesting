#!/usr/bin/env python
# coding:utf-8
"""
DistributedConfigAdapter
------------------------
Wraps the Go-based DistributedConfig library to provide 
environment-aware configuration settings.
"""

from typing import Dict, Any, Optional
from src.interfaces.config import IConfig
from microservice_toolbox.config.loader import load_config, AppConfig

class DistributedConfig(IConfig):
    """
    Config object backed by the microservice-toolbox.
    Implementation of the IConfig protocol.
    """
    def __init__(self, profile: str = "standalone"):
        self.profile = profile
        self.app_config: Optional[AppConfig] = None
        
        # Hardcoded defaults as final fallbacks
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
        
        # Initialize Toolbox Config
        try:
            self.app_config = load_config(self.profile)
            self._sync_from_app_config()
        except Exception as e:
            # Fallback will be used if errors occur
            print(f"Toolbox initialization error: {e}")

    def _sync_from_app_config(self):
        """Map the toolbox configuration structure to the expected Python attributes."""
        if not self.app_config:
            return

        # 1. Resolve Database Capability
        try:
            db_addr = self.app_config.get_listen_addr("database")
            host, port = db_addr.split(":")
            self.DB_SERVER = host
            self.DB_PORT = int(port)
        except Exception:
            pass

        # Fetch extra DB fields from the capability dictionary
        caps = self.app_config.data.get("capabilities", {})
        db_cap = caps.get("database", {})
        self.DB_MAIN = db_cap.get("db_name", self.DB_MAIN)
        self.DB_NAME = self.DB_MAIN
        self.DB_USER = db_cap.get("user", self.DB_USER)
        self.DB_PASSWORD = db_cap.get("password", self.DB_PASSWORD)

        # 2. Resolve Filesystem & Backtest from Local block
        local = self.app_config.data.get("local", {})
        
        fs = local.get("file_system", {})
        self.FS_TEMP = fs.get("temp_path", self.FS_TEMP)
        
        bt = local.get("backtest", {})
        if bt:
            self.parser["BACKTEST"] = {
                "ENGINE_STORAGE_URI": bt.get("engine_storage_uri", self.parser["BACKTEST"]["ENGINE_STORAGE_URI"]),
                "CASH": str(bt.get("cash", self.parser["BACKTEST"]["CASH"])),
                "COMISSION": str(bt.get("comission", self.parser["BACKTEST"]["COMISSION"])),
                "EXCLUSIVE_ORDERS": str(bt.get("exclusive_orders", self.parser["BACKTEST"]["EXCLUSIVE_ORDERS"])).lower(),
            }

        # Sync back to compatibility parser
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
