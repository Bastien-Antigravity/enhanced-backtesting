import yfinance as yf
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt


ticker = "MNDY"

# Fetch historical stock data
from DataLoader.DataLoader import DataLoader
# Initialize loader
loader = DataLoader(ticker)
# Get dataframe
df = loader.get_data(ticker)

# Calculer l'ATR (Average True Range) pour le stop-loss dynamique
def calculate_atr(df, period=14):
    high_low = df['High'] - df['Low']
    high_close = (df['High'] - df['Close'].shift()).abs()
    low_close = (df['Low'] - df['Close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1)
    atr = tr.max(axis=1).rolling(window=period).mean()
    return atr

# Calcul de l'ATR pour les stop-loss
df['ATR'] = calculate_atr(df)

# Calcul des EMAs
short_window = 10  # EMA court terme
long_window = 50   # EMA long terme
df['EMA_Short'] = df['Close'].ewm(span=short_window, adjust=False).mean()
df['EMA_Long'] = df['Close'].ewm(span=long_window, adjust=False).mean()

# Paramètres pour la stratégie de pyramiding
initial_position = 100  # Position initiale
add_position = 50       # Taille d'ajout de chaque position
max_positions = 5       # Nombre maximum de positions supplémentaires
stop_loss_pct = 0.03    # Stop-loss en pourcentage
capital = 10000  # Capital initial

# Variables pour suivre les positions et les résultats
positions = []
capital_used = capital - df['Close'][0] * initial_position  # Capital utilisé pour la première position
total_position = initial_position  # Position initiale
stop_loss = None  # Initialiser le stop-loss

# Pyramiding avec entrées basées sur l'EMA et stop-loss dynamique
for i in range(1, len(df)):
    price = df['Close'].iloc[i]
    atr_value = df['ATR'].iloc[i]
    previous_price = df['Close'].iloc[i-1]

    # Ajouter une position si le prix est plus haut que le précédent et que l'EMA court terme > EMA long terme
    if price > previous_price and total_position < max_positions and df['EMA_Short'].iloc[i] > df['EMA_Long'].iloc[i]:
        total_position += add_position
        capital_used += price * add_position
        positions.append(('BUY', price, add_position))

    # Calculer le stop-loss dynamique basé sur l'ATR
    if stop_loss is None:
        stop_loss = price - atr_value * 1.5  # Stop-loss à 1.5x l'ATR en dessous du prix

    # Vérifier si un stop-loss est déclenché (si prix < stop-loss)
    if price < stop_loss:
        positions.append(('SELL', price, total_position))
        break

# Résultat final
final_capital = capital - capital_used + price * total_position
print(f"Capital restant après pyramiding: {final_capital}")
print("Positions ouvertes:", positions)

# Tracer les prix et ajouter les positions sur le graphique
plt.figure(figsize=(10, 6))
plt.plot(df['Close'], label="Prix de l'action")
plt.plot(df['EMA_Short'], label="EMA Court Terme", linestyle='--', color='orange')
plt.plot(df['EMA_Long'], label="EMA Long Terme", linestyle='--', color='green')

# Placer les points d'achat et de vente
for action, price, qty in positions:
    if action == "BUY":
        plt.plot(df.index[positions.index((action, price, qty))], price, 'go', label=f"BUY {qty} @ {price}")
    if action == "SELL":
        plt.plot(df.index[positions.index((action, price, qty))], price, 'ro', label=f"SELL {qty} @ {price}")

plt.title(f"Pyramiding d'Ordre avec Données Historiques de {ticker} et Stop-Loss Dynamique")
plt.legend()
plt.show()
