from backtesting import Strategy
import numpy as np

class MtfConfluenceStrategy(Strategy):
    """
    Strategy that only takes trades when multiple timeframes agree.
    Uses 'confluence_score' column produced by ConfluenceMatrix.
    """
    # Parameters
    confluence_threshold = 0.6  # 60% agreement required
    ema_fast = 10
    ema_slow = 20

    def init(self):
        # Calculate local signal (15m EMA Cross)
        close = self.data.Close
        self.ema10 = self.I(lambda x: self._ema(x, self.ema_fast), close)
        self.ema20 = self.I(lambda x: self._ema(x, self.ema_slow), close)
        
        # Access the confluence score from the dataframe
        # Note: self.data.confluence_score is available if the column was in the DF
        self.confluence = self.data.confluence_score

    def next(self):
        # Current values
        price = self.data.Close[-1]
        conf = self.confluence[-1]
        
        # Bullish signal: EMA Cross + Positive Confluence
        if self.ema10[-1] > self.ema20[-1] and self.ema10[-2] <= self.ema20[-2]:
            if conf >= self.confluence_threshold:
                self.buy()
            else:
                self.print(f"Skipping Long: EMA cross ok but confluence too low ({conf:.2f})")

        # Bearish signal: EMA Cross + Negative Confluence
        elif self.ema10[-1] < self.ema20[-1] and self.ema10[-2] >= self.ema20[-2]:
            if conf <= -self.confluence_threshold:
                self.sell()
            else:
                self.print(f"Skipping Short: EMA cross ok but confluence too low ({conf:.2f})")

        # Exit logic
        if self.position.is_long and self.ema10[-1] < self.ema20[-1]:
            self.position.close()
        elif self.position.is_short and self.ema10[-1] > self.ema20[-1]:
            self.position.close()

    def _ema(self, data, window):
        import pandas as pd
        return pd.Series(data).ewm(span=window, adjust=False).mean()

    def print(self, msg):
        # Custom logging helper
        pass
