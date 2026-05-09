#!/usr/bin/env python
# coding:utf-8
"""
ESSENTIAL PROCESS:
    Defines the contract for all Data Management components in the ecosystem.
    Ensures that data loaders and storage engines remain interchangeable.

DATA FLOW:
    1. Requests enter via get_data or get_mtf_data_bundle.
    2. Data is expected as pandas.DataFrame (OHLCV).
    3. Management includes lifecycle updates and storage synchronization.
"""

from abc import ABC, abstractmethod
from typing import Optional, Dict, List, Any
import pandas as pd

# -----------------------------------------------------------------------------------------------


class DataManager(ABC):
    """
    Interface for all data management operations.
    """
    Name = "DataManager"

    # -----------------------------------------------------------------------------------------------
    @abstractmethod
    def get_data(self, ticker: str, timeframe: str, data_type: str, start_date: str, 
                 end_date: str, force_downloading: bool = False) -> Optional[pd.DataFrame]:
        """Fetch single timeframe data."""
        pass

    # -----------------------------------------------------------------------------------------------
    @abstractmethod
    def update_data(self, ticker: str, timeframe: str, start_date: str, 
                    end_date: str, force_downloading: bool = False) -> bool:
        """Update existing historical records."""
        pass

    # -----------------------------------------------------------------------------------------------
    @abstractmethod
    def get_mtf_data_bundle(self, ticker: str, base_timeframe: str, context_timeframes: List[str], 
                           start_date: str, end_date: str, force_downloading: bool = False) -> Dict[str, pd.DataFrame]:
        """Fetch a synchronized bundle of multiple timeframes."""
        pass
