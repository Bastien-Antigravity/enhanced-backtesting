#!/usr/bin/env python
# coding:utf-8
"""
ESSENTIAL PROCESS:
    Orchestrates Multi-Timeframe (MTF) regime analysis to produce an Ensemble Confluence Score.
    This component acts as the 'Aggregator' in the quantitative pipeline.

DATA FLOW:
    1. Receives a dictionary of DataFrames (MTF Bundle).
    2. Executes RegimeDetector on each timeframe.
    3. Aligns and Merges all timeframes to the Base Index using ffill/Shift(1).
    4. Calculates a weighted confluence score based on direction and confidence.

KEY PARAMETERS:
    - DEFAULT_WEIGHTS: Hardcoded fallback weights for standard timeframes.
    - CONFLUENCE_WEIGHTS (Config): User-defined overrides for importance.
"""

from typing import Dict, List
import pandas as pd

# -----------------------------------------------------------------------------------------------


class ConfluenceMatrix:
    """
    MTF Confluence scoring engine.
    """
    Name = "ConfluenceMatrix"

    # Default weights for different timeframes if not provided
    DEFAULT_WEIGHTS = {
        '1m': 0.1, '5m': 0.2, '15m': 0.3, '30m': 0.4, '1h': 0.6,
        '2h': 0.7, '4h': 0.8, '1d': 1.0, '1w': 1.2
    }

    # -----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, regime_detector: object):
        self.config = config
        self.logger = logger
        self.regime_detector = regime_detector

    # -----------------------------------------------------------------------------------------------
    def calculate_confluence(self, bundle: Dict[str, pd.DataFrame], base_timeframe: str,
                            trading_style: str, asset_type: str, ticker: str) -> pd.DataFrame:
        """
        Calculate confluence across all timeframes in the bundle.
        """
        if base_timeframe not in bundle:
            self.logger.error("{0} : base_timeframe '{1}' missing from bundle".format(self.Name, base_timeframe))
            return pd.DataFrame()

        base_df = bundle[base_timeframe].copy()
        confluence_results = {}

        # 1. Calculate regimes for each timeframe
        for tf, df in bundle.items():
            if df is None or df.empty:
                self.logger.warning("{0} : skipping timeframe '{1}' due to lack of data".format(self.Name, tf))
                continue
                
            self.logger.info("{0} : calculating regime for timeframe '{1}'".format(self.Name, tf))
            
            # Use a copy to avoid mutating the original bundle dataframes
            regime_df = self.regime_detector.detect_regimes(
                df=df.copy(), 
                ticker=ticker, 
                timeframe=tf,
                trading_style=trading_style,
                asset_type=asset_type
            )
            
            # Map the categorical/string regime to a numerical direction
            if 'composite_regime' in regime_df.columns:
                regime_df['regime_direction'] = self._map_regime_to_direction(regime_df['composite_regime'])
                confluence_results[tf] = regime_df[['regime_direction', 'regime_confidence']]

        # 2. Align and Merge to base_timeframe
        for tf, result_df in confluence_results.items():
            if tf == base_timeframe:
                base_df['regime_direction_{0}'.format(tf)] = result_df['regime_direction']
                base_df['regime_confidence_{0}'.format(tf)] = result_df['regime_confidence']
            else:
                # Align HTF to LTF with Shift(1) to prevent look-ahead bias
                shifted_results = result_df.shift(1) 
                
                # Forward fill to base index
                aligned_direction = shifted_results['regime_direction'].reindex(base_df.index, method='ffill')
                aligned_confidence = shifted_results['regime_confidence'].reindex(base_df.index, method='ffill')
                
                base_df['regime_direction_{0}'.format(tf)] = aligned_direction.fillna(0)
                base_df['regime_confidence_{0}'.format(tf)] = aligned_confidence.fillna(0)

        # 3. Calculate Weighted Confluence Score
        base_df['confluence_score'] = self._calculate_weighted_score(base_df, list(bundle.keys()))
        
        return base_df

    # -----------------------------------------------------------------------------------------------
    def _map_regime_to_direction(self, regime_series: pd.Series) -> pd.Series:
        """Map string regimes to numerical directions"""
        # Mapping logic
        def mapper(x):
            if not isinstance(x, str): return 0.0
            x = x.lower()
            if 'bull' in x: return 1.0
            if 'bear' in x: return -1.0
            return 0.0
            
        return regime_series.apply(mapper)

    # -----------------------------------------------------------------------------------------------
    def _calculate_weighted_score(self, df: pd.DataFrame, timeframes: List[str]) -> pd.Series:
        """Calculate the final weighted confluence score (-1 to 1)"""
        total_score = pd.Series(0.0, index=df.index)
        total_weight = 0.0
        
        # Try to load weights from config
        config_weights = {}
        try:
            config_weights = self.config.parser["BACKTEST"].get("CONFLUENCE_WEIGHTS", {})
        except:
            pass

        for tf in timeframes:
            weight = config_weights.get(tf, self.DEFAULT_WEIGHTS.get(tf, 0.5))
            direction_col = 'regime_direction_{0}'.format(tf)
            confidence_col = 'regime_confidence_{0}'.format(tf)
            
            if direction_col in df.columns and confidence_col in df.columns:
                total_score += df[direction_col] * df[confidence_col] * weight
                total_weight += weight
        
        if total_weight > 0:
            return total_score / total_weight
        return total_score
