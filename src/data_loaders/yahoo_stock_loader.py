#!/usr/bin/env python
# coding:utf-8

from typing import Any, Optional
from datetime import datetime, timedelta
from time import sleep
import pandas as pd
import numpy as np



from .base_data_loader import BaseDataLoader
from ..utils.data_helpers import normalize_timezone

MAX_RETRY = 3
RETRY_DELAY = 3




class YahooStockLoader(BaseDataLoader):
    """Yahoo Finance specific data loader implementation"""
    Name = "YahooDataLoader"

    #-----------------------------------------------------------------------------------------------
    # Class property for Yahoo Finance timeframe limitations
    timeframes_lookback = {
        "1m": timedelta(days=7),
        "2m": timedelta(days=15),
        "5m": timedelta(days=30),
        "15m": timedelta(days=60),
        "30m": timedelta(days=60),
        "1h": timedelta(days=120),
        "1d": None,
        "5d": None,
        "1wk": None,
        "1mo": None,
        "3mo": None,
    }

    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, store_engine: object, name: Optional[str] = None):
        super().__init__(config=config, logger=logger, store_engine=store_engine, name=name)
        self._needs_update = self._needs_update_specific
        self._setup_yahoo_defaults()

    #-----------------------------------------------------------------------------------------------
    # Core public methods in calling sequence  
    def get_ohlcv_data(self, ticker: str, timeframe: str, start_date: str, 
                       end_date: str, force_downloading: bool = False) -> Optional[pd.DataFrame]:
        """Get OHLCV data for specified ticker - Yahoo specific entry point"""
        end_date = self._check_end_date(end_date=end_date)
        return self.get_data(ticker=ticker, timeframe=timeframe, start_date=start_date,
                            end_date=end_date, data_type="OHLCV", force_downloading=force_downloading)

    #-----------------------------------------------------------------------------------------------
    def update_ohlcv_data(self, ticker: str, timeframe: str, start_date: str, 
                          end_date: str, force_downloading: bool = False) -> bool:
        """Update OHLCV data for specified ticker - Yahoo specific entry point"""
        end_date = self._check_end_date(end_date=end_date)
        return self.update_data(ticker=ticker, timeframe=timeframe, start_date=start_date,
                               end_date=end_date, force_downloading=force_downloading)
    
    # Overload for yahoo specific : 
    #                   as end_date is not inclusive for yahoo,
    #                   unit of download is day (even if 1m requested),
    #                   yf.download() only return data until yesterday
    #                   when data is up to day, the program return a download for today (start and end), 
    #                   which won't download nothing
    #                   this is not the expected behavior for other broker, so the override                 
    #-----------------------------------------------------------------------------------------------
    def _needs_update_specific(self, df_data: pd.DataFrame, start_date: datetime, end_date: datetime) -> Optional[datetime]:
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
            if update_start.strftime("%Y-%m-%d") != end_date.strftime("%Y-%m-%d"):
                return update_start
            
        # No trading days missing, no update needed
        return None

    #-----------------------------------------------------------------------------------------------
    # Internal methods at bottom in usage order
    def _setup_yahoo_defaults(self):
        """Called from __init__ - setup Yahoo specific defaults"""
        self.max_retries = MAX_RETRY
        self.retry_delay = RETRY_DELAY

    #-----------------------------------------------------------------------------------------------
    def _check_end_date(self, end_date: str) -> str:
        # yahoo finance doesn't return any quote for today
        from tzlocal import get_localzone
        midnight_local_UTC = (pd.to_datetime(datetime.now())
                              .tz_localize(get_localzone())
                              .normalize()  # Set time to 00:00:00
                              .tz_convert("UTC")
                            )
        end_dt = pd.to_datetime(end_date).tz_localize(get_localzone()).tz_convert("UTC")
        if end_dt > midnight_local_UTC:
            self.logger.warning("{0} : end date adjusted to exclude today as Yahoo Finance doesn't provide today's quotes".format(self.Name))
            return (midnight_local_UTC - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        return end_date

    #-----------------------------------------------------------------------------------------------
    def _download_data(self, ticker: str, timeframe: str, start_date: datetime, 
                      end_date: datetime) -> Optional[pd.DataFrame]:
        """Download data from Yahoo Finance with retry logic"""
        for attempt in range(self.max_retries):
            try:
                self.logger.info("{0} : downloading OHLCV data for '{1}' from Yahoo Finance (attempt {2})".format(
                    self.Name, ticker, attempt + 1))
                
                # Reset cookies to avoid download limit rates
                self._reset_yahoo_session()
                
                # Validate timeframe
                if not self._validate_timeframe(timeframe=timeframe):
                    return None
                    
                # Download data from Yahoo Finance
                pd_data = self._download_from_yahoo(ticker=ticker, timeframe=timeframe, 
                                                    start_date=start_date, end_date=end_date)
                
                if pd_data is not None and not pd_data.empty:
                    # Normalize timezone to UTC
                    pd_data = self._normalize_timezone(df=pd_data, ticker=ticker)
                    self.logger.info("{0} : successfully downloaded {1} records for ticker '{2}'".format(
                        self.Name, len(pd_data), ticker))
                    return pd_data
                else:
                    self.logger.warning("{0} : no data returned for ticker '{1}' on attempt {2}".format(
                        self.Name, ticker, attempt + 1))
                    
            except Exception as e:
                self.logger.warning("{0} : download attempt {1} failed for ticker '{2}' -> {3}".format(
                    self.Name, attempt + 1, ticker, str(e)))
                
            # Wait before retry if not last attempt
            if attempt < self.max_retries - 1:
                sleep(self.retry_delay)
        
        self.logger.error("{0} : all download attempts failed for ticker '{1}'".format(self.Name, ticker))
        return None

    #-----------------------------------------------------------------------------------------------
    def _validate_data(self, ticker: str, clean_data: pd.DataFrame, start_date: datetime, 
                      end_date: datetime) -> Any:
        """Validate and clean the downloaded Yahoo Finance data"""
        issues = []
        
        # Ensure we have all required columns 
        clean_data.columns = [c.lower() for c in clean_data.columns]
        required_cols = ["open", "high", "low", "close", "volume"]
        missing_cols = [col for col in required_cols if col not in clean_data.columns.str.lower()]
        
        if missing_cols:
            issues.append("Missing columns: {0}".format(missing_cols))
            self.logger.error("{0} : columns '{1}' are missing for ticker '{2}'".format(
                self.Name, missing_cols, ticker))  

        # Check minimum data points
        min_data_check = self._check_minimum_data_points(ticker=ticker, clean_data=clean_data,
                                                        start_date=start_date, end_date=end_date)
        if min_data_check:
            issues.append(min_data_check)
            
        # Check for NaN values
        nan_issues = self._handle_nan_values(ticker=ticker, clean_data=clean_data, required_cols=required_cols)
        if nan_issues:
            issues.extend(nan_issues)
            
        # Convert data to float for future calculations
        type_issues = self._convert_to_float(ticker=ticker, clean_data=clean_data, required_cols=required_cols)
        if type_issues:
            issues.extend(type_issues)
            
        # Check for price inconsistencies
        price_issues = self._validate_price_consistency(ticker=ticker, clean_data=clean_data)
        if price_issues:
            issues.extend(price_issues)
            
        # Check for zero or negative prices
        zero_issues = self._handle_zero_prices(ticker=ticker, clean_data=clean_data)
        if zero_issues:
            issues.extend(zero_issues)
            
        # Ensure proper datetime index (UTC)
        index_issues = self._validate_datetime_index(ticker=ticker, clean_data=clean_data)
        if index_issues:
            issues.extend(index_issues)
            
        # Sort by date and remove duplicates
        clean_data = self._remove_duplicates(ticker=ticker, clean_data=clean_data)
        
        # Return validation result
        is_valid = len(issues) == 0
        return type('DataValidationResult', (), {
            'is_valid': is_valid,
            'issues': issues,
            'cleaned_data': clean_data if not clean_data.empty else None
        })()

    #-----------------------------------------------------------------------------------------------
    def _get_safe_start_date(self, timeframe: str, start_date: datetime) -> datetime:
        """
        Ensure the requested start_date is within Yahoo Finance's allowed history range.
        If too old, shift it forward automatically. 
        """ 
        timeframe = timeframe.lower()
        
        if not self._is_valid_timeframe(timeframe=timeframe):
            self.logger.error("{0} : invalid timeframe '{1}' - must be one of {2}".format(
                self.Name, timeframe, list(self.timeframes_lookback.keys())))
            return start_date

        max_delta = self.timeframes_lookback[timeframe]  
        # No restriction for this timeframe
        if max_delta is None:
            return start_date   

        # Calculate cutoff date (both in UTC)
        try:
            from tzlocal import get_localzone
            # Get current time in local timezone and convert to UTC
            today_utc = pd.to_datetime(datetime.now(tz=get_localzone())).tz_convert("UTC")
            cutoff_date = today_utc - max_delta
            
            if start_date < cutoff_date:
                self.logger.warning("{0} : start date adjusted from {1} to {2} for timeframe '{3}'".format(
                    self.Name, start_date.strftime('%Y-%m-%d'), cutoff_date.strftime('%Y-%m-%d'), timeframe))
                return cutoff_date      
        except ImportError:
            self.logger.critical("{0} : tzlocal package required for timezone operations".format(self.Name))
            exit(1)

        return start_date
    
    #-----------------------------------------------------------------------------------------------
    def _is_valid_timeframe(self, timeframe: str) -> bool:
        """Check if timeframe exists in Yahoo Finance supported timeframes"""
        return timeframe in self.timeframes_lookback
    
    #-----------------------------------------------------------------------------------------------
    def _validate_timeframe(self, timeframe: str) -> bool:
        """Validate Yahoo Finance timeframe"""
        if not self._is_valid_timeframe(timeframe=timeframe):
            self.logger.error("{0} : invalid timeframe '{1}' - must be one of {2}".format(
                self.Name, timeframe, list(self.timeframes_lookback.keys())))
            return False
        return True

    #-----------------------------------------------------------------------------------------------
    def _reset_yahoo_session(self) -> None:
        """Reset Yahoo Finance session to avoid download limits"""
        try:
            from requests import Session
            import yfinance as yf
            yf.shared._SESSION = Session()
        except ImportError:
            self.logger.critical("{0} : yfinance package required for Yahoo data loading".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _download_from_yahoo(self, ticker: str, timeframe: str, start_date: datetime, 
                            end_date: datetime) -> Optional[pd.DataFrame]:
        """Actual Yahoo Finance download implementation"""
        try:
            import yfinance as yf
            
            # Get safe start date considering Yahoo's data limitations
            safe_start_date = self._get_safe_start_date(timeframe=timeframe, start_date=start_date)
            
            # Convert UTC dates to naive dates for Yahoo Finance (Yahoo expects naive dates)
            start_date_naive = safe_start_date.tz_convert(None)
            end_date_naive = end_date.tz_convert(None)
            
            ## what ever the time frame, everything is download by day unit, so:
            # if end_date_naive.strftime('%Y-%m-%d') != start_date_naive.strftime('%Y-%m-%d'):
            # Download data from Yahoo Finance
            pd_data = yf.download(tickers=ticker, start=start_date_naive.strftime('%Y-%m-%d'), 
                             end=end_date_naive.strftime('%Y-%m-%d'), interval=timeframe, 
                             multi_level_index=False)
            
            return pd_data if not pd_data.empty else None
            
        except ImportError:
            self.logger.critical("{0} : yfinance package required for Yahoo data loading".format(self.Name))
            exit(1)
        except Exception as e:
            self.logger.error("{0} : Yahoo download error for ticker '{1}' -> {2}".format(
                self.Name, ticker, str(e)))
            return None

    #-----------------------------------------------------------------------------------------------
    def _normalize_timezone(self, df: pd.DataFrame, ticker: str) -> pd.DataFrame:
        """Normalize timezone for Yahoo Finance data to UTC"""
        try:
            # Ensure data is in UTC timezone
            return normalize_timezone(df=df, ticker=ticker, logger=self.logger, 
                                      sql_conn=self.store_engine.sql_conn, instance_name=self.Name)
        except Exception as e:
            self.logger.error("{0} : timezone normalization failed for ticker '{1}' -> {2}".format(
                self.Name, ticker, str(e)))
            return df

    #-----------------------------------------------------------------------------------------------
    def _check_minimum_data_points(self, ticker: str, clean_data: pd.DataFrame, 
                                  start_date: datetime, end_date: datetime) -> Optional[str]:
        """Check if we have sufficient data points"""
        # Convert UTC dates to naive for calendar operations
        start_dt_naive = pd.to_datetime(start_date).tz_convert(None)
        end_dt_naive = pd.to_datetime(end_date).tz_convert(None)
        
        expected_trading_days = len(self.calendar.sessions_in_range(
            start_dt_naive.strftime("%Y-%m-%d"), end_dt_naive.strftime("%Y-%m-%d"))) - 2  # -2 for Yahoo date range exclusivity
        
        having_days = len(clean_data)
        if having_days < expected_trading_days:
            self.logger.error("{0} : insufficient data points for ticker '{1}' : expected {2} -> having {3}".format(
                self.Name, ticker, expected_trading_days, having_days))
            return "Insufficient data points: expected {0}, got {1}".format(expected_trading_days, having_days)
        return None

    #-----------------------------------------------------------------------------------------------
    def _handle_nan_values(self, ticker: str, clean_data: pd.DataFrame, required_cols: list) -> list:
        """Handle NaN values in the data"""
        issues = []
        nan_counts = clean_data[required_cols].isna().sum()
        
        if nan_counts.any():
            issues.append("NaN values found: {0}".format(nan_counts.to_dict()))
            self.logger.warning("{0} : NaN values found for ticker '{1}' : {2}".format(
                self.Name, ticker, nan_counts.to_dict()))
            
            self.logger.info("{0} : filling NaN values for ticker '{1}'".format(self.Name, ticker))
            # Fill missing Open with previous day's Close
            mask_open = clean_data['open'].isna() & clean_data['close'].shift(1).notna()
            clean_data.loc[mask_open, 'open'] = clean_data['close'].shift(1)[mask_open]
            
            # Fill missing Close with next day's Open
            mask_close = clean_data['close'].isna() & clean_data['open'].shift(-1).notna()
            clean_data.loc[mask_close, 'close'] = clean_data['open'].shift(-1)[mask_close]
            
        return issues

    #-----------------------------------------------------------------------------------------------
    def _convert_to_float(self, ticker: str, clean_data: pd.DataFrame, required_cols: list) -> list:
        """Convert data columns to float type"""
        issues = []
        try:
            for col in required_cols:
                if col in clean_data.columns:
                    clean_data[col] = clean_data[col].astype(float)
        except Exception as e:
            error_msg = "Could not convert data to float: {0}".format(str(e))
            issues.append(error_msg)
            self.logger.error("{0} : {1} for ticker '{2}'".format(self.Name, error_msg, ticker))
            
        return issues

    #-----------------------------------------------------------------------------------------------
    def _validate_price_consistency(self, ticker: str, clean_data: pd.DataFrame) -> list:
        """Validate price consistency (High >= Open/Close, Low <= Open/Close)"""
        issues = []
        
        # Check High >= Open/Close
        if (clean_data['high'] < clean_data[['open','close']].max(axis=1)).any():
            issues.append("High values lower than Open or Close")
            self.logger.error("{0} : some High values are lower than Open or Close for ticker '{1}'".format(
                self.Name, ticker))
                
        # Check Low <= Open/Close  
        if (clean_data['low'] > clean_data[['open','close']].min(axis=1)).any():
            issues.append("Low values higher than Open or Close")
            self.logger.error("{0} : some Low values are higher than Open or Close for ticker '{1}'".format(
                self.Name, ticker))
                
        # Check High >= Low
        if all(col in clean_data.columns for col in ['high', 'low']):
            invalid_high_low = (clean_data['high'] < clean_data['low']).sum()
            if invalid_high_low > 0:
                issues.append("High < Low found in {0} rows".format(invalid_high_low))
                self.logger.error("{0} : High < Low found for ticker '{1}' in {2} rows".format(
                    self.Name, ticker, invalid_high_low))
                
                # Fix by swapping High and Low where necessary
                self.logger.info("{0} : fixing High < Low inconsistencies for ticker '{1}'".format(self.Name, ticker))
                mask = clean_data['high'] < clean_data['low']
                clean_data.loc[mask, ['high', 'low']] = clean_data.loc[mask, ['low', 'high']].values
                
        return issues

    #-----------------------------------------------------------------------------------------------
    def _handle_zero_prices(self, ticker: str, clean_data: pd.DataFrame) -> list:
        """Handle zero or negative prices"""
        issues = []
        price_cols = ['open', 'high', 'low', 'close']
        
        for col in price_cols:
            if col in clean_data.columns:
                zero_or_negative = (clean_data[col] <= 0).sum()
                if zero_or_negative > 0:
                    issues.append("Zero/negative prices in {0}: {1}".format(col, zero_or_negative))
                    self.logger.error("{0} : zero/negative prices for ticker '{1}' in {2}: {3}".format(
                        self.Name, ticker, col, zero_or_negative))
                    
                    self.logger.info("{0} : replacing zero prices with forwarded data for ticker '{1}'".format(
                        self.Name, ticker))
                    clean_data[col] = clean_data[col].replace(0, np.nan).ffill()
                    
        return issues

    #-----------------------------------------------------------------------------------------------
    def _validate_datetime_index(self, ticker: str, clean_data: pd.DataFrame) -> list:
        """Ensure index is proper datetime in UTC"""
        issues = []
        if not isinstance(clean_data.index, pd.DatetimeIndex):
            try:
                clean_data.index = pd.to_datetime(clean_data.index)
            except Exception as e:
                error_msg = "Could not convert index to datetime: {0}".format(str(e))
                issues.append(error_msg)
                self.logger.error("{0} : {1} for ticker '{2}'".format(self.Name, error_msg, ticker))

        return issues

    #-----------------------------------------------------------------------------------------------
    def _remove_duplicates(self, ticker: str, clean_data: pd.DataFrame) -> pd.DataFrame:
        """Remove duplicate dates from data"""
        initial_count = len(clean_data)
        clean_data = clean_data.sort_index()
        clean_data = clean_data[~clean_data.index.duplicated(keep='last')]
        
        if len(clean_data) < initial_count:
            removed_count = initial_count - len(clean_data)
            self.logger.error("{0} : {1} duplicate dates removed for ticker '{2}'".format(
                self.Name, removed_count, ticker))
                
        return clean_data



#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser
    
    parser = argparseArgumentParser()
    parser.add_argument("--name", default="YahooDataLoader")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default="8000")
    parser.add_argument("--conf", default="C://Users//Ruzava//Desktop//backtest//backtest.cfg")
    parser.add_argument("--log_level", default="INFO")
    args = parser.parse_args()
    
    # CRITICAL: Handle missing dependencies properly
    try:
        from sys import path
        path.extend([".."])
        from toReplace import get_config_logger
    except ImportError as e:
        print("CRITICAL: Could not import required modules - {0}".format(str(e)))
        print("This module is designed to be part of a larger project structure")
        exit(1)

    from src.backtest_storage import BacktestStorage

    config, logger = get_config_logger(config=args.conf)
    
    arctic_connection = "lmdb://{0}".format(config.parser['BACKTEST']['ENGINE_STORAGE_URI'])
    store_engine = BacktestStorage(logger=logger, config=config, arctic_connection_string=arctic_connection)

    loader = YahooStockLoader(config=config, logger=logger, store_engine=store_engine)

    ticker = "NVDA"

    # Test with single ticker - all dates will be converted to UTC
    data = loader.get_ohlcv_data(ticker=ticker, timeframe="1d", 
                                start_date="2020-01-01 00:00:00", 
                                end_date="2025-12-03 23:59:59")
    
    if data is not None:
        print("{0} : successfully loaded {1} records for {2}".format(loader.Name, ticker, len(data)))
        print("{0} : data timezone: {1}".format(loader.Name, data.index.tz))
        print("{0} : data sample:\n{1}".format(loader.Name, data.head()))
    else:
        print("{0} : failed to load data for AAPL".format(loader.Name))


    print(data)