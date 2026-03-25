import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt

ticker = "GOOG"

# Fetch historical stock data
from src.data_loader import DataLoader
# Initialize loader
loader = DataLoader(ticker)
# Get dataframe
df = loader.get_data(ticker)

# Calculate EMAs
short_window = 10  # Short-term EMA (e.g., 10 days)
long_window = 50   # Long-term EMA (e.g., 50 days)
df['EMA_Short'] = df['Close'].ewm(span=short_window, adjust=False).mean()
df['EMA_Long'] = df['Close'].ewm(span=long_window, adjust=False).mean()

df['OBV'] = 0  

# Use iloc for positional slicing
df.iloc[1:, df.columns.get_loc('OBV')] = np.where(
    df['Close'].iloc[1:] > df['Close'].shift(1).iloc[1:],  # If today's close > yesterday's close
    df['Volume'].iloc[1:],  # Add today's volume
    np.where(
        df['Close'].iloc[1:] < df['Close'].shift(1).iloc[1:],  # If today's close < yesterday's close
        -df['Volume'].iloc[1:],  # Subtract today's volume
        0  # No change if close is equal
    )
).cumsum()

# Detect Golden Cross (short-term EMA crosses above long-term EMA)
df['Signal'] = 0
df['Signal'][short_window:] = np.where(
    df['EMA_Short'][short_window:] > df['EMA_Long'][short_window:], 1, 0
)
df['Position'] = df['Signal'].diff()

# Filter signals with volume confirmation (OBV trending upwards)
df['Volume_Confirmation'] = df['OBV'].diff() > 0  # OBV increasing
df['Valid_Signal'] = (df['Position'] == 1) & (df['Volume_Confirmation'])

# Plot the results
plt.figure(figsize=(14, 8))

# Plot price and EMAs
plt.subplot(2, 1, 1)
plt.plot(df.index, df['Close'], label='Close Price', alpha=0.5)
plt.plot(df.index, df['EMA_Short'], label=f'{short_window}-Day EMA', linestyle='--')
plt.plot(df.index, df['EMA_Long'], label=f'{long_window}-Day EMA', linestyle='--')

# Highlight Golden Cross signals with volume confirmation
plt.plot(
    df[df['Valid_Signal']].index,
    df['EMA_Short'][df['Valid_Signal']],
    '^', markersize=10, color='g', lw=0, label='Golden Cross with Volume Confirmation'
)

plt.title('EMA Crossover with Volume Confirmation')
plt.legend()

# Plot OBV
plt.subplot(2, 1, 2)
plt.plot(df.index, df['OBV'], label='On-Balance Volume (OBV)', color='purple')
plt.title('On-Balance Volume (OBV)')
plt.legend()

plt.tight_layout()
plt.show()

# Print valid signals
print(df[df['Valid_Signal']][['Close', 'EMA_Short', 'EMA_Long', 'OBV']])