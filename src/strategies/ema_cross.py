from backtesting import Strategy
import numpy as np
import pandas as pd

class EmaCross(Strategy):
    """
    Exponential Moving Average Cross Strategy
    Buys when the short-term EMA crosses above the long-term EMA.
    Sells/closes when the short-term EMA crosses below the long-term EMA.
    """
    def init(self):
        def ema_cross(close):
            short = pd.Series(close).ewm(span=10, adjust=False).mean()
            long  = pd.Series(close).ewm(span=50, adjust=False).mean()
            signal = np.where(short > long, 1, 0)
            return signal
            
        self.signal = self.I(ema_cross, self.data.Close)

    def next(self):
        if self.signal[-1] == 1 and self.signal[-2] == 0:
            self.buy()
        elif self.signal[-1] == 0 and self.signal[-2] == 1:
            self.position.close()
