#!/usr/bin/env python
# coding:utf-8
"""
ESSENTIAL PROCESS:
    Yahoo Finance specialized data loader. Handles historical OHLCV 
    downloads with retry logic and timeframe lookback validation.

DATA FLOW:
    1. Receives ticker/timeframe request.
    2. Validates if the requested range is within Yahoo's specific lookback limits 
       (e.g., 60 days for 15m).
    3. Resets cookies and downloads data via yfinance.
    4. Normalizes timezones to UTC.
    5. Validates price consistency (High >= Low, etc.) before saving.

KEY PARAMETERS:
    - MAX_RETRY: Number of download attempts before failure.
    - timeframes_lookback: Mapping of timeframe to historical data availability.
"""

from typing import Any, Optional, Dict, List
from datetime import datetime as dtDateTime, timedelta as dtTimeDelta
from time import sleep as timeSleep

import pandas as pd
import numpy as np

from .base_data_loader import BaseDataLoader
from ..utils.data_helpers import normalize_timezone

# -----------------------------------------------------------------------------------------------

MAX_RETRY = 3
RETRY_DELAY = 3

# -----------------------------------------------------------------------------------------------


class YahooStockLoader(BaseDataLoader):
    """
    Yahoo Finance specific data loader implementation.
    """
    Name = "YahooDataLoader"

    # Yahoo Finance timeframe limitations
    timeframes_lookback = {
        "1m": dtTimeDelta(days=7),
        "2m": dtTimeDelta(days=15),
        "5m": dtTimeDelta(days=30),
        "15m": dtTimeDelta(days=60),
        "30m": dtTimeDelta(days=60),
        "1h": dtTimeDelta(days=120),
        "1d": None,
        "5d": None,
        "1wk": None,
        "1mo": None,
        "3mo": None,
    }

    # -----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, store_engine: object, name: Optional[str] = None):
        super().__init__(config=config, logger=logger, store_engine=store_engine, name=name)
        self._needs_update = self._needs_update_specific
        self._setup_yahoo_defaults()

    # -----------------------------------------------------------------------------------------------
    def get_ohlcv_data(self, ticker: str, timeframe: str, start_date: str, 
                       end_date: str, force_downloading: bool = False) -> Optional[pd.DataFrame]:
        """Get OHLCV data for specified ticker - Yahoo specific entry point"""
        end_date = self._check_end_date(end_date=end_date)
        return self.get_data(ticker=ticker, timeframe=timeframe, start_date=start_date,
                            end_date=end_date, data_type="OHLCV", force_downloading=force_downloading)

    # -----------------------------------------------------------------------------------------------
    def update_ohlcv_data(self, ticker: str, timeframe: str, start_date: str, 
                          end_date: str, force_downloading: bool = False) -> bool:
        """Update OHLCV data for specified ticker - Yahoo specific entry point"""
        end_date = self._check_end_date(end_date=end_date)
        return self.update_data(ticker=ticker, timeframe=timeframe, start_date=start_date,
                               end_date=end_date, force_downloading=force_downloading)
                    
    # -----------------------------------------------------------------------------------------------
    def _needs_update_specific(self, df_data: pd.DataFrame, start_date: pd.Timestamp, end_date: pd.Timestamp) -> Optional[pd.Timestamp]:
        """Check if data needs to be updated using exchange calendar"""
        if df_data.empty:
            return start_date

        next_day_after_last = (df_data.index.max() + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        end_date_naive = end_date.strftime("%Y-%m-%d")
        trading_days = self.calendar.sessions_in_range(next_day_after_last, end_date_naive)

        if len(trading_days) > 0:
            update_start = pd.to_datetime(trading_days[0]).tz_localize("UTC")
            if update_start.strftime("%Y-%m-%d") != end_date.strftime("%Y-%m-%d"):
                return update_start
            
        return None

    # -----------------------------------------------------------------------------------------------
    def _setup_yahoo_defaults(self) -> None:
        """Called from __init__ - setup Yahoo specific defaults"""
        self.max_retries = MAX_RETRY
        self.retry_delay = RETRY_DELAY

    # -----------------------------------------------------------------------------------------------
    def _check_end_date(self, end_date: str) -> str:
        """Adjust end date to exclude today if necessary"""
        from tzlocal import get_localzone as tzGetLocalZone
        
        midnight_local_UTC = (pd.to_datetime(dtDateTime.now())
                              .tz_localize(tzGetLocalZone())
                              .normalize()
                              .tz_convert("UTC")
                            )
        end_dt = pd.to_datetime(end_date).tz_localize(tzGetLocalZone()).tz_convert("UTC")
        if end_dt > midnight_local_UTC:
            self.logger.warning("{0} : end date adjusted to exclude today as Yahoo Finance doesn't provide today's quotes".format(self.Name))
            return (midnight_local_UTC - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        return end_date

    # -----------------------------------------------------------------------------------------------
    def _download_data(self, ticker: str, timeframe: str, start_date: pd.Timestamp, 
                      end_date: pd.Timestamp) -> Optional[pd.DataFrame]:
        """Download data from Yahoo Finance with retry logic"""
        for attempt in range(self.max_retries):
            try:
                self.logger.info("{0} : downloading OHLCV data for '{1}' from Yahoo Finance (attempt {2})".format(
                    self.Name, ticker, attempt + 1))
                
                self._reset_yahoo_session()
                
                if not self._validate_timeframe(timeframe=timeframe):
                    return None
                    
                pd_data = self._download_from_yahoo(ticker=ticker, timeframe=timeframe, 
                                                    start_date=start_date, end_date=end_date)
                
                if pd_data is not None and not pd_data.empty:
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
                
            if attempt < self.max_retries - 1:
                timeSleep(self.retry_delay)
        
        self.logger.error("{0} : all download attempts failed for ticker '{1}'".format(self.Name, ticker))
        return None

    # -----------------------------------------------------------------------------------------------
    def _validate_data(self, ticker: str, clean_data: pd.DataFrame, start_date: pd.Timestamp, 
                      end_date: pd.Timestamp) -> Any:
        """Validate and clean the downloaded Yahoo Finance data"""
        issues = []
        clean_data.columns = [c.lower() for c in clean_data.columns]
        required_cols = ["open", "high", "low", "close", "volume"]
        missing_cols = [col for col in required_cols if col not in clean_data.columns.str.lower()]
        
        if missing_cols:
            issues.append("Missing columns: {0}".format(missing_cols))
            self.logger.error("{0} : columns '{1}' are missing for ticker '{2}'".format(
                self.Name, missing_cols, ticker))  

        min_data_check = self._check_minimum_data_points(ticker=ticker, clean_data=clean_data,
                                                        start_date=start_date, end_date=end_date)
        if min_data_check:
            issues.append(min_data_check)
            
        nan_issues = self._handle_nan_values(ticker=ticker, clean_data=clean_data, required_cols=required_cols)
        if nan_issues:
            issues.extend(nan_issues)
            
        type_issues = self._convert_to_float(ticker=ticker, clean_data=clean_data, required_cols=required_cols)
        if type_issues:
            issues.extend(type_issues)
            
        price_issues = self._validate_price_consistency(ticker=ticker, clean_data=clean_data)
        if price_issues:
            issues.extend(price_issues)
            
        zero_issues = self._handle_zero_prices(ticker=ticker, clean_data=clean_data)
        if zero_issues:
            issues.extend(zero_issues)
            
        index_issues = self._validate_datetime_index(ticker=ticker, clean_data=clean_data)
        if index_issues:
            issues.extend(index_issues)
            
        clean_data = self._remove_duplicates(ticker=ticker, clean_data=clean_data)
        
        is_valid = len(issues) == 0
        return type('DataValidationResult', (), {
            'is_valid': is_valid,
            'issues': issues,
            'cleaned_data': clean_data if not clean_data.empty else None
        })()

    # -----------------------------------------------------------------------------------------------
    def _get_safe_start_date(self, timeframe: str, start_date: pd.Timestamp) -> pd.Timestamp:
        """Ensure requested start_date is within Yahoo's allowed history range.""" 
        timeframe = timeframe.lower()
        
        if not self._is_valid_timeframe(timeframe=timeframe):
            self.logger.error("{0} : invalid timeframe '{1}'".format(self.Name, timeframe))
            return start_date

        max_delta = self.timeframes_lookback[timeframe]  
        if max_delta is None:
            return start_date   

        try:
            from tzlocal import get_localzone as tzGetLocalZone
            today_utc = pd.to_datetime(dtDateTime.now(tz=tzGetLocalZone())).tz_convert("UTC")
            cutoff_date = today_utc - max_delta
            
            if start_date < cutoff_date:
                self.logger.warning("{0} : start date adjusted from {1} to {2} for timeframe '{3}'".format(
                    self.Name, start_date.strftime('%Y-%m-%d'), cutoff_date.strftime('%Y-%m-%d'), timeframe))
                return cutoff_date      
        except ImportError:
            self.logger.critical("{0} : tzlocal package required for timezone operations".format(self.Name))
            exit(1)

        return start_date
    
    # -----------------------------------------------------------------------------------------------
    def _is_valid_timeframe(self, timeframe: str) -> bool:
        """Check if timeframe exists in Yahoo Finance supported timeframes"""
        return timeframe in self.timeframes_lookback
    
    # -----------------------------------------------------------------------------------------------
    def _validate_timeframe(self, timeframe: str) -> bool:
        """Validate Yahoo Finance timeframe"""
        if not self._is_valid_timeframe(timeframe=timeframe):
            self.logger.error("{0} : invalid timeframe '{1}'".format(self.Name, timeframe))
            return False
        return True

    # -----------------------------------------------------------------------------------------------
    def _reset_yahoo_session(self) -> None:
        """Reset Yahoo Finance session to avoid download limits"""
        try:
            from requests import Session as requestsSession
            import yfinance as yf
            yf.shared._SESSION = requestsSession()
        except ImportError:
            self.logger.critical("{0} : yfinance package required for Yahoo data loading".format(self.Name))
            exit(1)

    # -----------------------------------------------------------------------------------------------
    def _download_from_yahoo(self, ticker: str, timeframe: str, start_date: pd.Timestamp, 
                            end_date: pd.Timestamp) -> Optional[pd.DataFrame]:
        """Actual Yahoo Finance download implementation"""
        try:
            import yfinance as yf
            
            safe_start_date = self._get_safe_start_date(timeframe=timeframe, start_date=start_date)
            start_date_naive = safe_start_date.tz_convert(None)
            end_date_naive = end_date.tz_convert(None)
            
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

    # -----------------------------------------------------------------------------------------------
    def _normalize_timezone(self, df: pd.DataFrame, ticker: str) -> pd.DataFrame:
        """Normalize timezone for Yahoo Finance data to UTC"""
        try:
            return normalize_timezone(df=df, ticker=ticker, logger=self.logger, 
                                      sql_conn=self.store_engine.sql_conn, instance_name=self.Name)
        except Exception as e:
            self.logger.error("{0} : timezone normalization failed for ticker '{1}' -> {2}".format(
                self.Name, ticker, str(e)))
            return df

    # -----------------------------------------------------------------------------------------------
    def _check_minimum_data_points(self, ticker: str, clean_data: pd.DataFrame, 
                                  start_date: pd.Timestamp, end_date: pd.Timestamp) -> Optional[str]:
        """Check if we have sufficient data points"""
        start_dt_naive = pd.to_datetime(start_date).tz_convert(None)
        end_dt_naive = pd.to_datetime(end_date).tz_convert(None)
        
        expected_trading_days = len(self.calendar.sessions_in_range(
            start_dt_naive.strftime("%Y-%m-%d"), end_dt_naive.strftime("%Y-%m-%d"))) - 2
        
        having_days = len(clean_data)
        if having_days < expected_trading_days:
            self.logger.error("{0} : insufficient data points for ticker '{1}' : expected {2} -> having {3}".format(
                self.Name, ticker, expected_trading_days, having_days))
            return "Insufficient data points"
        return None

    # -----------------------------------------------------------------------------------------------
    def _handle_nan_values(self, ticker: str, clean_data: pd.DataFrame, required_cols: List[str]) -> List[str]:
        """Handle NaN values in the data"""
        issues = []
        nan_counts = clean_data[required_cols].isna().sum()
        
        if nan_counts.any():
            issues.append("NaN values found")
            self.logger.warning("{0} : NaN values found for ticker '{1}' : {2}".format(
                self.Name, ticker, nan_counts.to_dict()))
            
            clean_data['open'] = clean_data['open'].fillna(clean_data['close'].shift(1))
            clean_data['close'] = clean_data['close'].fillna(clean_data['open'].shift(-1))
            
        return issues

    # -----------------------------------------------------------------------------------------------
    def _convert_to_float(self, ticker: str, clean_data: pd.DataFrame, required_cols: List[str]) -> List[str]:
        """Convert data columns to float type"""
        issues = []
        try:
            for col in required_cols:
                if col in clean_data.columns:
                    clean_data[col] = clean_data[col].astype(float)
        except Exception as e:
            issues.append("Float conversion failed")
            self.logger.error("{0} : conversion failed for ticker '{1}' -> {2}".format(self.Name, ticker, e))
            
        return issues

    # -----------------------------------------------------------------------------------------------
    def _validate_price_consistency(self, ticker: str, clean_data: pd.DataFrame) -> List[str]:
        """Validate price consistency (High >= Open/Close, Low <= Open/Close)"""
        issues = []
        
        if (clean_data['high'] < clean_data[['open','close']].max(axis=1)).any():
            issues.append("High consistency issue")
            self.logger.error("{0} : high price inconsistency for ticker '{1}'".format(self.Name, ticker))
                
        if (clean_data['low'] > clean_data[['open','close']].min(axis=1)).any():
            issues.append("Low consistency issue")
            self.logger.error("{0} : low price inconsistency for ticker '{1}'".format(self.Name, ticker))
                
        if all(col in clean_data.columns for col in ['high', 'low']):
            invalid_high_low = (clean_data['high'] < clean_data['low']).sum()
            if invalid_high_low > 0:
                issues.append("High < Low found")
                self.logger.info("{0} : fixing High < Low inconsistencies for ticker '{1}'".format(self.Name, ticker))
                mask = clean_data['high'] < clean_data['low']
                clean_data.loc[mask, ['high', 'low']] = clean_data.loc[mask, ['low', 'high']].values
                
        return issues

    # -----------------------------------------------------------------------------------------------
    def _handle_zero_prices(self, ticker: str, clean_data: pd.DataFrame) -> List[str]:
        """Handle zero or negative prices"""
        issues = []
        price_cols = ['open', 'high', 'low', 'close']
        
        for col in price_cols:
            if col in clean_data.columns:
                zero_or_negative = (clean_data[col] <= 0).sum()
                if zero_or_negative > 0:
                    issues.append("Zero price issue")
                    self.logger.info("{0} : replacing zero prices for ticker '{1}'".format(self.Name, ticker))
                    clean_data[col] = clean_data[col].replace(0, np.nan).ffill()
                    
        return issues

    # -----------------------------------------------------------------------------------------------
    def _validate_datetime_index(self, ticker: str, clean_data: pd.DataFrame) -> List[str]:
        """Ensure index is proper datetime"""
        issues = []
        if not isinstance(clean_data.index, pd.DatetimeIndex):
            try:
                clean_data.index = pd.to_datetime(clean_data.index)
            except Exception as e:
                issues.append("Index conversion failed")
                self.logger.error("{0} : index failure for ticker '{1}' -> {2}".format(self.Name, ticker, e))

        return issues

    # -----------------------------------------------------------------------------------------------
    def _remove_duplicates(self, ticker: str, clean_data: pd.DataFrame) -> pd.DataFrame:
        """Remove duplicate dates from data"""
        initial_count = len(clean_data)
        clean_data = clean_data.sort_index()
        clean_data = clean_data[~clean_data.index.duplicated(keep='last')]
        
        if len(clean_data) < initial_count:
            self.logger.warning("{0} : duplicates removed for ticker '{1}'".format(self.Name, ticker))
                
        return clean_data