#!/usr/bin/env python
# coding:utf-8

from typing import Optional
from abc import ABC, abstractmethod

import pandas as pd



class DataManager(ABC):
    """Interface for all data management operations"""
    Name = "DataManager"

    #-----------------------------------------------------------------------------------------------
    @abstractmethod
    def get_data(self, ticker: str, timeframe: str, start_date: str, 
                 end_date: str, data_type: str, force_downloading: bool = False) -> Optional[pd.DataFrame]:
        pass

    #-----------------------------------------------------------------------------------------------
    @abstractmethod
    def update_data(self, ticker: str, timeframe: str, start_date: str, 
                    end_date: str, data_type: str, force_downloading: bool = False) -> bool:
        pass