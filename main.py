#!/usr/bin/env python
# coding:utf-8


from src.config import DistributedConfig
from src.logger import Logger

from src.data_loaders.yahoo_stock_loader import YahooStockLoader
from src.calculators.TA_Lib_calculator import TALibCalculator
from src.backtest_storage import BacktestStorage
from src.backtest_engine import BacktestEngine
from src.visualizers.html_visualizer import ResultsVisualizer
from src.strategies.ema_cross import EmaCross

config = None
logger = None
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
    
    # initialize config and logger
    config = DistributedConfig(profile="test")

    logger = Logger(
        name="enhanced-backtesting",
        profile="minimal",
        config_profile="standalone"
    )

    # Initialize components

    arctic_connection_string = "lmdb://{0}".format(config.parser["BACKTEST"]["ENGINE_STORAGE_URI"])
    store_engine = BacktestStorage(config=config, logger=logger, arctic_connection_string=arctic_connection_string)
    loader = YahooStockLoader(config=config, logger=logger, store_engine=store_engine)
    ta_calculator = TALibCalculator(config=config, logger=logger)
    engine = BacktestEngine(config=config, logger=logger, data_loader=loader)
    visualizer = ResultsVisualizer(config=config, logger=logger)


    ticker = "GOOG"

    # load dataframe
    df = loader.get_data(ticker=ticker, timeframe="1d", data_type="OHLCV")

    # calculate TaLib indicators
    df = ta_calculator.calculate_indicators(df=df, ticker=ticker)

    # Detect regimes (NEW)
    from src.calculators.regime_detector import RegimeDetector
    regime_detector = RegimeDetector(config=config, logger=logger)
    df = regime_detector.detect_regimes(
        df=df, 
        ticker=ticker, 
        timeframe="1d", 
        trading_style="day_trading", 
        asset_type="equity"
    )

    # Run backtest
    stats, bt = engine.run_backtest(ticker=ticker, strategy_class=EmaCross, df=df)

    # Save results if results are good enough
    from uuid import uuid4
    store_engine.store_backtest(backtest_id=str(uuid4()), result=stats, asset_type="equity")

    # Visualize results
    html_report = visualizer.create_report(ticker=ticker, backtest=bt, stats=stats, trades=stats._trades)