#!/usr/bin/env python
# coding:utf-8

from typing import Optional, Dict, Any, List
from datetime import datetime, timezone
import pandas as pd





class ArcticDBStorage:
    """ArcticDB storage manager for financial data pipeline with multi-timeframe and strategy support"""
    Name = "ArcticDBStorage"
    
    # Valid asset types
    VALID_ASSET_TYPES = ['equity', 'crypto', 'forex', 'commodity', 'index', 'etf', 'future']
   
    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, connection_string: str, name: Optional[str] = None):
        self.config = config
        self.logger = logger
        if not name is None: self.Name = name
        
        try:
            from arcticdb import Arctic
            self.arctic = Arctic(uri=connection_string)
            self.logger.info("{0} : connected to ArcticDB at '{1}'".format(self.Name, connection_string))
        except ImportError:
            self.logger.critical("{0} : ArcticDB package not installed...".format(self.Name))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)
        except Exception as e:
            self.logger.critical("{0} : ArcticDB connection failed -> {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    # Core public methods in calling sequence
    def store_dataframe(self, df_data: pd.DataFrame, ticker: str, timeframe: str,  
                        data_type: str, asset_type: str, metadata: Dict[str, Any], 
                        strategy_id: Optional[str] = None) -> bool:
        """
        Store different data types with timeframe and strategy support

        data_type options:
        - 'ohlcv' (raw data)
        - 'ta_indicators' (step 1)
        - 'regime_features' (step 2) 
        - 'enhanced_features' (step 3)
        - 'backtest_strategy_id' (backtest(s))
        
        metadata required: 
        metadata: {
            creation_date : datetime
        }

        backtest results 
        metadata: {
            creation_date : datetime
            strategy_params : {key:value},
            summary_metrics : bt.stats,
        }
        """
        # Validate asset type
        if not self._validate_asset_type(asset_type):
            return False
            
        if not "creation_date" in metadata.keys():
            self.logger.error("{0} : missing 'creation_date' entry in metadata provided for ticker : '{1}', type={2}, timeframe={3}, strategy={4}, asset_type={5}".format(
            self.Name, ticker, data_type, timeframe, strategy_id, asset_type))
            return False

        self.logger.info("{0} : storing data for ticker : '{1}', type={2}, timeframe={3}, strategy={4}, asset_type={5}".format(
            self.Name, ticker, data_type, timeframe, strategy_id, asset_type))
        
        # Build library name with asset type, timeframe and strategy context
        library_name = self._build_library_name(ticker=ticker, timeframe=timeframe, asset_type=asset_type)
        
        # Create library if it doesn't exist
        if library_name not in self.arctic.list_libraries():
            self.arctic.create_library(library_name)
            self.logger.info("{0} : library '{1}' has been created...".format(self.Name, library_name))
        
        library = self.arctic[library_name]
        
        # Build comprehensive metadata with UTC timestamp
        full_metadata = {
            'ticker': ticker,
            'timeframe': timeframe,
            'data_type': data_type,
            'asset_type': asset_type,
            'timestamp': datetime.now(timezone.utc),
            'version': 'v1'
        }
        if metadata:
            full_metadata.update(metadata)
        
        # Determine ticker name for storage
        storage_ticker = self._build_ticker_name(ticker=ticker, timeframe=timeframe, 
                                         asset_type=asset_type, data_type=data_type, 
                                         strategy_id=strategy_id)

        try:
            # Append or write new data
            if library.has_symbol(storage_ticker):
                existing_data: pd.DataFrame = library.read(storage_ticker).data
                # Combine and remove duplicates
                combined_data = pd.concat([existing_data, df_data], axis=0, ignore_index=False).sort_index()
                # ~ means in case of duplicated, take the most newer (downloaded)
                combined_data = combined_data[~combined_data.index.duplicated(keep='last')]
                library.write(
                    symbol=storage_ticker,
                    data=combined_data,
                    metadata=full_metadata,
                    prune_previous_versions=True
                )
                self.logger.info("{0} : datas for ticker : '{1}' (type={2}, timeframe={3}, strategy={4}, asset_type={5}) has been successfully updated in ArcticDB library : '{6}'!".format(
                    self.Name, ticker, data_type, timeframe, strategy_id, asset_type, library.name))
            else:
                library.write(
                    symbol=storage_ticker,
                    data=df_data,
                    metadata=full_metadata
                )
                self.logger.info("{0} : datas for ticker : '{1}' (type={2}, timeframe={3}, strategy={4}, asset_type={5}) has been successfully added in ArcticDB library : '{6}'!".format(
                    self.Name, ticker, data_type, timeframe, strategy_id, asset_type, library.name))
            return True
        except Exception as e:
            self.logger.error("{0} : error while trying to save datas for ticker : '{1}' (type={2}, timeframe={3}, strategy={4}, asset_type={5}) in ArcticDB library : '{6}' -> {7}".format(
                self.Name, ticker, data_type, timeframe, strategy_id, asset_type, library.name, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    def get_dataframe(self, ticker: str, timeframe: str, data_type: str,
                      asset_type: str, strategy_id: Optional[str] = None) -> Optional[pd.DataFrame]:
        """Retrieve specific data type for ticker with timeframe and strategy context"""
        # Validate asset type
        if not self._validate_asset_type(asset_type):
            return None
            
        self.logger.info("{0} : retrieving dataframe for ticker : '{1}', type={2}, timeframe={3}, asset_type={4}, strategy={5}".format(
            self.Name, ticker, data_type, timeframe, asset_type, strategy_id))
        
        library_name = self._build_library_name(ticker=ticker, timeframe=timeframe, asset_type=asset_type)
        storage_ticker = self._build_ticker_name(ticker=ticker, timeframe=timeframe, 
                                         asset_type=asset_type, data_type=data_type, 
                                         strategy_id=strategy_id)
        
        try:
            if library_name in self.arctic.list_libraries():
                library = self.arctic.get_library(library_name)
                if library.has_symbol(storage_ticker):
                    self.logger.info("{0} : datas found for ticker : '{1}'".format(self.Name, storage_ticker))
                    return library.read(storage_ticker).data
            self.logger.info("{0} : no datas found for ticker : '{1}'".format(self.Name, storage_ticker))
            return None
        except Exception as e:
            self.logger.error("{0} : error while trying to get ticker : '{1}' -> {2}".format(self.Name, storage_ticker, str(e)))
            return None

    #-----------------------------------------------------------------------------------------------
    def delete_dataframe(self, ticker: str, timeframe: str, data_type: str,
                         asset_type: str, strategy_id: Optional[str] = None) -> bool:
        """Delete specific data type for ticker with timeframe and strategy context"""
        # Validate asset type
        if not self._validate_asset_type(asset_type):
            return False
            
        library_name = self._build_library_name(ticker=ticker, timeframe=timeframe, asset_type=asset_type)
        storage_ticker = self._build_ticker_name(ticker=ticker, timeframe=timeframe, 
                                         asset_type=asset_type, data_type=data_type, 
                                         strategy_id=strategy_id)
        
        try:
            if library_name in self.arctic.list_libraries():
                library = self.arctic.get_library(library_name)
                if library.has_symbol(storage_ticker):
                    library.delete(symbol=storage_ticker)
                    self.logger.info("{0} : datas have been deleted for ticker : '{1}'".format(self.Name, storage_ticker))
                    return True
            self.logger.info("{0} : no datas found for ticker : '{1}'".format(self.Name, storage_ticker))
            return False
        except Exception as e:
            self.logger.error("{0} : error while trying to delete datas for ticker : '{1}' -> {2}".format(self.Name, storage_ticker, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    # Query/getter methods
    def list_libraries(self, pattern: Optional[str] = None) -> List[str]:
        """List all libraries, optionally filtered by pattern"""
        libraries = self.arctic.list_libraries()
        if pattern:
            libraries = [lib for lib in libraries if pattern in lib]
        return libraries

    #-----------------------------------------------------------------------------------------------
    # Internal methods at bottom in usage order
    def _validate_asset_type(self, asset_type: str) -> bool:
        """Validate asset type against allowed values"""
        if asset_type.lower() not in self.VALID_ASSET_TYPES:
            self.logger.error("{0} : invalid asset type '{1}'. Valid types: {2}".format(
                self.Name, asset_type, self.VALID_ASSET_TYPES))
            return False
        return True

    #-----------------------------------------------------------------------------------------------
    def _build_library_name(self, ticker: str, timeframe: str, asset_type: str) -> str:
        """Build library name with hierarchy: assetType_ticker_timeframe"""
        parts = [ticker, timeframe, asset_type]
        return "_".join(parts)

    #-----------------------------------------------------------------------------------------------
    def _build_ticker_name(self, ticker: str, timeframe: str, 
                           asset_type: str, data_type: str, 
                           strategy_id: Optional[str] = None) -> str:
        """Build ticker name for storage within library"""
        parts = [ticker, timeframe, asset_type, data_type]
        if strategy_id:
            parts.append(strategy_id)
        return "_".join(parts)

#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser

    parser = argparseArgumentParser()
    parser.add_argument("--name", default="ArcticDBStorage")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default="8000")
    parser.add_argument("--conf", default="config.json")
    parser.add_argument("--log_level", default="INFO")
    args = parser.parse_args()
    
    # CRITICAL: Handle missing dependencies properly
    try:
        from sys import path
        path.extend([".."])
        # This import will fail in standalone execution - handle gracefully
        from toReplace import get_config_logger
    except ImportError as e:
        print("CRITICAL: Could not import required modules - {0}".format(str(e)))
        print("This module is designed to be part of a larger project structure")
        exit(1)
    
    # Example usage with proper error handling
    try:
        config, logger = get_config_logger(config="toto")
        
        logger.info("{0} started".format(ArcticDBStorage.Name))
        
        arctic_connection = "lmdb://{0}".format(config.parser['BACKTEST']['ENGINE_STORAGE_URI'])
        storage = ArcticDBStorage(config=config, logger=logger, connection_string=arctic_connection)
        
        logger.info("{0} : valid asset types : {1}".format(storage.Name, storage.VALID_ASSET_TYPES))

        logger.info("{0} : available libraries : {1}".format(storage.Name, storage.list_libraries()))
        
        # Test valid asset type
        test_data = pd.DataFrame({
            'close': [100, 101, 102],
            'volume': [1000, 1100, 1200]
        }, index=pd.date_range('2024-01-01', periods=3))
        
        metadata = {'creation_date': datetime.now(timezone.utc)}
        
        # Store with valid asset type
        success = storage.store_dataframe(
            df_data=test_data,
            ticker="AAPL",
            timeframe="1d",
            data_type="ohlcv",
            asset_type="equity",
            metadata=metadata
        )
        print("Store with valid asset type: {0}".format(success))
        
        # Try invalid asset type
        success = storage.store_dataframe(
            df_data=test_data,
            ticker="AAPL",
            timeframe="1d", 
            data_type="ohlcv",
            asset_type="invalid_type",  # This should fail
            metadata=metadata
        )
        print("Store with invalid asset type: {0}".format(success))
        
        # Retrieve data
        data = storage.get_dataframe(
            ticker="AAPL",
            timeframe="1d",
            data_type="ohlcv",
            asset_type="equity"
        )
        print("Retrieved data shape: {0}".format(data.shape if data is not None else 'None'))
        
        # List libraries to see the structure
        libraries = storage.list_libraries()
        print("Libraries created: {0}".format(libraries))

    except Exception as e:
        print("CRITICAL: Main execution failed - {0}".format(str(e)))
        exit(1)