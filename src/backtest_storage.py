#!/usr/bin/env python
# coding:utf-8

from typing import Any, Dict, List, Optional
from datetime import datetime
from json import loads as jsonLoads, dumps as jsonDumps
import pandas as pd


from src.storage_engines.arcticDB_storage import ArcticDBStorage
from src.storage_engines.pickle_storage import PickleStorage
from src.storage_engines.postgres_storage import PostgresStorage




class BacktestStorage(ArcticDBStorage, PostgresStorage, PickleStorage):
    """Unified storage engine for backtesting with ArcticDB and PostgreSQL"""
    Name = "BacktestStorage"
    
    # Storage threshold configuration
    STORAGE_THRESHOLDS = {
        'MIN_SHARPE_RATIO': 0.5,
        'MIN_TRADES_COUNT': 5,
        'MIN_RETURN_PCT': -50.0,
        'MAX_DRAWDOWN_PCT': -80.0
    }
    
    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, arctic_connection_string: Optional[str] = None, name: Optional[str] = None):
        """Initialize backtest storage engine with database connections"""
        self.config = config
        self.logger = logger
        if name is not None: 
            self.Name = name
        
        # Always initialize ArcticDBStorage to ensure self.arctic attribute exists
        # In current design, arctic_connection_string is used for both ArcticDB (as URI)
        # and PickleStorage (as fs_path).
        ArcticDBStorage.__init__(self, config=config, logger=logger, connection_string=arctic_connection_string or "", name=name)
        
        # On Darwin (macOS), PickleStorage is the preferred backend for file-based data
        # because ArcticDB (LMDB) can be unstable or have package issues.
        from os import name as osName
        import sys
        
        self.use_pickle = (sys.platform == "darwin" or self.arctic is None)
        
        if self.use_pickle:
            self.logger.info("{0} : using PickleStorage as file-backend".format(self.Name))
            fs_path = arctic_connection_string if arctic_connection_string else "./backtest_store"
            PickleStorage.__init__(self, config=config, logger=logger, fs_path=fs_path, name=name)

        PostgresStorage.__init__(self, config=config, logger=logger, name=name)
        
        # Connect to PostgreSQL
        # FIXME: use config object...
        host = "127.0.0.1"
        port = 5432 
        database = "maindb" 
        username = "dbuser" 
        password = "password"  # Fixed variable reference

        if not self.connect(host=host, port=port, database=database, username=username, password=password):
            self.logger.warning("{0} : failed to connect to PostgreSQL database. SQL features will be disabled.".format(self.Name))
            self.use_sql = False
        else:
            self.use_sql = True
            # create backtest tables if not exists 
            if not self.create_backtest_tables():
                self.logger.error("{0} : failed to create backtest tables".format(self.Name))

    
    #-----------------------------------------------------------------------------------------------
    def create_backtest_tables(self) -> bool:
        """Create backtest results table with comprehensive JSON schema"""
        backtest_table_schema = {
            "fields": {
                "backtest_id": {"type": "string", "required": True, "max_length": 100, "primary_key": True},
                "strategy_name": {"type": "string", "required": True, "max_length": 100},
                "strategy_description": {"type": "text", "required": False},
                "strategy_class_path": {"type": "string", "required": True, "max_length": 500},
                "ticker": {"type": "string", "required": True, "max_length": 50},
                "timeframe": {"type": "string", "required": True, "max_length": 20},
                "parameters": {"type": "json", "required": True},
                
                # Basic metrics
                "sharpe_ratio": {"type": "decimal", "precision": 10, "scale": 4},
                "total_return": {"type": "decimal", "precision": 10, "scale": 4},
                "max_drawdown": {"type": "decimal", "precision": 10, "scale": 4},
                "win_rate": {"type": "decimal", "precision": 10, "scale": 4},
                "profit_factor": {"type": "decimal", "precision": 10, "scale": 4},
                "total_trades": {"type": "integer"},
                
                # Return metrics
                "return_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "return_ann_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "buy_hold_return_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "alpha_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "beta": {"type": "decimal", "precision": 10, "scale": 4},
                
                # Date ranges
                "start_date": {"type": "date"},
                "end_date": {"type": "date"},
                
                # Time periods and duration
                "start": {"type": "timestamp"},
                "end": {"type": "timestamp"},
                "duration": {"type": "string", "max_length": 50},
                
                # Equity metrics
                "exposure_time_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "equity_final": {"type": "decimal", "precision": 15, "scale": 4},
                "equity_peak": {"type": "decimal", "precision": 15, "scale": 4},
                
                # Risk metrics
                "volatility_ann_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "sortino_ratio": {"type": "decimal", "precision": 10, "scale": 4},
                "calmar_ratio": {"type": "decimal", "precision": 10, "scale": 4},
                
                # Drawdown metrics
                "avg_drawdown_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "max_drawdown_duration": {"type": "string", "max_length": 50},
                "avg_drawdown_duration": {"type": "string", "max_length": 50},
                
                # Trade performance
                "best_trade_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "worst_trade_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "avg_trade_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "max_trade_duration": {"type": "string", "max_length": 50},
                "avg_trade_duration": {"type": "string", "max_length": 50},
                "expectancy_pct": {"type": "decimal", "precision": 10, "scale": 4},
                "sqn": {"type": "decimal", "precision": 10, "scale": 4},
                
                # File storage references
                "dataframe_path": {"type": "string", "max_length": 500},
                "strategy_object_path": {"type": "string", "max_length": 500},
                "equity_curve_path": {"type": "string", "max_length": 500},
                "trades_path": {"type": "string", "max_length": 500},
                "fallback_path": {"type": "string", "max_length": 500},
                
                "created_at": {"type": "timestamp", "default": "CURRENT_TIMESTAMP"}
            },
            "indexes": {
                "idx_backtest_id": "backtest_id",
                "idx_backtest_strategy": "strategy_name",
                "idx_backtest_ticker": "ticker", 
                "idx_backtest_sharpe": "sharpe_ratio",
                "idx_backtest_timeframe": "timeframe",
                "idx_backtest_created": "created_at",
                "idx_backtest_return": "return_pct",
                "idx_backtest_trades": "total_trades",
                "idx_backtest_composite": ["strategy_name", "ticker", "timeframe"],
                "idx_backtest_performance": ["sharpe_ratio", "return_pct", "max_drawdown"]
            }
        }
        
        # Use parent class method to create table
        success = self.create_new_table(
            table_name="backtest_results",
            schema=backtest_table_schema,
            postgres_schema="public"
        )
        
        if not success:
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)
        
        return success

    #-----------------------------------------------------------------------------------------------
    # Overriding storage methods to handle backend routing (ArcticDB vs Pickle)
    def store_dataframe(self, ticker: str, df_data: pd.DataFrame, timeframe: str, 
                        data_type: str, asset_type: str, metadata: Dict[str, Any], 
                        strategy_id: Optional[str] = None) -> bool:
        """Route storage to preferred backend"""
        if self.use_pickle:
            return PickleStorage.store_dataframe(self, df_data=df_data, ticker=ticker, timeframe=timeframe, 
                                               data_type=data_type, asset_type=asset_type, metadata=metadata,
                                               strategy_id=strategy_id)
        else:
            return ArcticDBStorage.store_dataframe(self, df_data=df_data, ticker=ticker, timeframe=timeframe, 
                                                 data_type=data_type, asset_type=asset_type, metadata=metadata,
                                                 strategy_id=strategy_id)

    def get_dataframe(self, ticker: str, timeframe: str, data_type: str,
                      asset_type: str, strategy_id: Optional[str] = None) -> Optional[pd.DataFrame]:
        """Route retrieval to preferred backend"""
        if self.use_pickle:
            return PickleStorage.get_dataframe(self, ticker=ticker, timeframe=timeframe, 
                                             data_type=data_type, asset_type=asset_type, 
                                             strategy_id=strategy_id)
        else:
            return ArcticDBStorage.get_dataframe(self, ticker=ticker, timeframe=timeframe, 
                                               data_type=data_type, asset_type=asset_type, 
                                               strategy_id=strategy_id)

    def delete_dataframe(self, ticker: str, timeframe: str, data_type: str,
                         asset_type: str, strategy_id: Optional[str] = None) -> bool:
        """Route deletion to preferred backend"""
        if self.use_pickle:
            return PickleStorage.delete_dataframe(self, ticker=ticker, timeframe=timeframe, 
                                                data_type=data_type, asset_type=asset_type, 
                                                strategy_id=strategy_id)
        else:
            return ArcticDBStorage.delete_dataframe(self, ticker=ticker, timeframe=timeframe, 
                                                  data_type=data_type, asset_type=asset_type, 
                                                  strategy_id=strategy_id)

    #-----------------------------------------------------------------------------------------------
    def store_backtest(self, backtest_id: str, result: Any, asset_type: str, keep_dataframe: bool = True) -> bool:
        """Store backtest result from backtesting.py bt.run()"""
        try:
            # Validate required backtest_id
            if not backtest_id:
                self.logger.error("{0} : backtest_id is required".format(self.Name))
                return False
            
            # Extract strategy description from result object
            strategy_description = getattr(result, 'strategy_description', '')
            
            # Determine if we should store the full dataframe
            should_store = self._should_store_backtest(result=result) if keep_dataframe else False
            
            # Extract metrics from backtesting.py result
            metrics = self._extract_backtesting_metrics(result=result)
            
            # Prepare metadata for ArcticDB
            metadata = {
                'backtest_id': backtest_id,
                'creation_date': datetime.utcnow().isoformat(),
                'strategy_params': getattr(result, 'strategy_params', {}),
                'summary_metrics': metrics,
                'strategy_name': getattr(result, 'strategy_name', 'unknown'),
                'strategy_description': strategy_description,
                'ticker': getattr(result, 'ticker', 'unknown'),
                'timeframe': getattr(result, 'timeframe', '1d'),
                'asset_type': asset_type,
            }
            
            # Store full backtest data in ArcticDB if requested
            arctic_success = True
            dataframe_path = None
            equity_curve_path = None
            trades_path = None
            strategy_object_path = None
            
            if should_store:
                # Store individual components with separate paths
                dataframe_path = f"backtests/{backtest_id}/full_data"
                equity_curve_path = f"backtests/{backtest_id}/equity_curve"
                trades_path = f"backtests/{backtest_id}/trades"
                strategy_object_path = f"backtests/{backtest_id}/strategy"
                
                # Store equity curve
                if hasattr(result, '_equity_curve') and result._equity_curve is not None:
                    equity_success = self.store_dataframe(
                        ticker=equity_curve_path,
                        df_data=result._equity_curve,
                        timeframe="backtest",
                        data_type="equity_curve",
                        metadata=metadata,
                        strategy_id=backtest_id,
                        asset_type=asset_type
                    )
                    if not equity_success:
                        self.logger.warning("{0} : failed to store equity curve for {1}".format(self.Name, backtest_id))
                        arctic_success = False
                
                # Store trades
                if hasattr(result, '_trades') and result._trades is not None:
                    trades_df = self._trades_to_dataframe(trades=result._trades)
                    trades_success = self.store_dataframe(
                        ticker=trades_path,
                        df_data=trades_df,
                        timeframe="backtest",
                        data_type="trades",
                        metadata=metadata,
                        strategy_id=backtest_id,
                        asset_type=asset_type
                    )
                    if not trades_success:
                        self.logger.warning("{0} : failed to store trades for {1}".format(self.Name, backtest_id))
                        arctic_success = False
                
                # Store strategy parameters and state (serialized)
                if hasattr(result, '_strategy'):
                    strategy_data = self._serialize_strategy(strategy=result._strategy)
                    strategy_df = pd.DataFrame([{'strategy_data': jsonDumps(strategy_data)}])
                    strategy_success = self.store_dataframe(
                        ticker=strategy_object_path,
                        df_data=strategy_df,
                        timeframe="backtest",
                        data_type="strategy",
                        metadata=metadata,
                        strategy_id=backtest_id,
                        asset_type=asset_type
                    )
                    if not strategy_success:
                        self.logger.warning("{0} : failed to store strategy for {1}".format(self.Name, backtest_id))
                        arctic_success = False
            
            # Prepare database record for PostgreSQL with ALL return metrics
            db_record = {
                'backtest_id': backtest_id,
                'strategy_name': metadata['strategy_name'],
                'strategy_description': metadata['strategy_description'],
                'strategy_class_path': getattr(result, 'strategy_class_path', 'unknown'),
                'ticker': metadata['ticker'],
                'timeframe': metadata['timeframe'],
                'parameters': metadata['strategy_params'],
                
                # Core metrics - using actual backtesting.py metric names
                'sharpe_ratio': float(metrics.get('Sharpe Ratio', 0)),
                'total_return': float(metrics.get('Return [%]', 0)),
                'max_drawdown': float(metrics.get('Max. Drawdown [%]', 0)),
                'win_rate': float(metrics.get('Win Rate [%]', 0)),
                'profit_factor': float(metrics.get('Profit Factor', 0)),
                'total_trades': int(metrics.get('# Trades', 0)),
                
                # Return metrics
                'return_pct': float(metrics.get('Return [%]', 0)),
                'return_ann_pct': float(metrics.get('Return (Ann.) [%]', 0)),
                'buy_hold_return_pct': float(metrics.get('Buy & Hold Return [%]', 0)),
                
                # Additional metrics
                'start_date': self._parse_date(date_str=metrics.get('Start')),
                'end_date': self._parse_date(date_str=metrics.get('End')),
                'duration': metrics.get('Duration'),
                'exposure_time_pct': float(metrics.get('Exposure Time [%]', 0)),
                'equity_final': float(metrics.get('Equity Final [$]', 0)),
                'equity_peak': float(metrics.get('Equity Peak [$]', 0)),
                
                # Risk metrics
                'volatility_ann_pct': float(metrics.get('Volatility (Ann.) [%]', 0)),
                'sortino_ratio': float(metrics.get('Sortino Ratio', 0)),
                'calmar_ratio': float(metrics.get('Calmar Ratio', 0)),
                
                # Drawdown metrics
                'avg_drawdown_pct': float(metrics.get('Avg. Drawdown [%]', 0)),
                'max_drawdown_duration': metrics.get('Max. Drawdown Duration'),
                'avg_drawdown_duration': metrics.get('Avg. Drawdown Duration'),
                
                # Trade performance
                'best_trade_pct': float(metrics.get('Best Trade [%]', 0)),
                'worst_trade_pct': float(metrics.get('Worst Trade [%]', 0)),
                'avg_trade_pct': float(metrics.get('Avg. Trade [%]', 0)),
                'max_trade_duration': metrics.get('Max. Trade Duration'),
                'avg_trade_duration': metrics.get('Avg. Trade Duration'),
                'expectancy_pct': float(metrics.get('Expectancy [%]', 0)),
                'sqn': float(metrics.get('SQN', 0)),
                
                # Storage references (only set if ArcticDB storage was successful)
                'dataframe_path': dataframe_path if arctic_success else None,
                'equity_curve_path': equity_curve_path if arctic_success else None,
                'trades_path': trades_path if arctic_success else None,
                'strategy_object_path': strategy_object_path if arctic_success else None,
            }
            
            # Store in PostgreSQL database
            created_id = self.create(table_name="backtest_results", data=db_record)
            
            if created_id:
                self.logger.info("{0} : stored backtest {1} in database".format(self.Name, backtest_id))
                return True
            else:
                self.logger.error("{0} : failed to store backtest {1} in database".format(self.Name, backtest_id))
                # Fallback: pickle the results
                return self._store_backtest_fallback(
                    result=result, 
                    backtest_id=backtest_id, 
                    metadata=metadata
                )
                
        except Exception as e:
            self.logger.error("{0} : error storing backtest - {1}".format(self.Name, str(e)))
            # Fallback: pickle the results
            return self._store_backtest_fallback(
                result=result, 
                backtest_id=backtest_id, 
                metadata={'strategy_description': strategy_description, 'error': str(e)}
            )

    #-----------------------------------------------------------------------------------------------
    def get_backtest(self, backtest_id: str) -> Optional[Dict]:
        """Retrieve complete backtest result - only returns properly stored dataframes"""
        try:
            # Get from database first
            record = self.read(
                table_name="backtest_results", 
                record_id=backtest_id, 
                id_field="backtest_id"
            )
            if not record:
                self.logger.error("{0} : backtest '{1}' not found in database".format(self.Name, backtest_id))
                return None
            
            # Only reconstruct if we have properly stored components
            if any([record.get('equity_curve_path'), record.get('trades_path'), record.get('strategy_object_path')]):
                reconstructed = self._reconstruct_backtest_result(record=record)
                return reconstructed
            else:
                # Return basic record without reconstructed components
                self.logger.info("{0} : backtest {1} has no stored dataframes, returning basic record".format(self.Name, backtest_id))
                return record
            
        except Exception as e:
            self.logger.error("{0} : error getting backtest {1} - {2}".format(self.Name, backtest_id, str(e)))
            return None

    #-----------------------------------------------------------------------------------------------
    def get_backtest_fallback(self, backtest_id: str) -> Optional[Dict]:
        """Retrieve backtest from fallback storage (separate method for explicit fallback access)"""
        try:
            from os.path import join as osPathJoin, exists as osPathExists
            fallback_dir = osPathJoin(self.config.FS_TEMP, "backtests_fallback")
            fallback_path = osPathJoin(fallback_dir, f"{backtest_id}.pkl")
            
            if osPathExists(fallback_path):
                from pickle import load as pickleLoad
                with open(fallback_path, 'rb') as f:
                    fallback_data = pickleLoad(f)
                
                self.logger.info("{0} : loaded backtest {1} from fallback storage".format(self.Name, backtest_id))
                return fallback_data
            else:
                self.logger.warning("{0} : fallback not found for {1}".format(self.Name, backtest_id))
                return None
                
        except Exception as e:
            self.logger.error("{0} : error loading fallback for {1} - {2}".format(self.Name, backtest_id, str(e)))
            return None

    #-----------------------------------------------------------------------------------------------
    def get_backtest_components(self, backtest_id: str) -> Dict[str, Any]:
        """Get individual backtest components separately - only returns properly stored components"""
        components = {'metadata': {}}
        
        try:
            # Get database record
            record = self.read(
                table_name="backtest_results", 
                record_id=backtest_id, 
                id_field="backtest_id"
            )
            if not record:
                return components
            
            components['metadata'] = record
            
            # Only get components that were successfully stored
            if record.get('equity_curve_path'):
                equity_data = self.get_dataframe(
                    ticker=record['equity_curve_path'],
                    timeframe="backtest",
                    data_type="equity_curve"
                )
                if equity_data is not None:
                    components['equity_curve'] = equity_data
            
            # Get trades
            if record.get('trades_path'):
                trades_data = self.get_dataframe(
                    ticker=record['trades_path'],
                    timeframe="backtest",
                    data_type="trades"
                )
                if trades_data is not None:
                    components['trades'] = self._dataframe_to_trades(trades_df=trades_data)
            
            # Get strategy
            if record.get('strategy_object_path'):
                strategy_data = self.get_dataframe(
                    ticker=record['strategy_object_path'],
                    timeframe="backtest",
                    data_type="strategy"
                )
                if strategy_data is not None and not strategy_data.empty:
                    strategy_json = strategy_data.iloc[0]['strategy_data']
                    components['strategy_params'] = jsonLoads(strategy_json)
            
        except Exception as e:
            self.logger.error("{0} : error getting components for {1} - {2}".format(self.Name, backtest_id, str(e)))
        
        return components

    #-----------------------------------------------------------------------------------------------
    def get_top_strategies(self, min_sharpe: float = 1.0, min_trades: int = 10, 
                          limit: int = 100) -> List[Dict]:
        """Find best strategies using database queries"""
        
        return self.query_select(
            table_name="backtest_results",
            fields=["backtest_id", "strategy_name", "strategy_description", "ticker", "timeframe", "sharpe_ratio", 
                   "total_return", "max_drawdown", "win_rate", "total_trades", "parameters"],
            filters={
                "sharpe_ratio": ["gte", min_sharpe],
                "total_trades": ["gte", min_trades]
            },
            order_by="sharpe_ratio DESC",
            limit=limit
        )

    #-----------------------------------------------------------------------------------------------
    def compare_strategies(self, strategy_a: str, strategy_b: str) -> Dict:
        """Compare two strategies using database aggregation"""
        sql = """
            SELECT 
                strategy_name,
                COUNT(*) as total_backtests,
                AVG(sharpe_ratio) as avg_sharpe,
                AVG(total_return) as avg_return,
                AVG(return_pct) as avg_return_pct,
                AVG(win_rate) as avg_win_rate,
                AVG(max_drawdown) as avg_drawdown,
                AVG(profit_factor) as avg_profit_factor
            FROM backtest_results 
            WHERE strategy_name IN (%s, %s)
            GROUP BY strategy_name
        """
        
        results = self.query_execute(sql=sql, params=(strategy_a, strategy_b))
        return {item['strategy_name']: item for item in results}

    #-----------------------------------------------------------------------------------------------
    def find_best_parameters(self, strategy_name: str, ticker: str) -> List[Dict]:
        """Find optimal parameters for a strategy using database"""
        return self.query_select(
            table_name="backtest_results",
            fields=["backtest_id", "parameters", "sharpe_ratio", "total_return", "return_pct", "win_rate"],
            filters={
                "strategy_name": strategy_name,
                "ticker": ticker
            },
            order_by="sharpe_ratio DESC",
            limit=20
        )

    #-----------------------------------------------------------------------------------------------
    # Internal methods at bottom in usage order
    def _should_store_backtest(self, result: Any) -> bool:
        """Decide whether to store the full backtest dataframe based on configurable thresholds"""
        try:
            metrics = self._extract_backtesting_metrics(result=result)
            
            sharpe = metrics.get('Sharpe Ratio', 0)
            trades = metrics.get('# Trades', 0)
            returns = metrics.get('Return [%]', 0)
            max_drawdown = metrics.get('Max. Drawdown [%]', 0)
            
            criteria = [
                sharpe >= self.STORAGE_THRESHOLDS['MIN_SHARPE_RATIO'],
                trades >= self.STORAGE_THRESHOLDS['MIN_TRADES_COUNT'],
                returns >= self.STORAGE_THRESHOLDS['MIN_RETURN_PCT'],
                max_drawdown >= self.STORAGE_THRESHOLDS['MAX_DRAWDOWN_PCT'],
                returns != 0,  # Actually traded
            ]
            
            store_decision = all(criteria)
            
            if store_decision:
                self.logger.info("{0} : storing backtest - Sharpe: {1:.2f}, Trades: {2}, Return: {3:.2f}%".format(
                    self.Name, sharpe, trades, returns))
            else:
                self.logger.info("{0} : skipping dataframe storage - Sharpe: {1:.2f}, Trades: {2}, Return: {3:.2f}%".format(
                    self.Name, sharpe, trades, returns))
            
            return store_decision
            
        except Exception as e:
            self.logger.warning("{0} : error in storage decision - {1}".format(self.Name, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    def _extract_backtesting_metrics(self, result: Any) -> Dict[str, Any]:
        """Extract metrics from backtesting.py result object using proper _stats access"""
        metrics = {}
        
        try:
            # backtesting.py stores metrics in _stats dictionary
            if hasattr(result, '_stats'):
                stats = result._stats
                
                # Map backtesting.py metric names to our database field names
                metric_mapping = {
                    'Start': 'Start',
                    'End': 'End', 
                    'Duration': 'Duration',
                    'Exposure Time [%]': 'Exposure Time [%]',
                    'Equity Final [$]': 'Equity Final [$]',
                    'Equity Peak [$]': 'Equity Peak [$]',
                    'Return [%]': 'Return [%]',
                    'Buy & Hold Return [%]': 'Buy & Hold Return [%]',
                    'Return (Ann.) [%]': 'Return (Ann.) [%]',
                    'Volatility (Ann.) [%]': 'Volatility (Ann.) [%]',
                    'Sharpe Ratio': 'Sharpe Ratio',
                    'Sortino Ratio': 'Sortino Ratio',
                    'Calmar Ratio': 'Calmar Ratio',
                    'Max. Drawdown [%]': 'Max. Drawdown [%]',
                    'Avg. Drawdown [%]': 'Avg. Drawdown [%]',
                    'Max. Drawdown Duration': 'Max. Drawdown Duration',
                    'Avg. Drawdown Duration': 'Avg. Drawdown Duration',
                    '# Trades': '# Trades',
                    'Win Rate [%]': 'Win Rate [%]',
                    'Best Trade [%]': 'Best Trade [%]',
                    'Worst Trade [%]': 'Worst Trade [%]',
                    'Avg. Trade [%]': 'Avg. Trade [%]',
                    'Max. Trade Duration': 'Max. Trade Duration',
                    'Avg. Trade Duration': 'Avg. Trade Duration',
                    'Profit Factor': 'Profit Factor',
                    'Expectancy [%]': 'Expectancy [%]',
                    'SQN': 'SQN'
                }
                
                for key, stats_key in metric_mapping.items():
                    try:
                        metrics[key] = stats.get(stats_key)
                    except (KeyError, TypeError):
                        metrics[key] = None
            
            # Also check for direct attributes as fallback
            elif hasattr(result, '__getitem__'):
                # Fallback to dictionary access if _stats not available
                for key in ['Sharpe Ratio', 'Return [%]', 'Max. Drawdown [%]', '# Trades']:
                    try:
                        metrics[key] = result[key]
                    except (KeyError, TypeError):
                        metrics[key] = None
                        
        except Exception as e:
            self.logger.error("{0} : error extracting backtesting metrics - {1}".format(self.Name, str(e)))
        
        return metrics

    #-----------------------------------------------------------------------------------------------
    def _parse_date(self, date_str: Optional[str]) -> Optional[str]:
        """Parse date string from backtesting.py format to database format"""
        if not date_str:
            return None
        
        try:
            # backtesting.py date format: 'YYYY-MM-DD HH:MM:SS'
            if ' ' in date_str:
                return date_str.split(' ')[0]  # Return just the date part
            return date_str
        except:
            return None

    #-----------------------------------------------------------------------------------------------
    def _trades_to_dataframe(self, trades: Any) -> pd.DataFrame:
        """Convert backtesting.py trades to DataFrame"""
        trades_data = []
        
        if hasattr(trades, '__iter__'):
            for trade in trades:
                trade_dict = {
                    'entry_time': getattr(trade, 'entry_time', None),
                    'exit_time': getattr(trade, 'exit_time', None),
                    'entry_price': float(getattr(trade, 'entry_price', 0)),
                    'exit_price': float(getattr(trade, 'exit_price', 0)),
                    'size': float(getattr(trade, 'size', 0)),
                    'pl': float(getattr(trade, 'pl', 0)),
                    'pl_pct': float(getattr(trade, 'pl_pct', 0)),
                    'direction': getattr(trade, 'direction', None)
                }
                trades_data.append(trade_dict)
        
        return pd.DataFrame(trades_data)

    #-----------------------------------------------------------------------------------------------
    def _dataframe_to_trades(self, trades_df: pd.DataFrame) -> List[Dict]:
        """Convert DataFrame back to trades format"""
        return trades_df.to_dict('records')

    #-----------------------------------------------------------------------------------------------
    def _serialize_strategy(self, strategy: Any) -> Dict:
        """Serialize strategy parameters and state"""
        serialized = {}
        
        try:
            # Get all non-callable attributes that aren't private
            for attr in dir(strategy):
                if not attr.startswith('_') and not callable(getattr(strategy, attr)):
                    try:
                        value = getattr(strategy, attr)
                        # Basic serialization for common types
                        if isinstance(value, (str, int, float, bool, type(None))):
                            serialized[attr] = value
                        elif isinstance(value, (list, tuple, dict)):
                            serialized[attr] = value
                    except:
                        continue
        except:
            pass
        
        return serialized

    #-----------------------------------------------------------------------------------------------
    def _reconstruct_backtest_result(self, record: Dict) -> Dict:
        """Reconstruct complete backtest result from stored components"""
        reconstructed = record.copy()
        
        # Get all components
        components = self.get_backtest_components(backtest_id=record['backtest_id'])
        
        # Merge components into reconstructed result
        for key, value in components.items():
            if key != 'metadata':  # Already have the base record
                reconstructed[key] = value
        
        return reconstructed

    #-----------------------------------------------------------------------------------------------
    def _store_backtest_fallback(self, result: Any, backtest_id: str, metadata: Dict) -> bool:
        """Store backtest results in fallback pickle file when database storage fails"""
        try:
            from os import makedirs as osMakedirs
            from os.path import join as osPathJoin
            # Create fallback directory
            fallback_dir = osPathJoin(self.config.FS_TEMP, "backtests_fallback")
            osMakedirs(fallback_dir, exist_ok=True)
            
            # Create comprehensive fallback data
            fallback_data = {
                'backtest_id': backtest_id,
                'result': result,
                'metadata': metadata,
                'storage_timestamp': datetime.utcnow().isoformat(),
                'storage_error': True
            }
            
            # Save as pickle file
            fallback_path = osPathJoin(fallback_dir, f"{backtest_id}.pkl")
            from pickle import dump as pickleDump
            with open(fallback_path, 'wb') as f:
                pickleDump(fallback_data, f)
            
            # Try to store fallback path in database if possible
            try:
                self.update(
                    table_name="backtest_results", 
                    record_id=backtest_id, 
                    data={'fallback_path': fallback_path},
                    id_field="backtest_id"
                )
            except:
                pass  # Ignore database errors in fallback mode
            
            self.logger.warning("{0} : stored backtest {1} in fallback location: {2}".format(
                self.Name, backtest_id, fallback_path))
            return True
            
        except Exception as e:
            self.logger.critical("{0} : CRITICAL - failed to store backtest {1} in fallback - {2}".format(
                self.Name, backtest_id, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    def cleanup_old_dataframes(self, keep_top_n: int = 1000):
        """Remove dataframe files for older/weaker backtests"""
        try:
            # Get all backtests with dataframes, sorted by performance
            results = self.query_select(
                table_name="backtest_results",
                fields=["backtest_id", "dataframe_path", "equity_curve_path", "trades_path", "strategy_object_path", "sharpe_ratio"],
                order_by="sharpe_ratio DESC"
            )
            
            # Keep only top N, delete the rest
            for result in results[keep_top_n:]:
                paths_to_clear = {}
                
                # Collect all paths to clear
                for path_type in ['dataframe_path', 'equity_curve_path', 'trades_path', 'strategy_object_path']:
                    if result.get(path_type):
                        paths_to_clear[path_type] = result[path_type]
                
                # Delete from ArcticDB
                all_deleted = True
                for path_type, path_value in paths_to_clear.items():
                    delete_success = self.delete_dataframe(
                        ticker=path_value,
                        timeframe="backtest",
                        data_type=path_type.replace('_path', '')
                    )
                    if not delete_success:
                        all_deleted = False
                
                if all_deleted and paths_to_clear:
                    # Update database to show data was removed
                    update_data = {path_type: None for path_type in paths_to_clear.keys()}
                    self.update(
                        table_name="backtest_results",
                        record_id=result['backtest_id'],
                        data=update_data,
                        id_field="backtest_id"
                    )
                    self.logger.info("{0} : cleaned up data for {1}".format(self.Name, result['backtest_id']))
                        
        except Exception as e:
            self.logger.error("{0} : error cleaning up dataframes - {1}".format(self.Name, str(e)))


#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser
    
    parser = argparseArgumentParser()
    parser.add_argument("--name", default="BacktestStorage")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default="5432")
    parser.add_argument("--database", default="maindb")
    parser.add_argument("--username", default="dbuser")
    parser.add_argument("--password", default="dbuser")
    parser.add_argument("--conf", default="config.json")
    parser.add_argument("--log_level", default="INFO")
    args = parser.parse_args()

    # Your relative import and logger setup
    from sys import path;path.extend("..")
    from common.Helpers.helpers import init_logger

    import os
    config_path = os.getenv("BACKTEST_CONFIG_PATH", "config/backtest.cfg")
    config, logger = init_logger(config_path=config_path)
    
    # Example usage
    print("{0} started".format(BacktestStorage.Name))