import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt

ticker = "PLTR"

# FIXME check what's happen if close-1 == close


# Fetch historical stock data
from DataLoader import DataLoader
# Initialize loader
loader = DataLoader(ticker)
# Get dataframe
df = loader.get_data(ticker)


def probability_after_pattern(series, pattern, target_event):
    """
    Calculate the probability of a target event (e.g., 'up') after a specific pattern.
    
    :param series: pandas Series of 'up' or 'down' movements.
    :param pattern: List representing the pattern (e.g., ['down', 'down', 'down']).
    :param target_event: The event to calculate the probability for (e.g., 'up').
    :return: Probability of the target event after the pattern.
    """
    pattern_length = len(pattern)
    matches = []

    for i in range(len(series) - pattern_length):
        if list(series[i:i + pattern_length]) == pattern:
            matches.append(i + pattern_length)  # Index of the day after the pattern

    if matches:
        next_moves = series.iloc[matches]
        probability = (next_moves == target_event).mean()
        return probability
    else:
        return 0  # No matches found





series = df["Close"]

# Calculate daily returns (up or down)
returns = series.diff().dropna()  # Difference between consecutive days
returns = returns.apply(lambda x: 'up' if x > 0 else 'down')  # Classify as 'up' or 'down'

#
pattern = ['down', 'down']
target_event = 'down'
probability = probability_after_pattern(returns, pattern, target_event)
print(f"Probability of an '{target_event}' after {pattern}: {probability:.2%}")

