#!/usr/bin/env python
# coding:utf-8

from typing import Protocol, runtime_checkable, Dict, Any

@runtime_checkable
class IConfig(Protocol):
    """
    Formal interface for the project's configuration subsystem.
    Exposes common DB/FS attributes and the original parser dict.
    """
    DB_SERVER: str
    DB_NAME: str
    DB_MAIN: str
    DB_USER: str
    DB_PASSWORD: str
    DB_PORT: int
    FS_TEMP: str
    parser: Dict[str, Dict[str, Any]]
