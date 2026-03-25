#!/usr/bin/env python
# coding:utf-8

from backtesting import Backtest



class BacktestEngine:
    """
    Simple, flexible backtesting engine
    """
    Name = "BackTest"

    #-----------------------------------------------------------------------------------------------
    def __init__(self, config, logger, data_loader, name=None):
        self.config = config
        self.logger = logger
        if name is not None: self.Name = name
        self.data_loader = data_loader 
        self.broker_config = None

    #-----------------------------------------------------------------------------------------------    
    def run_backtest(self, strategy_class, ticker, df=None, **backtest_kwargs):
        """
        Run a single backtest
        
        Args:
            strategy_class: Your Strategy class
            ticker: Stock ticker
            **backtest_kwargs: cash, commission, etc.
        """
        # Get data if not provided
        if df is None:
            df = self.data_loader.get_data(ticker)
        if df is None:
            self.logger.error("{0} : unable to get OHLCV datas for ticker '{1}', backtest cancelled...".format(self.Name, ticker))
            exit(1)
        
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
        bt = Backtest(df, strategy_class, **self.broker_config)
        stats = bt.run()
        
        self._log_results(stats, strategy_class.__name__)
        return stats, bt
    
    #-----------------------------------------------------------------------------------------------
    def _log_results(self, stats, strategy_name):
        """Log key performance metrics"""
        self.logger.info(f"""
==================================================
STRATEGY: {strategy_name}
==================================================
Total Return: {stats.get('Return [%]', 'N/A'):.2f}%
Sharpe Ratio: {stats.get('Sharpe Ratio', 'N/A'):.2f}
Max Drawdown: {stats.get('Max. Drawdown [%]', 'N/A'):.2f}%
Win Rate: {stats.get('Win Rate [%]', 'N/A'):.2f}%
Total Trades: {stats.get('# Trades', 'N/A')}
"""
)
    
    #def optimize_strategy(self, strategy_class, ticker, param_grid, **backtest_kwargs):
    #    """
    #    Simple parameter optimization
    #    
    #    Args:
    #        strategy_class: Strategy class to optimize
    #        ticker: Stock ticker
    #        param_grid: Dict of parameter ranges
    #        **backtest_kwargs: Additional backtest parameters
    #    """
#
    #    data = self.data_loader.get_OHLCV_data(ticker)
    #    if backtest_kwargs:
    #        self.broker_config.update(backtest_kwargs)
    #    
    #    bt = Backtest(data, strategy_class, **self.broker_config)
    #    
    #    # Run optimization
    #    opt_stats = bt.optimize(**param_grid)
    #    
    #    self.logger.info(f"Optimization completed for {strategy_class.__name__}")
    #    return opt_stats, bt
   #
 
    


