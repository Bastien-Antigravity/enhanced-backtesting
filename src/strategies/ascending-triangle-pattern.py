import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt

ticker = "PLTR"

# Fetch historical stock data
from DataLoader import DataLoader
# Initialize loader
loader = DataLoader(ticker)
# Get dataframe
df = loader.get_data(ticker)

#df.set_index('Date', inplace=True)

# Calculate rolling highs and lows
window = 20  # Adjust window size as needed
df['RollingHigh'] = df['High'].rolling(window=window).max()
df['RollingLow'] = df['Low'].rolling(window=window).min()

# Detect ascending triangle pattern
def detect_ascending_triangle(df):
    resistance = df['RollingHigh'].max()  # Horizontal resistance
    support_slope = np.polyfit(range(len(df)), df['RollingLow'], 1)[0]  # Slope of support line

    if support_slope > 0:  # Support line is upward-sloping
        return True
    return False

# Apply pattern detection
if detect_ascending_triangle(df):
    print("Ascending Triangle Pattern Detected!")
else:
    print("No Ascending Triangle Pattern Found.")

# Visualize the pattern
plt.figure(figsize=(10, 6))
plt.plot(df.index, df['Close'], label='Close Price')
plt.plot(df.index, df['RollingHigh'], label='Resistance', linestyle='--')
plt.plot(df.index, df['RollingLow'], label='Support', linestyle='--')
plt.title('Ascending Triangle Pattern Detection')
plt.legend()
plt.show()