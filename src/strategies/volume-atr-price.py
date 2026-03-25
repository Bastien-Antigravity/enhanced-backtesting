import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt

ticker = "ANET"

# Fetch historical stock data
from DataLoader import DataLoader
# Initialize loader
loader = DataLoader(ticker)
# Get dataframe
df = loader.get_data(ticker)

# Calculate ATR (Average True Range)
df['High-Low'] = df['High'] - df['Low']
df['High-Close'] = abs(df['High'] - df['Close'].shift(1))
df['Low-Close'] = abs(df['Low'] - df['Close'].shift(1))
df['True Range'] = df[['High-Low', 'High-Close', 'Low-Close']].max(axis=1)
df['ATR'] = df['True Range'].rolling(window=14).mean()  # 14-day ATR

# Calculate Moving Averages
df['SMA_20'] = df['Close'].rolling(window=20).mean()  # 20-day SMA
df['SMA_50'] = df['Close'].rolling(window=50).mean()  # 50-day SMA

# Plot the Data
plt.figure(figsize=(12, 6))

# Price & Moving Averages
plt.subplot(3, 1, 1)
plt.plot(df.index, df['Close'], label='Close Price', color='blue')
plt.plot(df.index, df['SMA_20'], label='20-Day SMA', color='orange', linestyle='dashed')
plt.plot(df.index, df['SMA_50'], label='50-Day SMA', color='green', linestyle='dashed')
plt.title(f"{ticker} Price with Moving Averages")
plt.legend()

# Volume & Correlation with Price
plt.subplot(3, 1, 2)
plt.bar(df.index, df['Volume'], color='gray', alpha=0.5, label="Volume")
plt.title(f"{ticker} Trading Volume")
plt.legend()

# ATR Plot
plt.subplot(3, 1, 3)
plt.plot(df.index, df['ATR'], label="ATR (14-day)", color="red")
plt.title(f"{ticker} Average True Range (ATR)")
plt.legend()

plt.tight_layout()
plt.show()
