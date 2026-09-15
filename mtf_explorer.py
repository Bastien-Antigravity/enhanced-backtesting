#!/usr/bin/env python
# coding:utf-8

"""
🚀 MTF CONFLUENCE EXPLORER
-------------------------
Use this tool to fine-tune your Multi-Timeframe weights and analyze 
regime confluence across any ticker and timeframe combination.
"""

import sys
import os
import pandas as pd
from datetime import datetime, timedelta

# Add project root and toolbox to path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.append(PROJECT_ROOT)
sys.path.append(os.path.join(PROJECT_ROOT, "..", "microservice-toolbox", "python"))
sys.path.append(os.path.join(PROJECT_ROOT, "..", "universal-logger", "python"))

from src.config import DistributedConfig
from src.logger import Logger
from src.data_loaders.yahoo_stock_loader import YahooStockLoader
from src.calculators import RegimeDetector, ConfluenceMatrix, TALibCalculator
from src.backtest_storage import BacktestStorage

def explore_confluence(ticker="AAPL", base_tf="1h", context_tfs=["4h", "1d"]):
    # 1. Setup
    config = DistributedConfig(profile="standalone")
    logger = Logger(name="Explorer", profile="standard", config_profile=config.app_config.profile)
    
    arctic_uri = "lmdb://{0}".format(config.parser["BACKTEST"]["ENGINE_STORAGE_URI"])
    store = BacktestStorage(config=config, logger=logger, arctic_connection_string=arctic_uri)
    loader = YahooStockLoader(config=config, logger=logger, store_engine=store)
    
    # 2. Fetch Data
    end_date = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    start_date = (datetime.now() - timedelta(days=60)).strftime('%Y-%m-%d')
    
    print(f"\n[1/4] Fetching Data for {ticker}...")
    bundle = loader.get_mtf_data_bundle(ticker, base_tf, context_tfs, start_date, end_date)
    
    # 3. Calculate Indicators
    print(f"[2/4] Calculating Technical Indicators...")
    ta = TALibCalculator(config, logger)
    for tf, df in bundle.items():
        if df is not None:
            bundle[tf] = ta.calculate_indicators(df, ticker)
            
    # 4. Analyze Confluence
    print(f"[3/4] Running Regime Analysis Matrix...")
    detector = RegimeDetector(config, logger)
    matrix = ConfluenceMatrix(config, logger, detector)
    
    final_df = matrix.calculate_confluence(bundle, base_tf, "day_trading", "equity", ticker)
    
    # 5. Display Report
    print(f"[4/4] ANALYSIS COMPLETE\n")
    print("="*60)
    print(f" MTF CONFLUENCE REPORT: {ticker} ({base_tf})")
    print("="*60)
    
    last_row = final_df.iloc[-1]
    score = last_row['confluence_score']
    
    sentiment = "NEUTRAL"
    if score > 0.5: sentiment = "🚀 BULLISH CONFLUENCE"
    elif score < -0.5: sentiment = "🩸 BEARISH CONFLUENCE"
    
    print(f"FINAL SCORE: {score:.2f} -> {sentiment}")
    print("-" * 60)
    print("Timeframe Breakdown:")
    for tf in [base_tf] + context_tfs:
        dir_val = last_row.get(f'regime_direction_{tf}', 0)
        conf_val = last_row.get(f'regime_confidence_{tf}', 0)
        status = "BULL" if dir_val > 0 else ("BEAR" if dir_val < 0 else "RANGE")
        print(f"  [{tf:3}] : {status:5} (Confidence: {conf_val:.2f})")
    print("="*60)
    
    # Show recent transitions
    print("\nRecent Confluence Transitions:")
    print(final_df['confluence_score'].tail(10))
    
    logger.close()

if __name__ == "__main__":
    # You can easily change these parameters right here
    explore_confluence(
        ticker="TSLA", 
        base_tf="1h", 
        context_tfs=["4h", "1d"]
    )
