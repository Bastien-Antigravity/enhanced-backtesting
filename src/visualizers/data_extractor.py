import json
import pandas as pd
import numpy as np

def extract_backtest_data(backtest, stats):
    """
    Extracts OHLCV, indicator data, and trades for Lightweight Charts.
    """
    # 1. Extract OHLCV Data
    df = backtest._data.copy()
    
    # Lightweight charts expects lowercase 'time', 'open', 'high', 'low', 'close'
    # and time should be a unix timestamp (seconds)
    chart_data = []
    for index, row in df.iterrows():
        chart_data.append({
            "time": int(index.timestamp()),
            "open": float(row['Open']),
            "high": float(row['High']),
            "low": float(row['Low']),
            "close": float(row['Close']),
        })

    # 2. Extract Indicators
    # backtesting.py stores indicators in _indicators list
    indicators = []
    for i, ind in enumerate(backtest._indicators):
        # Determine name (if possible) or use index
        name = getattr(ind, 'name', f"Indicator {i+1}")
        
        series_data = []
        # Indicators are usually numpy arrays or pandas series aligned with df index
        for t, val in zip(df.index, ind):
            if not np.isnan(val):
                series_data.append({
                    "time": int(t.timestamp()),
                    "value": float(val)
                })
        
        if series_data:
            indicators.append({
                "name": name,
                "data": series_data,
                "color": "#2962FF" # Default color, can be randomized
            })

    # 3. Extract Trades
    trades = []
    if stats is not None and '_trades' in stats:
        trades_df = stats['_trades']
        for _, trade in trades_df.iterrows():
            # Entry
            trades.append({
                "time": int(trade['EntryTime'].timestamp()),
                "position": "belowBar" if trade['Size'] > 0 else "aboveBar",
                "color": "#2196F3" if trade['Size'] > 0 else "#e91e63",
                "shape": "arrowUp" if trade['Size'] > 0 else "arrowDown",
                "text": f"Buy @ {trade['EntryPrice']:.2f}" if trade['Size'] > 0 else f"Sell @ {trade['EntryPrice']:.2f}"
            })
            # Exit
            trades.append({
                "time": int(trade['ExitTime'].timestamp()),
                "position": "aboveBar" if trade['Size'] > 0 else "belowBar",
                "color": "#FF9800",
                "shape": "circle",
                "text": f"Close @ {trade['ExitPrice']:.2f} (PnL: {trade['PnL']:.2f})"
            })

    return {
        "ohlcv": chart_data,
        "indicators": indicators,
        "markers": trades
    }
