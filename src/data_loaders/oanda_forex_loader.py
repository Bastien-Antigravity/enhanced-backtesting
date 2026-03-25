#!/usr/bin/env python
# coding:utf-8

from typing import Optional, Dict, Any
from datetime import datetime, timezone
import pandas as pd

from .base_data_loader import BaseDataLoader





class OandaForexLoader(BaseDataLoader):
    """Oanda data loader implementation for financial data retrieval"""
    Name = "OandaDataLoader"

    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, store_engine: object, *, name: Optional[str] = None):
        super().__init__(config=config, logger=logger, store_engine=store_engine, name=name)
        self._setup_oanda_client()

    #-----------------------------------------------------------------------------------------------
    # Internal methods at bottom in usage order
    def _setup_oanda_client(self) -> None:
        """Setup Oanda API client with configuration"""
        try:
            # CRITICAL: Check for required Oanda package
            try:
                import oandapyV20
                from oandapyV20 import API
            except ImportError:
                self.logger.critical("{0} : oandapyV20 package not installed".format(self.Name))
                exit(1)
            
            # Initialize Oanda client
            api_key = self.config.get('OANDA', 'API_KEY')
            environment = self.config.get('OANDA', 'ENVIRONMENT', 'practice')
            
            self.client = API(
                access_token=api_key,
                environment=environment
            )
            self.logger.info("{0} : Oanda client initialized successfully".format(self.Name))
            
        except Exception as e:
            self.logger.critical("{0} : Oanda client setup failed -> {1}".format(self.Name, str(e)))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _download_data(self, ticker: str, timeframe: str, start_date: datetime, 
                      end_date: datetime) -> Optional[pd.DataFrame]:
        """Download data from Oanda API - implementation of base class abstract method"""
        try:
            import oandapyV20.endpoints.instruments as instruments
            
            # Map timeframe to Oanda format
            oanda_timeframe = self._map_timeframe(timeframe=timeframe)
            
            # Convert UTC datetime to Oanda format strings (Oanda expects UTC)
            start_str = start_date.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
            end_str = end_date.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
            
            # Create API request
            params = {
                "from": start_str,
                "to": end_str,
                "granularity": oanda_timeframe,
                "price": "M"  # Midpoint candles
            }
            
            request = instruments.InstrumentsCandles(
                instrument=ticker,
                params=params
            )
            
            # Execute request
            response = self.client.request(request)
            
            # Parse response to DataFrame
            data = self._parse_oanda_response(response=response)
            return data
            
        except Exception as e:
            self.logger.error("{0} : Oanda download failed for ticker='{1}' -> {2}".format(self.Name, ticker, str(e)))
            return None

    #-----------------------------------------------------------------------------------------------
    def _validate_data(self, ticker: str, clean_data: pd.DataFrame, start_date: datetime, 
                      end_date: datetime) -> Any:
        """Validate and clean the downloaded Oanda data - implementation of base class abstract method"""
        # Create a simple validation result structure
        class DataValidationResult:
            def __init__(self, is_valid: bool, issues: list, cleaned_data: pd.DataFrame):
                self.is_valid = is_valid
                self.issues = issues
                self.cleaned_data = cleaned_data
        
        try:
            issues = []
            
            # Check if data is empty
            if clean_data.empty:
                issues.append("Empty data received from Oanda")
                return DataValidationResult(False, issues, clean_data)
            
            # Check for required columns
            required_columns = ['open', 'high', 'low', 'close', 'volume']
            missing_columns = [col for col in required_columns if col not in clean_data.columns]
            if missing_columns:
                issues.append("Missing required columns: {0}".format(missing_columns))
                return DataValidationResult(False, issues, clean_data)
            
            # Check for NaN values
            nan_counts = clean_data[required_columns].isna().sum()
            if nan_counts.any():
                issues.append("NaN values found in columns: {0}".format(nan_counts[nan_counts > 0].to_dict()))
                # Remove rows with NaN values in required columns
                clean_data = clean_data.dropna(subset=required_columns)
            
            # Check for zero or negative prices
            price_columns = ['open', 'high', 'low', 'close']
            invalid_prices = clean_data[price_columns].le(0).any(axis=1)
            if invalid_prices.any():
                issues.append("Zero or negative prices found in {0} rows".format(invalid_prices.sum()))
                # Remove rows with invalid prices
                clean_data = clean_data[~invalid_prices]
            
            # Ensure index is datetime and in UTC
            if not isinstance(clean_data.index, pd.DatetimeIndex):
                issues.append("Index is not DatetimeIndex")
                return DataValidationResult(False, issues, clean_data)
            
            # Ensure index is UTC timezone aware
            if clean_data.index.tz is None:
                issues.append("Index is not timezone aware - converting to UTC")
                clean_data.index = clean_data.index.tz_localize('UTC')
            elif clean_data.index.tz != timezone.utc:
                issues.append("Index is not UTC - converting to UTC")
                clean_data.index = clean_data.index.tz_convert('UTC')
            
            clean_data = clean_data.sort_index()
            
            # Check date range coverage (all dates should be UTC)
            data_start = clean_data.index.min()
            data_end = clean_data.index.max()
            
            if data_start > start_date:
                issues.append("Data starts after requested start date: {0} > {1}".format(data_start, start_date))
            
            if data_end < end_date:
                issues.append("Data ends before requested end date: {0} < {1}".format(data_end, end_date))
            
            # If we have any critical issues, mark as invalid
            is_valid = len([issue for issue in issues if "Missing required" in issue or "Empty" in issue]) == 0
            
            self.logger.info("{0} : validation completed for ticker '{1}' - valid: {2}, issues: {3}".format(
                self.Name, ticker, is_valid, len(issues)))
            
            return DataValidationResult(is_valid, issues, clean_data)
            
        except Exception as e:
            self.logger.error("{0} : validation failed for ticker '{1}' -> {2}".format(self.Name, ticker, str(e)))
            return DataValidationResult(False, [str(e)], clean_data)

    #-----------------------------------------------------------------------------------------------
    def _parse_oanda_response(self, response: Dict[str, Any]) -> pd.DataFrame:
        """Parse Oanda API response to pandas DataFrame"""
        try:
            candles = response.get('candles', [])
            
            data = []
            for candle in candles:
                if candle['complete']:
                    # Oanda returns UTC timestamps - ensure they're properly localized as UTC
                    timestamp = pd.to_datetime(candle['time'])
                    if timestamp.tzinfo is None:
                        timestamp = timestamp.tz_localize('UTC')
                    else:
                        timestamp = timestamp.tz_convert('UTC')
                    
                    row = {
                        'open': float(candle['mid']['o']),
                        'high': float(candle['mid']['h']),
                        'low': float(candle['mid']['l']),
                        'close': float(candle['mid']['c']),
                        'volume': int(candle['volume'])
                    }
                    data.append((timestamp, row))
            
            if data:
                # Create DataFrame with proper UTC index
                timestamps, rows = zip(*data)
                df = pd.DataFrame(rows, index=timestamps)
                df.sort_index(inplace=True)
                return df
            else:
                return pd.DataFrame()
            
        except Exception as e:
            self.logger.error("{0} : Oanda response parsing failed -> {1}".format(self.Name, str(e)))
            return pd.DataFrame()

    #-----------------------------------------------------------------------------------------------
    def _map_timeframe(self, timeframe: str) -> str:
        """Map standard timeframe to Oanda granularity"""
        timeframe_map = {
            '1m': 'M1',
            '5m': 'M5', 
            '15m': 'M15',
            '30m': 'M30',
            '1h': 'H1',
            '2h': 'H2',
            '4h': 'H4',
            '1d': 'D',
            '1w': 'W',
            '1M': 'M'
        }
        return timeframe_map.get(timeframe, 'H1')

    #-----------------------------------------------------------------------------------------------
    def _get_asset_type(self, ticker: str) -> str:
        """Override base method - Oanda deals with forex pairs"""
        # Oanda primarily deals with forex, but could also have CFDs
        if '_' in ticker and len(ticker) == 7:  # Typical forex pair format like EUR_USD
            return 'forex'
        else:
            return 'crypto'  # Oanda also offers crypto CFDs



