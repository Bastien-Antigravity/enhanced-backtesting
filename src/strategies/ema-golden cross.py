import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt

ticker = "TKO"

from common.Helpers.helpers import init_logger
name = "ema-golden"
import os
config_path = os.getenv("ARCTIC_CONFIG_PATH", "config/arcticDB.cfg")
config, logger = init_logger(name=name, config_path=config_path)

# Fetch historical stock data
from src.data_loader import DataLoader
# Initialize loader
loader = DataLoader(name=name, config=config, logger=logger) 
# Get dataframe
df = loader.get_OHLCV_data(ticker)

class EmaCross(Strategy):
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


# Calculate EMAs

short_window = 10  # Short-term EMA (e.g., 10 days)
long_window = 50   # Long-term EMA (e.g., 50 days)
df['EMA_Short'] = df['Close'].ewm(span=short_window, adjust=False).mean()
df['EMA_Long'] = df['Close'].ewm(span=long_window, adjust=False).mean()

# Detect Golden Cross (short-term EMA crosses above long-term EMA)
df['Signal'] = 0
df['Signal'][short_window:] = np.where(
    df['EMA_Short'][short_window:] > df['EMA_Long'][short_window:], 1, 0
)
df['Position'] = df['Signal'].diff()

# Plot the results
plt.figure(figsize=(12, 6))
plt.plot(df.index, df['Close'], label='Close Price', alpha=0.5)
plt.plot(df.index, df['EMA_Short'], label=f'{short_window}-Day EMA', linestyle='--')
plt.plot(df.index, df['EMA_Long'], label=f'{long_window}-Day EMA', linestyle='--')

# Highlight Golden Cross signals
plt.plot(
    df[df['Position'] == 1].index,
    df['EMA_Short'][df['Position'] == 1],
    '^', markersize=10, color='g', lw=0, label='Golden Cross (Buy Signal)'
)

plt.title('EMA Crossover Strategy for Growth Stocks')
plt.legend()
plt.show()

# Print signals
print(df[df['Position'] == 1][['Close', 'EMA_Short', 'EMA_Long']])

print("end")