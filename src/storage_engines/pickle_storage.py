#!/usr/bin/env python
# coding:utf-8

from os import makedirs as osMakedirs, listdir as osListdir, remove as osRemove, walk as osWalk
from os.path import join as osPathJoin, isdir as osPathIsdir, dirname as osPathDirname, \
                    exists as osPathExists, getmtime as osPathGetmtime
from pickle import load as pickleLoad, dump as pickleDump
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone


from shutil import rmtree as shutilRmtree
import pandas as pd




class PickleStorage:
    """Pickle file storage manager for financial data pipeline with multi-timeframe and strategy support"""

    Name = "PickleStorage"
    
    # Valid asset types
    VALID_ASSET_TYPES = ['equity', 'crypto', 'forex', 'commodity', 'index', 'etf', 'future']

    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, fs_path: str, *, name: Optional[str] = None):
        self.config = config
        self.logger = logger
        if not name is None: self.Name = name

        self.base_path = fs_path
        
        # Ensure the base storage directory exists
        try:
            osMakedirs(self.base_path, exist_ok=True)
            self.logger.info("{0} : initialized with storage path: '{1}'".format(self.Name, self.base_path))
        except Exception as e:
            self.logger.critical("{0} : failed to create storage directory '{1}' -> {2}".format(
                self.Name, self.base_path, str(e)))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    # Core public methods in calling sequence
    def store_dataframe(self, df_data: pd.DataFrame, ticker: str, timeframe: str,  
                       data_type: str, asset_type: str, metadata: Dict[str, Any], *, 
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
        if not self._validate_asset_type(asset_type):
            return False
            
        if "creation_date" not in metadata:
            self.logger.error("{0} : missing 'creation_date' in metadata for ticker: '{1}', type={2}, timeframe={3}, strategy={4}, asset_type={5}".format(
                self.Name, ticker, data_type, timeframe, str(strategy_id), asset_type))
            return False

        file_path = self._get_file_path(ticker, timeframe, data_type, asset_type, str(strategy_id) if strategy_id else None)
        library_path = osPathDirname(file_path)
        
        log_context = "ticker='{0}', type={1}, timeframe={2}, strategy={3}, asset_type={4}".format(
            ticker, data_type, timeframe, strategy_id, asset_type)
        self.logger.info("{0} : storing data for {1}".format(self.Name, log_context))

        try:
            osMakedirs(library_path, exist_ok=True)
            
            # Build comprehensive storage data with metadata
            storage_data = {
                'data': df_data,
                'metadata': {
                    'ticker': ticker,
                    'timeframe': timeframe,
                    'data_type': data_type,
                    'asset_type': asset_type,
                    'timestamp': datetime.now(timezone.utc),
                    'version': 'v1',
                    **metadata
                }
            }
            
            if osPathExists(file_path):
                # Load existing data and merge
                with open(file_path, 'rb') as f:
                    existing_storage = pickleLoad(f)
                
                existing_data = existing_storage['data']
                # Combine and remove duplicates (same logic as ArcticDB)
                combined_data = pd.concat([existing_data, df_data], axis=0, ignore_index=False).sort_index()
                combined_data = combined_data[~combined_data.index.duplicated(keep='last')]
                
                storage_data['data'] = combined_data
                # Update metadata with latest info
                storage_data['metadata'].update(existing_storage['metadata'])
                storage_data['metadata']['timestamp'] = datetime.now(timezone.utc)
                
                with open(file_path, 'wb') as f:
                    pickleDump(storage_data, f)
                
                self.logger.info("{0} : data successfully updated for {1}".format(self.Name, log_context))
            else:
                with open(file_path, 'wb') as f:
                    pickleDump(storage_data, f)
                
                self.logger.info("{0} : data successfully added for {1}".format(self.Name, log_context))
            
            return True
            
        except Exception as e:
            self.logger.error("{0} : error storing data for {1} -> {2}".format(self.Name, log_context, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    def get_dataframe(self, ticker: str, timeframe: str, data_type: str,
                     asset_type: str, *, strategy_id: Optional[str] = None) -> Optional[pd.DataFrame]:
        """Retrieve specific data type for ticker with timeframe and strategy context"""
        if not self._validate_asset_type(asset_type):
            return None
            
        file_path = self._get_file_path(ticker, timeframe, data_type, asset_type, strategy_id)
        
        self.logger.info("{0} : retrieving dataframe for ticker: '{1}', type={2}, timeframe={3}, asset_type={4}, strategy={5}".format(
            self.Name, ticker, data_type, timeframe, asset_type, strategy_id))

        try:
            if not osPathExists(file_path):
                self.logger.info("{0} : no data found for file: '{1}'".format(self.Name, file_path))
                return None
            
            with open(file_path, 'rb') as f:
                storage_data = pickleLoad(f)
            
            self.logger.info("{0} : data found for ticker: '{1}'".format(self.Name, ticker))
            return storage_data['data']
            
        except Exception as e:
            self.logger.error("{0} : error retrieving data for ticker: '{1}' -> {2}".format(self.Name, ticker, str(e)))
            return None

    #-----------------------------------------------------------------------------------------------
    def delete_dataframe(self, ticker: str, timeframe: str, data_type: str,
                        asset_type: str, *, strategy_id: Optional[str] = None) -> bool:
        """Delete specific data type for ticker with timeframe and strategy context"""
        if not self._validate_asset_type(asset_type):
            return False
            
        file_path = self._get_file_path(ticker, timeframe, data_type, asset_type, strategy_id)
        library_path = osPathDirname(file_path)
        
        self.logger.info("{0} : deleting data for ticker: '{1}', type={2}, timeframe={3}, asset_type={4}, strategy={5}".format(
            self.Name, ticker, data_type, timeframe, asset_type, strategy_id))

        try:
            if osPathExists(file_path):
                osRemove(file_path)
                self.logger.info("{0} : data deleted for ticker: '{1}'".format(self.Name, ticker))
                
                # Clean up empty library directory
                if not osListdir(library_path):
                    shutilRmtree(library_path)
                    self.logger.info("{0} : removed empty library directory: '{1}'".format(self.Name, library_path))
                
                return True
            
            self.logger.info("{0} : no data found for deletion for ticker: '{1}'".format(self.Name, ticker))
            return False
            
        except Exception as e:
            self.logger.error("{0} : error deleting data for ticker: '{1}' -> {2}".format(self.Name, ticker, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    # Query/getter methods
    def list_libraries(self, *, pattern: Optional[str] = None) -> List[str]:
        """List all libraries, optionally filtered by pattern"""
        try:
            libraries = []
            for entry in osListdir(self.base_path):
                full_path = osPathJoin(self.base_path, entry)
                if osPathIsdir(full_path) and any(f.endswith(".pkl") for f in osListdir(full_path)):
                    libraries.append(entry)
            
            if pattern:
                libraries = [lib for lib in libraries if pattern in lib]
            
            return libraries
        except Exception as e:
            self.logger.error("{0} : error listing libraries: {1}".format(self.Name, str(e)))
            return []

    #-----------------------------------------------------------------------------------------------
    def get_metadata(self, ticker: str, timeframe: str, data_type: str,
                    asset_type: str, *, strategy_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Retrieve metadata for specific data type"""
        if not self._validate_asset_type(asset_type):
            return None
            
        file_path = self._get_file_path(ticker, timeframe, data_type, asset_type, strategy_id)

        try:
            if not osPathExists(file_path):
                return None
            
            with open(file_path, 'rb') as f:
                storage_data = pickleLoad(f)
            
            return storage_data['metadata']
            
        except Exception as e:
            self.logger.error("{0} : error retrieving metadata for ticker: '{1}' -> {2}".format(self.Name, ticker, str(e)))
            return None

    #-----------------------------------------------------------------------------------------------
    # Storage maintenance methods
    def cleanup_old_versions(self, *, days: int = 30) -> int:
        """Clean up files older than specified days"""
        cutoff_time = datetime.now(timezone.utc).timestamp() - (days * 24 * 60 * 60)
        cleaned_count = 0
        
        try:
            for root, dirs, files in osWalk(self.base_path):
                for file in files:
                    if file.endswith('.pkl'):
                        file_path = osPathJoin(root, file)
                        if osPathGetmtime(file_path) < cutoff_time:
                            osRemove(file_path)
                            cleaned_count += 1
                            
                # Remove empty directories
                for dir in dirs:
                    dir_path = osPathJoin(root, dir)
                    if not osListdir(dir_path):
                        shutilRmtree(dir_path)
            
            self.logger.info("{0} : cleaned up {1} old files".format(self.Name, cleaned_count))
            return cleaned_count
            
        except Exception as e:
            self.logger.error("{0} : error during cleanup -> {1}".format(self.Name, str(e)))
            return 0

    #-----------------------------------------------------------------------------------------------
    # String representation
    def __str__(self) -> str:
        return "PickleStorage{{Name: {0}, BasePath: {1}}}".format(self.Name, self.base_path)

    #-----------------------------------------------------------------------------------------------
    # Internal helper methods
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
        parts = [ticker.upper(), timeframe.lower(), asset_type.lower()]
        return "_".join(parts)

    #-----------------------------------------------------------------------------------------------
    def _build_ticker_name(self, ticker: str, timeframe: str, 
                          asset_type: str, data_type: str, 
                          strategy_id: Optional[str] = None) -> str:
        """Build ticker name for storage within library"""
        parts = [ticker.upper(), timeframe.lower(), asset_type.lower(), data_type.lower()]
        if strategy_id:
            parts.append(str(strategy_id))
        return "_".join(parts)

    #-----------------------------------------------------------------------------------------------
    def _get_file_path(self, ticker: str, timeframe: str, data_type: str,
                      asset_type: str, strategy_id: Optional[str] = None) -> str:
        """Construct the full file path for storage/retrieval"""
        library_dir = self._build_library_name(ticker, timeframe, asset_type)
        file_prefix = self._build_ticker_name(ticker, timeframe, asset_type, data_type, strategy_id)
        file_name = file_prefix + ".pkl"
        
        return osPathJoin(self.base_path, library_dir, file_name)




#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser

    parser = argparseArgumentParser()
    parser.add_argument("--name", default="PickleStorage")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default="8000")
    parser.add_argument("--conf", default="config.json")
    parser.add_argument("--log_level", default="INFO")
    args = parser.parse_args()

    # Dummy implementations for testing
    class DummyLogger:
        def info(self, msg): print("[INFO] {0}".format(msg))
        def warning(self, msg): print("[WARN] {0}".format(msg))
        def error(self, msg): print("[ERROR] {0}".format(msg))
        def critical(self, msg): print("[CRITICAL] {0}".format(msg))

    class DummyConfig:
        def __init__(self):
            self.FS_DATA = "./test_data"

    config = DummyConfig()
    logger = DummyLogger()

    # Clean up any previous test data
    test_base_path = "./test_pickle_storage"
    if osPathExists(test_base_path):
        shutilRmtree(test_base_path)

    # Example usage
    try:
        logger.info("PickleStorage test started")
        
        storage = PickleStorage(config=config, logger=logger, fs_path=test_base_path, name="TestPickleStorage")
        
        logger.info("{0} : valid asset types : {1}".format(storage.Name, storage.VALID_ASSET_TYPES))

        # List initial libraries
        libraries = storage.list_libraries()
        logger.info("{0} : initial libraries : {1}".format(storage.Name, libraries))

        # Test data
        test_data = pd.DataFrame({
            'close': [100.0, 101.0, 102.0],
            'volume': [1000, 1100, 1200]
        }, index=pd.to_datetime(['2024-01-01', '2024-01-02', '2024-01-03']))
        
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
            asset_type="invalid_type",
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
        
        # Get metadata
        meta = storage.get_metadata(
            ticker="AAPL",
            timeframe="1d", 
            data_type="ohlcv",
            asset_type="equity"
        )
        print("Retrieved metadata: {0}".format(meta))
        
        # List libraries to see the structure
        libraries = storage.list_libraries()
        print("Libraries created: {0}".format(libraries))
        
        # Test strategy-specific storage
        strategy_metadata = {
            'creation_date': datetime.now(timezone.utc),
            'strategy_params': {'param1': 'value1'},
            'summary_metrics': {'sharpe': 1.5}
        }
        
        success = storage.store_dataframe(
            df_data=test_data,
            ticker="BTCUSD",
            timeframe="1h",
            data_type="backtest_results",
            asset_type="crypto",
            metadata=strategy_metadata,
            strategy_id="momentum_v1"
        )
        print("Store strategy data: {0}".format(success))
        
        # Clean up test data
        if osPathExists(test_base_path):
            shutilRmtree(test_base_path)
        
        print("Test completed successfully")
        
    except Exception as e:
        print("CRITICAL: Test execution failed - {0}".format(str(e)))
        exit(1)