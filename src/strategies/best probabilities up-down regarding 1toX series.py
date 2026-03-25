import pandas as pd
import numpy as np
import yfinance as yf
import matplotlib.pyplot as plt
from scipy.stats import poisson
import itertools

ticker = "PLTR"

# FIXME check what's happen if close-1 == close


# Fetch historical stock data
from DataLoader.DataLoader import DataLoader
# Initialize loader
loader = DataLoader(ticker)
# Get dataframe
df = loader.get_data(ticker)

# Function to calculate probability after a pattern
def probability_after_pattern(series, pattern, target_event):
    """
    Calculate the probability of a target event (e.g., 'up') after a specific pattern.
    
    :param series: pandas Series of 'up' or 'down' movements.
    :param pattern: List representing the pattern (e.g., ['down', 'down', 'down']).
    :param target_event: The event to calculate the probability for (e.g., 'up').
    :return: Probability of the target event after the pattern and the number of matches.
    """
    pattern_length = len(pattern)
    matches = []
    for i in range(len(series) - pattern_length - 1):  # Ensure a next move exists
        if list(series[i:i + pattern_length]) == pattern:
            matches.append(i + pattern_length)
    if matches:
        next_moves = series.iloc[matches]
        probability = (next_moves == target_event).mean()
        return probability, len(matches)
    else:
        return 0, 0  # No matches found

# Function to find probabilities for patterns of length 1 to x with statistical significance
def find_probabilities(series, max_pattern_length, target_event, significance_level=0.05):
    """
    Find probabilities for all patterns of length 1 to max_pattern_length with statistical significance.
    
    :param series: pandas Series of 'up' or 'down' movements.
    :param max_pattern_length: Maximum length of patterns to analyze.
    :param target_event: The event to calculate the probability for (e.g., 'up').
    :param significance_level: Threshold for statistical significance (default: 0.05).
    :return: DataFrame with patterns, their probabilities, match counts, and significance flags.
    """
    results = []
    for pattern_length in range(1, max_pattern_length + 1):
        possible_patterns = list(itertools.product(['up', 'down'], repeat=pattern_length))
        for pattern in possible_patterns:
            probability, matches = probability_after_pattern(series, list(pattern), target_event)
            if matches > 0:
                # Calculate statistical significance using Poisson distribution
                expected_matches = len(series) * probability  # Expected number of matches under null hypothesis
                p_value = poisson.sf(matches - 1, expected_matches)  # Survival function for Poisson
                is_significant = p_value < significance_level
                
                results.append({
                    'pattern': tuple(pattern),
                    'probability': probability,
                    'matches': matches,
                    'expected_matches': expected_matches,
                    'p_value': p_value,
                    'is_significant': is_significant
                })
    results_df = pd.DataFrame(results)
    return results_df

# Example usage
series = df["Close"]
# Calculate daily returns (up, down, or unchanged)
returns = series.diff().dropna()
returns = returns.apply(lambda x: 'up' if x > 0 else ('down' if x < 0 else 'unchanged'))
returns = returns[returns != 'unchanged']  # Exclude unchanged days

max_pattern_length = 5  # Analyze patterns of length 1 to 3
target_event = 'up'   # Calculate probability of 'down' after each pattern
significance_level = 0.8  # Threshold for statistical significance

# Calculate probabilities for all patterns with statistical significance
probabilities_df = find_probabilities(returns, max_pattern_length, target_event, significance_level)

# Filter out non-significant patterns
significant_patterns = probabilities_df[probabilities_df['is_significant']]

# Sort by probability to find the highest and lowest
significant_patterns = significant_patterns.sort_values(by='probability', ascending=False)

# Display the results
print("Significant Patterns:")
print(significant_patterns)

# Find the highest and lowest probabilities among significant patterns
if not significant_patterns.empty:
    highest_probability = significant_patterns.iloc[0]
    lowest_probability = significant_patterns.iloc[-1]
    print("\nHighest Significant Probability:")
    print(highest_probability)
    print("\nLowest Significant Probability:")
    print(lowest_probability)
else:
    print("\nNo significant patterns found.")

print(probabilities_df)

import matplotlib.pyplot as plt

# Plot p-values
plt.figure(figsize=(10, 6))
plt.scatter(range(len(probabilities_df)), probabilities_df['p_value'], alpha=0.5)
plt.axhline(significance_level, color='red', linestyle='--', label=f'Threshold (α={significance_level})')
plt.title('P-values of Patterns')
plt.xlabel('Pattern Index')
plt.ylabel('P-value')
plt.legend()
plt.show()

#
## Function to calculate probability after a pattern
#def probability_after_pattern(series, pattern, target_event):
#    """
#    Calculate the probability of a target event (e.g., 'up') after a specific pattern.
#    
#    :param series: pandas Series of 'up' or 'down' movements.
#    :param pattern: List representing the pattern (e.g., ['down', 'down', 'down']).
#    :param target_event: The event to calculate the probability for (e.g., 'up').
#    :return: Probability of the target event after the pattern.
#    """
#    pattern_length = len(pattern)
#    matches = []
#
#    for i in range(len(series) - pattern_length):
#        if list(series[i:i + pattern_length]) == pattern:
#            matches.append(i + pattern_length)  # Index of the day after the pattern
#
#    if matches:
#        next_moves = series.iloc[matches]
#        probability = (next_moves == target_event).mean()
#        return probability
#    else:
#        return 0  # No matches found
#
## Function to find probabilities for patterns of length 1 to x
#def find_probabilities(series, max_pattern_length, target_event):
#    """
#    Find probabilities for all patterns of length 1 to max_pattern_length.
#    
#    :param series: pandas Series of 'up' or 'down' movements.
#    :param max_pattern_length: Maximum length of patterns to analyze.
#    :param target_event: The event to calculate the probability for (e.g., 'up').
#    :return: DataFrame with patterns and their probabilities.
#    """
#    results = []
#
#    for pattern_length in range(1, max_pattern_length + 1):
#        # Generate all possible patterns of the current length
#        possible_patterns = list(itertools.product(['up', 'down'], repeat=pattern_length))
#
#        # Calculate probabilities for each pattern
#        for pattern in possible_patterns:
#            probability = probability_after_pattern(series, list(pattern), target_event)
#            results.append({
#                'pattern': pattern,
#                'probability': probability
#            })
#
#    # Convert results to a DataFrame
#    results_df = pd.DataFrame(results)
#    return results_df
#
## Example usage
#series = df["Close"]
#
## Calculate daily returns (up or down)
#returns = series.diff().dropna()  # Difference between consecutive days
#returns = returns.apply(lambda x: 'up' if x > 0 else 'down')  # Classify as 'up' or 'down'
#
#max_pattern_length = 10  # Analyze patterns of length 1 to 3
#target_event = 'down'  # Calculate probability of 'down' after each pattern
#
## Calculate probabilities for all patterns
#probabilities_df = find_probabilities(returns, max_pattern_length, target_event)
#
## Sort by probability to find the highest and lowest
#probabilities_df = probabilities_df.sort_values(by='probability', ascending=False)
#
## Display the results
#print("All Probabilities:")
#print(probabilities_df)
#
## Find the highest and lowest probabilities
#highest_probability = probabilities_df.iloc[0]
#lowest_probability = probabilities_df.iloc[-1]
#
#print("\nHighest Probability:")
#print(highest_probability)
#
#print("\nLowest Probability:")
#print(lowest_probability)