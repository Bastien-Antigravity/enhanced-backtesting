#!/usr/bin/env python
# coding:utf-8
"""
ESSENTIAL PROCESS:
    High-fidelity backtesting execution engine. Orchestrates the simulation 
    of trading strategies against historical price data.

DATA FLOW:
    1. Receives strategy class and data (Single TF or MTF Bundle).
    2. Configures the broker (cash, commission, slippage).
    3. Executes the simulation via the backtesting.py core.
    4. Aggregates and logs performance metrics (Sharpe, Returns, Drawdown).

KEY PARAMETERS:
    - CASH: Starting capital.
    - COMISSION: Transaction cost percentage.
    - EXCLUSIVE_ORDERS: If true, only one order can be open at a time.
"""

from typing import Optional, Dict, Any, Type, Tuple, List
from backtesting import Backtest, Strategy
import pandas as pd

# -----------------------------------------------------------------------------------------------


class BacktestEngine:
    """
    Backtesting simulation orchestrator.
    """
    Name = "BackTest"

    # -----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, data_loader: object, name: Optional[str] = None):
        self.config = config
        self.logger = logger
        if name is not None: self.Name = name
        self.data_loader = data_loader 
        self.broker_config = None

    # -----------------------------------------------------------------------------------------------    
    def run_backtest(self, strategy_class: Type[Strategy], ticker: str, df: Optional[pd.DataFrame] = None, 
                     mtf_bundle: Optional[Dict[str, pd.DataFrame]] = None, **backtest_kwargs: Any) -> Tuple[Optional[pd.Series], Optional[Backtest]]:
        """
        Executes a single simulation run.
        """
        # Determine execution data
        if mtf_bundle:
            base_tf = self.config.parser["BACKTEST"].get("BASE_TIMEFRAME", list(mtf_bundle.keys())[0])
            execution_df = mtf_bundle[base_tf]
            self.logger.info("{0} : using MTF bundle for backtest, base={1}".format(self.Name, base_tf))
        elif df is not None:
            execution_df = df
        else:
            tf = self.config.parser["BACKTEST"].get("TIMEFRAME", "1d")
            execution_df = self.data_loader.get_data(ticker=ticker, timeframe=tf, data_type="OHLCV")

        if execution_df is None or execution_df.empty:
            self.logger.error("{0} : unable to get execution data for ticker '{1}', backtest cancelled...".format(self.Name, ticker))
            return None, None
        
        # Set broker config
        exclusive_orders_raw = str(self.config.parser["BACKTEST"]["EXCLUSIVE_ORDERS"]).lower()
        
        self.broker_config = {
            'cash': int(self.config.parser["BACKTEST"]["CASH"]),
            'commission': float(self.config.parser["BACKTEST"]["COMISSION"]),
            'exclusive_orders': exclusive_orders_raw in ['true', '1', 't', 'y', 'yes'],
        }
        if backtest_kwargs:
            self.broker_config.update(backtest_kwargs)
        
        # Run backtest
        bt = Backtest(execution_df, strategy_class, **self.broker_config)
        stats = bt.run()
        
        self._log_results(stats, strategy_class.__name__)
        return stats, bt
    
    # -----------------------------------------------------------------------------------------------
    def _log_results(self, stats: pd.Series, strategy_name: str) -> None:
        """Standardized performance logging"""
        try:
            self.logger.info("""
{0} : ==================================================
{0} : STRATEGY: {1}
{0} : ==================================================
{0} : Total Return: {2:.2f}%
{0} : Sharpe Ratio: {3:.2f}
{0} : Max Drawdown: {4:.2f}%
{0} : Win Rate: {5:.2f}%
{0} : Total Trades: {6}
""".format(
                self.Name, 
                strategy_name,
                stats.get('Return [%]', 0),
                stats.get('Sharpe Ratio', 0),
                stats.get('Max. Drawdown [%]', 0),
                stats.get('Win Rate [%]', 0),
                stats.get('# Trades', 0)
            ))
        except Exception as e:
            self.logger.warning("{0} : error logging results -> {1}".format(self.Name, str(e)))
