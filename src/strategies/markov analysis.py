import requests
import pandas as pd

# Binance API endpoint for order book
BINANCE_API_URL = "https://api.binance.com/api/v3/depth"

def fetch_order_book(symbol="BTCUSDT", limit=100):
    """
    Fetch live order book data from Binance.
    
    :param symbol: Trading pair symbol (default BTCUSDT)
    :param limit: Number of order book levels to fetch (default 100)
    :return: DataFrame with Bid & Ask sizes
    """
    params = {"symbol": symbol, "limit": limit}
    response = requests.get(BINANCE_API_URL, params=params)
    data = response.json()
    
    # Convert order book data into DataFrame
    bids = pd.DataFrame(data["bids"], columns=["Price", "Bid_Size"], dtype=float)
    asks = pd.DataFrame(data["asks"], columns=["Price", "Ask_Size"], dtype=float)

    return bids, asks


import numpy as np
import matplotlib.pyplot as plt

def process_order_book(bids, asks):
    """
    Process bid/ask data into a state-based system for Markov Chain analysis.
    
    :param bids: DataFrame containing bid prices & sizes
    :param asks: DataFrame containing ask prices & sizes
    :return: List of states (-1 = Down, 0 = No Change, 1 = Up)
    """
    total_bid_volume = bids["Bid_Size"].sum()
    total_ask_volume = asks["Ask_Size"].sum()

    # Determine price state based on order flow imbalance
    if total_bid_volume > total_ask_volume:
        return 1  # Price likely to go UP
    elif total_bid_volume < total_ask_volume:
        return -1  # Price likely to go DOWN
    else:
        return 0  # Price remains stable

# Simulate real-time order book states
state_sequence = []
for _ in range(100):  # Collect 100 data points (simulate real-time updates)
    bids, asks = fetch_order_book("BTCUSDT")
    state_sequence.append(process_order_book(bids, asks))

# Build Transition Matrix
transition_counts = np.zeros((3, 3))  # (Up, Down, No Change transitions)

for i in range(len(state_sequence) - 1):
    current_state = state_sequence[i]
    next_state = state_sequence[i + 1]
    transition_counts[current_state + 1, next_state + 1] += 1  # Shift indices

# Normalize into probabilities (Markov Transition Matrix)
transition_matrix = transition_counts / transition_counts.sum(axis=1, keepdims=True)
print("Transition Matrix:\n", transition_matrix)

# Predict the next move using Markov Chain
def predict_next_move(current_state):
    """
    Predicts the next price move using the Markov Chain transition matrix.
    
    :param current_state: Current state (-1, 0, or 1)
    :return: Next predicted state
    """
    probs = transition_matrix[current_state + 1]  # Get transition probabilities
    return np.random.choice([-1, 0, 1], p=probs)  # Sample based on probabilities

# Simulate future price moves
num_predictions = 10
current_state = state_sequence[-1]
predicted_moves = [current_state]

for _ in range(num_predictions):
    next_move = predict_next_move(predicted_moves[-1])
    predicted_moves.append(next_move)

# Plot predictions
plt.plot(predicted_moves, marker='o', linestyle='dashed', label="Predicted Moves")
plt.axhline(0, color='black', linestyle='dotted', linewidth=0.8)
plt.yticks([-1, 0, 1], ["Down", "No Change", "Up"])
plt.title("Predicted Price Moves using Markov Chain")
plt.xlabel("Time Steps")
plt.ylabel("State")
plt.legend()
plt.show()
