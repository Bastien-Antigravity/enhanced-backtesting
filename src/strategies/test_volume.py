import pandas as pd
import numpy as np
from scipy import stats
from sklearn.cluster import KMeans
import yfinance as yf

class PriceVolumeAnalyzer:
    def __init__(self, df):
        """Initialize with OHLCV DataFrame
        df should have columns: ['Open', 'High', 'Low', 'Close', 'Volume']"""
        self.df = df.copy()
        self.prepare_data()
        
    def prepare_data(self):
        """Prepare and clean data for analysis"""
        # Calculate returns and volume changes
        self.df['returns'] = self.df['Close'].pct_change()
        self.df['volume_change'] = self.df['Volume'].pct_change()
        
        # Calculate log values for better distribution
        self.df['log_volume'] = np.log(self.df['Volume'])
        self.df['log_returns'] = np.log(self.df['Close'] / self.df['Close'].shift(1))
        
        # Remove infinite values and NaN
        self.df.replace([np.inf, -np.inf], np.nan, inplace=True)
        self.df.dropna(inplace=True)

    def calculate_rolling_correlation(self, window=20):
        """
        Calculate rolling correlation between price and volume
        """
        # Absolute returns for correlation with volume
        self.df['abs_returns'] = abs(self.df['returns'])
        
        # Calculate different correlation metrics
        self.df['price_vol_corr'] = self.df['returns'].rolling(window).corr(self.df['volume_change'])
        self.df['abs_price_vol_corr'] = self.df['abs_returns'].rolling(window).corr(self.df['volume_change'])
        
        # Calculate volume momentum
        self.df['volume_momentum'] = self.df['Volume'].rolling(window).mean()
        
        return self.df

    def identify_activity_zones(self, window=20, threshold=0.5):
        """
        Identify zones where price and volume are correlated/uncorrelated
        """
        df = self.df.copy()
        
        # Calculate average volume
        avg_volume = df['Volume'].mean()
        volume_std = df['Volume'].std()
        
        # Identify high volume periods
        df['high_volume'] = df['Volume'] > (avg_volume + volume_std)
        
        # Identify correlation zones
        df['correlated'] = abs(df['price_vol_corr']) > threshold
        df['uncorrelated'] = abs(df['price_vol_corr']) < (1 - threshold)
        
        # Classify activity zones
        conditions = [
            (df['high_volume'] & df['correlated']),
            (df['high_volume'] & df['uncorrelated']),
            (~df['high_volume'] & df['correlated']),
            (~df['high_volume'] & df['uncorrelated'])
        ]
        
        choices = [
            'High Volume - Correlated',
            'High Volume - Uncorrelated',
            'Low Volume - Correlated',
            'Low Volume - Uncorrelated'
        ]
        
        df['activity_zone'] = np.select(conditions, choices, default='Normal')
        
        return df

    def get_volume_clusters(self, n_clusters=3):
        """
        Identify volume clusters using percentage changes
        """
        
        # Prepare features for clustering
        X = np.column_stack([
            self.df['volume_change'].values,
            self.df['abs_returns'].values
        ])
        
        # Remove NaN values
        X = X[~np.isnan(X).any(axis=1)]
        
        # Perform clustering
        kmeans = KMeans(n_clusters=n_clusters, random_state=42)
        clusters = kmeans.fit_predict(X)
        
        return clusters

    def analyze_price_impact(self, window=5):
        """
        Analyze the price impact of volume
        """
        df = self.df.copy()
        
        # Calculate volume-weighted price
        df['vwap'] = (df['Close'] * df['Volume']).cumsum() / df['Volume'].cumsum()
        
        # Calculate price impact ratio
        df['price_impact'] = abs(df['returns']) / (df['Volume'] / df['Volume'].rolling(window).mean())
        
        # Calculate volume-price trend
        df['vol_price_trend'] = np.sign(df['returns']) * df['Volume']
        
        return df

    def get_summary_stats(self):
        """
        Get summary statistics of price-volume relationship
        """
        stats_dict = {
            'overall_correlation': stats.pearsonr(self.df['returns'].fillna(0), 
                                                self.df['volume_change'].fillna(0))[0],
            'abs_return_vol_corr': stats.pearsonr(abs(self.df['returns'].fillna(0)), 
                                                 self.df['volume_change'].fillna(0))[0],
            'avg_volume': self.df['Volume'].mean(),
            'volume_volatility': self.df['volume_change'].std(),
            'price_volatility': self.df['returns'].std(),
            'high_vol_periods': (self.df['Volume'] > self.df['Volume'].mean() + 
                               self.df['Volume'].std()).sum()
        }
        
        return pd.Series(stats_dict)

def example_usage(ticker):
    from DataLoader.DataLoader import DataLoader
    # Initialize loader
    loader = DataLoader(ticker)

    # Get dataframe
    df = loader.get_data(ticker)

    # Initialize analyzer
    analyzer = PriceVolumeAnalyzer(df)
    
    # Calculate correlations
    df_corr = analyzer.calculate_rolling_correlation(window=15)

    # Identify activity zones
    df_zones = analyzer.identify_activity_zones(threshold=0.5)
    
    # Get summary statistics
    summary_stats = analyzer.get_summary_stats()
    
    # Print results
    print(df_corr)
    
    print("\nSummary Statistics:")
    print(summary_stats)
    
    print("\nRecent Activity Zones:")
    print(df_zones[['Close', 'Volume', 'activity_zone']])
    
    return df_zones

if __name__ == "__main__":
    df_analyzed = example_usage("UI")