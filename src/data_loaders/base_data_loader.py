#!/usr/bin/env python
# coding:utf-8

from typing import Any, List, Optional
from os import makedirs as osMakedirs, remove as osRemove, getcwd as osGetcwd
from os.path import join as osPathJoin, exists as osPathExists
from datetime import datetime
from tzlocal import get_localzone

import pandas as pd


from src.utils.trading_calendar import get_calendar
from ..interfaces.data_manager import DataManager




class BaseDataLoader(DataManager):
    """Base data loader with common storage, validation and calendar operations"""
    Name = "BaseDataLoader"

    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, store_engine: object, name: Optional[str] = None):
        self.config = config
        self.logger = logger
        self.store_engine = store_engine
        if name is not None: 
            self.Name = name
        self.calendar = None
        self._setup_defaults()

    #-----------------------------------------------------------------------------------------------
    # Core public methods in calling sequence
    def get_data(self, ticker: str, timeframe: str, data_type: str, start_date: str = None, 
                 end_date: str = None, force_downloading: bool = False) -> Optional[pd.DataFrame]:
        """Get data for specified ticker and data type - main entry point"""
        if start_date is None:
            start_date = datetime(2020, 1, 1, 0, 0, 0).strftime('%Y-%m-%d %H:%M:%S')

        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
        self.logger.info("{0} : loading data for ticker '{1}' from '{2}' to '{3}'".format(
            self.Name, ticker, start_date, end_date))

        # Load trading session calendar
        self._load_calendar(ticker=ticker)
        
        # Convert dates to UTC
        start_dt, end_dt = self._convert_dates_to_utc(start_date=start_date, end_date=end_date)

        # if end date is in the future convert it to now 
        local_UTC_now = pd.to_datetime(datetime.now()).tz_localize(get_localzone()).tz_convert("UTC")
        if end_dt > local_UTC_now:
            end_dt = local_UTC_now
            self.logger.warning("{0} : incorrect end date  has been converted from '{1}' to '{2}'".format(
                                self.Name, ticker, end_date, local_UTC_now))

        # Load from CSV if exists
        self._load_dataframe_from_csv(ticker=ticker, timeframe=timeframe, start_date=start_dt)
        
        return self._get_data_internal(ticker=ticker, timeframe=timeframe, data_type=data_type,
                                      start_date=start_dt, end_date=end_dt, 
                                      force_downloading=force_downloading)
    
    #-----------------------------------------------------------------------------------------------
    def update_data(self, ticker: str, timeframe: str, start_date: str, 
                    end_date: Optional[str] = None, force_downloading: bool = False) -> bool:
        """Update data for specified ticker"""
        if end_date is None:
            end_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
        self.logger.info("{0} : updating data for ticker '{1}' from '{2}' to '{3}'".format(
            self.Name, ticker, start_date, end_date))

        # Load trading session calendar  
        self._load_calendar(ticker=ticker)
        
        # Convert dates to UTC
        start_dt, end_dt = self._convert_dates_to_utc(start_date=start_date, end_date=end_date)

        # if end date is in the future convert it to now 
        local_UTC_now = pd.to_datetime(datetime.now()).tz_localize(get_localzone()).tz_convert("UTC")
        if end_dt > local_UTC_now:
            end_dt = local_UTC_now
            self.logger.warning("{0} : incorrect end date, for ticker '{1}' : has been converted from '{2}' to '{3}'".format(
                                self.Name, ticker, end_date, local_UTC_now))
        
        # Load from CSV if exists
        self._load_dataframe_from_csv(ticker=ticker, timeframe=timeframe, start_date=start_dt)
        
        result = self._update_data_internal(ticker=ticker, timeframe=timeframe, 
                                            start_date=start_dt, end_date=end_dt,
                                            force_downloading=force_downloading)
        
        if result:
            self.logger.info("{0} : successfully updated data for ticker '{1}'".format(self.Name, ticker))
        else:
            self.logger.error("{0} : failed to update data for ticker '{1}'".format(self.Name, ticker))
            
        return result

    #-----------------------------------------------------------------------------------------------
    def get_available_tickers(self, lib: Optional[Any] = None) -> List[str]:
        """Get list of all available tickers in storage with error handling"""
        try:
            if lib is None:
                # Parse all libraries and return all symbols
                all_symbols = []
                
                library_names = self.store_engine.list_libraries()
                for library_name in library_names:
                    library = self.store_engine[library_name]
                    library_symbols = library.list_symbols()
                    all_symbols.extend(library_symbols)
                    self.logger.debug("{0} : found {1} symbols in library '{2}'".format(
                        self.Name, len(library_symbols), library_name))
                
                return all_symbols
            else:
                # Get symbols from specific library
                return lib.list_symbols()
                
        except Exception as e:
            self.logger.error("{0} : error while trying to get available tickers from library '{1}' -> {2}".format(
                self.Name, lib if lib else "all libraries", str(e)))
            self.logger.error("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    # Storage operations
    def save_dataframe_to_csv(self, ticker: str, timeframe: str, df_data: pd.DataFrame) -> bool:
        """Save unvalidated data to csv file to be checked"""
        try:
            file_path = osPathJoin(self.config.FS_TEMP, "OHLCV")
            osMakedirs(file_path, exist_ok=True)
            file_path = osPathJoin(file_path, "{0}--{1}--not--validated.csv".format(ticker, timeframe))
            df_data.to_csv(file_path, index=True)
            self.logger.info("{0} : saved unvalidated data to '{1}'".format(self.Name, file_path))
            return True
        except Exception as e:
            self.logger.error("{0} : error while trying to save csv file '{1}' for ticker '{2}' -> {3}".format(
                self.Name, file_path, ticker, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    # Internal methods at bottom in usage order
    def _setup_defaults(self):
        """Called from __init__ - setup default values"""
        self._default_start_date = "2020-01-01 00:00:00"

    #-----------------------------------------------------------------------------------------------
    def _load_calendar(self, ticker: str) -> None:
        """Load trading session calendar for ticker"""
        if self.calendar is None:
            self.calendar = get_calendar(ticker=ticker, logger=self.logger, instance_name=self.Name)

    #-----------------------------------------------------------------------------------------------
    def _convert_dates_to_utc(self, start_date: str, end_date: str) -> tuple:
        """Convert date strings to UTC timezone aware datetime objects"""
        try:
            start_dt = pd.to_datetime(start_date).tz_localize(get_localzone()).tz_convert("UTC")
            end_dt = pd.to_datetime(end_date).tz_localize(get_localzone()).tz_convert("UTC")
            return start_dt, end_dt
        except ImportError:
            self.logger.critical("{0} : tzlocal package required for timezone conversion".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _load_dataframe_from_csv(self, ticker: str, timeframe: str, start_date: datetime) -> None:
        """Load dataframe from CSV file and save to storage"""
        csv_file = osPathJoin(osGetcwd(), self.config.FS_TEMP, "OHLCV", f"{ticker}--{timeframe}.csv")
        if osPathExists(csv_file):
            try: 
                df_data = pd.read_csv(csv_file, index_col=0, parse_dates=True)
                end_date = pd.to_datetime(df_data.index.max())
                self.logger.info("{0} : loading OHLCV data from csv file '{1}' for ticker '{2}'".format(
                    self.Name, csv_file, ticker))
                
                result = self._validate_and_save_data(ticker=ticker, df_data=df_data, 
                                                     start_date=start_date, end_date=end_date,
                                                     timeframe=timeframe, data_type="OHLCV")
                if result is not None:
                    # CSV loaded successfully, remove csv file
                    osRemove(csv_file)
                    self.logger.info("{0} : csv temp file '{1}' for ticker '{2}' has been removed".format(
                        self.Name, csv_file, ticker))
            except Exception as e:
                self.logger.error("{0} : error while loading OHLCV data from csv file '{1}' -> {2}".format(
                    self.Name, ticker, str(e)))
                self.logger.info("{0} : skipping csv file loading...".format(self.Name))

    #-----------------------------------------------------------------------------------------------
    def _get_data_internal(self, ticker: str, timeframe: str, data_type: str, 
                          start_date: datetime, end_date: datetime, 
                          force_downloading: bool = False) -> Optional[pd.DataFrame]:
        """Internal method to get data with common logic"""
        if not force_downloading:
            df_data, need_update_since = self._load_from_storage(ticker=ticker, timeframe=timeframe, 
                                                                data_type=data_type, start_date=start_date, 
                                                                end_date=end_date)  
            if need_update_since:
                # Partial data or no data -> need to be updated
                updated_data = self._download_data(ticker=ticker, timeframe=timeframe, 
                                             start_date=need_update_since, end_date=end_date)
                if updated_data is not None:
                    # Combine existing and updated data, remove duplicates
                    combined_data = pd.concat([df_data, updated_data])
                    combined_data = combined_data[~combined_data.index.duplicated(keep='last')]
                    combined_data = combined_data.sort_index()
                    # Filter for the original date range
                    df_data = combined_data[(combined_data.index >= start_date) & (combined_data.index <= end_date)]
                else:
                    # update needed but not found
                    self.logger.error("{0} : {1} data needs update, but unable to get data from provider...'{2}'".format(
                        self.Name, len(df_data), ticker))
                    return df_data
            else:
                # Data already in storage
                self.logger.info("{0} : {1} records loaded for ticker '{2}'".format(
                    self.Name, len(df_data), ticker))
                return df_data
        else:
            # Force downloading
            self._delete_from_storage(ticker=ticker, timeframe=timeframe, data_type=data_type)
            df_data = self._download_data(ticker=ticker, timeframe=timeframe, 
                                         start_date=start_date, end_date=end_date)
        
        if df_data is not None:
            return self._validate_and_save_data(ticker=ticker, df_data=df_data, 
                                               start_date=start_date, end_date=end_date,
                                               timeframe=timeframe, data_type=data_type) 
        else:
            self.logger.error("{0} : data not found for ticker '{1}'".format(self.Name, ticker))
            return None
    
    #-----------------------------------------------------------------------------------------------
    def _update_data_internal(self, ticker: str, timeframe: str, 
                             start_date: datetime, end_date: datetime,
                             force_downloading: bool = False) -> bool:
        """Internal method to update data with common logic"""
        df_data = self._get_data_internal(ticker=ticker, timeframe=timeframe, data_type="OHLCV",
                                         start_date=start_date, end_date=end_date,
                                         force_downloading=force_downloading)
        return df_data is not None

    #-----------------------------------------------------------------------------------------------
    def _load_from_storage(self, ticker: str, timeframe: str, data_type: str, 
                          start_date: datetime, end_date: datetime) -> tuple:
        """Load data from storage, check if update needed"""  
        try:
            asset_type = self._get_asset_type(ticker=ticker)
            df_data = self.store_engine.get_dataframe(ticker=ticker, data_type=data_type, 
                                                     timeframe=timeframe, asset_type=asset_type)
            if df_data is not None:
                # Check if data needs update
                need_update = self._needs_update(df_data=df_data, start_date=start_date, end_date=end_date)
                if need_update:
                    self.logger.info("{0} : data for ticker '{1}' needs update since '{2}'".format(
                        self.Name, ticker, need_update))
                    return df_data, need_update
                # Filter for date range
                df_data = df_data[(df_data.index >= start_date) & (df_data.index <= end_date)]
                return df_data, False
            return None, start_date
        except Exception as e:
            self.logger.error("{0} : error while loading data for '{1}' from storage -> {2}".format(
                self.Name, ticker, str(e)))
            return None, start_date

    #-----------------------------------------------------------------------------------------------
    def _needs_update(self, df_data: pd.DataFrame, start_date: datetime, end_date: datetime) -> Optional[datetime]:
        """Check if data needs to be updated using exchange calendar"""
        if df_data.empty:
            # No data, download from beginning
            return start_date

        # Get trading days between day AFTER last data date and requested end date
        next_day_after_last = (df_data.index.max() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        end_date_naive = end_date.strftime("%Y-%m-%d")

        # Get trading days between last data date and end date
        trading_days = self.calendar.sessions_in_range(next_day_after_last, end_date_naive)

        # If there are trading days missing, we need to update
        if len(trading_days) > 0:
            # Return the day after last data date as start for update
            update_start = pd.to_datetime(trading_days[0]).tz_localize("UTC")
            return update_start
            
        # No trading days missing, no update needed
        return None

    #-----------------------------------------------------------------------------------------------
    def _delete_from_storage(self, ticker: str, timeframe: str, data_type: str) -> None:
        """Delete data from storage"""
        try:
            asset_type = self._get_asset_type(ticker=ticker)
            self.store_engine.delete_dataframe(ticker=ticker, timeframe=timeframe, 
                                              data_type=data_type, asset_type=asset_type)
            self.logger.info("{0} : deleted data for ticker '{1}' from storage".format(self.Name, ticker))
        except Exception as e:
            self.logger.error("{0} : error while deleting data for ticker '{1}' -> {2}".format(
                self.Name, ticker, str(e)))

    #-----------------------------------------------------------------------------------------------
    def _get_asset_type(self, ticker: str) -> str:
        """Get asset type for ticker"""
        try:
            from src.utils.data_helpers import get_ticker_info
            info = get_ticker_info(ticker=ticker, logger=self.logger, 
                                 sql_conn=self.store_engine.sql_conn, instance_name=self.Name)
            return info.get("quoteType", "equity").lower()
        except Exception as e:
            self.logger.warning("{0} : could not get asset type for ticker '{1}' -> {2}".format(
                self.Name, ticker, str(e)))
            return "equity"

    #-----------------------------------------------------------------------------------------------
    def _validate_and_save_data(self, ticker: str, df_data: pd.DataFrame, start_date: datetime, 
                               end_date: datetime, timeframe: str, data_type: str) -> Optional[pd.DataFrame]:
        """Validate and clean the downloaded data, save to storage if valid"""
        # Adjust start date if IPO after requested start date
        start_date = self._adjust_start_date(df_data=df_data, ticker=ticker, start_date=start_date)
        
        # Validate and clean data
        validation_result = self._validate_data(ticker=ticker, clean_data=df_data, 
                                               start_date=start_date, end_date=end_date)
        
        if validation_result.is_valid:
            cleaned_data = validation_result.cleaned_data.rename(
                columns={'open': 'Open', 'high': 'High', 'low': 'Low', 'close': 'Close', 'volume': 'Volume'}
            )
            self._save_to_storage(ticker=ticker, df_data=cleaned_data, timeframe=timeframe, data_type=data_type)
            return cleaned_data
        else:
            self.logger.error("{0} : validation issues for ticker '{1}': {2}".format(
                self.Name, ticker, validation_result.issues))
            self.logger.info("{0} : saving unvalidated dataframe for ticker '{1}' to temp folder".format(
                self.Name, ticker))
            self.save_dataframe_to_csv(ticker=ticker, timeframe=timeframe, df_data=validation_result.cleaned_data)
            return None

    #-----------------------------------------------------------------------------------------------
    def _adjust_start_date(self, df_data: pd.DataFrame, ticker: str, start_date: datetime) -> datetime:
        """Adjust start date based on actual data availability"""
        df_first = pd.to_datetime(df_data.index.min())
        adjusted_start = max(start_date, df_first)
        if adjusted_start != start_date:
            self.logger.warning("{0} : data for ticker '{1}' starts from '{2}' not '{3}'".format(
                self.Name, ticker, df_first, start_date))
        return adjusted_start

    #-----------------------------------------------------------------------------------------------
    def _validate_data(self, ticker: str, clean_data: pd.DataFrame, start_date: datetime, 
                      end_date: datetime) -> Any:
        """Validate and clean the downloaded data - to be implemented by subclasses"""
        # This should be implemented by specific data loaders
        # Return type('DataValidationResult', (), {'is_valid': bool, 'issues': list, 'cleaned_data': pd.DataFrame})
        raise NotImplementedError("Subclasses must implement _validate_data")

    #-----------------------------------------------------------------------------------------------
    def _download_data(self, ticker: str, timeframe: str, start_date: datetime, 
                      end_date: datetime) -> Optional[pd.DataFrame]:
        """Download data from source - to be implemented by subclasses"""
        raise NotImplementedError("Subclasses must implement _download_data")

    #-----------------------------------------------------------------------------------------------
    def _save_to_storage(self, ticker: str, df_data: pd.DataFrame, timeframe: str, data_type: str) -> bool:
        """Save validated data to storage"""
        try:
            asset_type = self._get_asset_type(ticker=ticker)
            self.store_engine.store_dataframe(ticker=ticker, df_data=df_data, timeframe=timeframe, 
                                             asset_type=asset_type, data_type=data_type,
                                             metadata={'creation_date': str(datetime.utcnow())})
            self.logger.info("{0} : successfully saved data for ticker '{1}' to storage".format(
                self.Name, ticker))
            return True
        except Exception as e:
            self.logger.error("{0} : error while saving data for ticker '{1}' -> {2}".format(
                self.Name, ticker, str(e)))
            return False

#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser
    
    parser = argparseArgumentParser()
    parser.add_argument("--name", default="BaseDataLoader")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default="8000")
    parser.add_argument("--conf", default="config.json")
    parser.add_argument("--log_level", default="INFO")
    args = parser.parse_args()
    
    print("{0} : this is an abstract base class - use specific implementations".format(BaseDataLoader.Name))