#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser
    
    parser = argparseArgumentParser()
    parser.add_argument("--name", default="OandaDataLoader")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default="8000")
    parser.add_argument("--conf", default="config.json")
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
    
    # Example usage with proper error handling
    try:
        config, logger = get_config_logger(config=args.conf)
        
        logger.info("{0} started".format(OandaDataLoader.Name))
        
        # Create a mock store_engine for testing
        class MockStoreEngine:
            def get_dataframe(self, *args, **kwargs): return None
            def store_dataframe(self, *args, **kwargs): return True
            def delete_dataframe(self, *args, **kwargs): return True
            def list_libraries(self, *args, **kwargs): return []
        
        store_engine = MockStoreEngine()
        
        # Create OandaDataLoader instance
        data_loader = OandaDataLoader(config=config, logger=logger, store_engine=store_engine)
        
        # Test data retrieval using base class method
        test_data = data_loader.get_data(
            ticker="EUR_USD",
            timeframe="1h",
            data_type="OHLCV"
        )
        
        if test_data is not None:
            logger.info("{0} : successfully retrieved test data, shape: {1}".format(
                data_loader.Name, test_data.shape))
        else:
            logger.error("{0} : failed to retrieve test data".format(data_loader.Name))
        
    except Exception as e:
        print("CRITICAL: Main execution failed - {0}".format(str(e)))
        exit(1)