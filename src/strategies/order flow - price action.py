import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt

ticker = "PLTR"

# Fetch historical stock data
from dataloader import DataLoader
# Initialize loader
loader = DataLoader(ticker)
# Get dataframe
df = loader.get_data(ticker)

# Identify Support & Resistance Levels
df['Support'] = df['Close'].rolling(window=10).min()
df['Resistance'] = df['Close'].rolling(window=10).max()

# Plot Price Action
fig, ax1 = plt.subplots(2, 1, figsize=(12, 6), sharex=True)

# Plot Closing Price with Support & Resistance
ax1[0].plot(df.index, df['Close'], label="Close Price", color="blue")
ax1[0].plot(df.index, df['Support'], linestyle="dashed", color="green", label="Support")
ax1[0].plot(df.index, df['Resistance'], linestyle="dashed", color="red", label="Resistance")
ax1[0].set_title(f"{ticker} Price Action with Support/Resistance")
ax1[0].set_ylabel("Price ($)")
ax1[0].legend()
ax1[0].grid()

# Plot Volume for Order Flow Analysis
ax1[1].bar(df.index, df['Volume'], color='purple', alpha=0.6, label="Volume")
ax1[1].set_ylabel("Volume")
ax1[1].set_xlabel("Date")
ax1[1].legend()
ax1[1].grid()

plt.tight_layout()
plt.show()
