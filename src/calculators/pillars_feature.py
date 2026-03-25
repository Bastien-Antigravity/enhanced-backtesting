#!/usr/bin/env python
# coding:utf-8

from typing import Optional
import pandas as pd
import numpy as np




class PillarsCalculator:
    """
        Create enhanced features dataframe with pillar-based columns
        
        Returns:
            DataFrame with columns grouped by pillar prefix:
            - price_action_*
            - momentum_*  
            - volume_*
            - market_structure_*
            - multi_timeframe_*
        
        Calculates feature pillars as separate, interpretable dimensions
    """
    Name = "EnhancedFeaturesCalculator"

    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, name: Optional[str] = None):
        self.config = config
        self.logger = logger
        if name is not None: 
            self.Name = name
        self._setup_defaults()

    #-----------------------------------------------------------------------------------------------
    def calculate_pillars_features(self, df: pd.DataFrame, regime_data: pd.DataFrame) -> pd.DataFrame:
        """Create enhanced features dataframe with pillar-based columns"""
        try:
            self.logger.info("{0} : starting enhanced features calculation".format(self.Name))
            
            features_df = pd.DataFrame(index=df.index)
            
            # 1. Price Action Pillar
            features_df = self._calculate_price_action_pillar(features_df=features_df, df=df)
            
            # 2. Momentum Pillar  
            features_df = self._calculate_momentum_pillar(features_df=features_df, df=df)
            
            # 3. Volume Pillar
            features_df = self._calculate_volume_pillar(features_df=features_df, df=df)
            
            # 4. Market Structure Pillar
            features_df = self._calculate_structure_pillar(features_df=features_df, df=df)
            
            # 5. Multi-Timeframe Pillar
            features_df = self._calculate_multi_timeframe_pillar(features_df=features_df, df=df, regime_data=regime_data)
            
            self.logger.info("{0} : calculated {1} enhanced features".format(self.Name, len(features_df.columns)))
            return features_df
            
        except Exception as e:
            self.logger.critical("{0} : enhanced features calculation error: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    # Internal methods at bottom in usage order
    def _setup_defaults(self):
        """Called from __init__ - setup default values"""
        self._default_periods = [5, 10, 20]

    #-----------------------------------------------------------------------------------------------
    def _calculate_price_action_pillar(self, features_df: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
        """Price-based trend and pattern analysis"""
        try:
            # EMA Alignment Strength
            sorted_ema_cols = self._get_sorted_ema_columns(df=df)
            if len(sorted_ema_cols) >= 2:
                alignment_strengths = []
                for i in range(len(df)):
                    ema_values = [df[col].iloc[i] for col in sorted_ema_cols]
                    _, strength = self._calculate_ema_alignment_strength(ema_values=ema_values)
                    alignment_strengths.append(strength)
                features_df['price_action_ema_alignment'] = alignment_strengths
            
            # Price Position vs Key MAs
            for period in [20, 50, 200]:
                if 'EMA_{0}'.format(period) in df.columns:
                    ma_column = 'EMA_{0}'.format(period)
                    price_vs_ma = (df['Close'] / df[ma_column]) - 1
                    features_df['price_action_vs_ema_{0}'.format(period)] = price_vs_ma
            
            # Volatility Normalized Price Movement
            volatility = df['Close'].pct_change().rolling(20).std()
            price_movement = df['Close'].pct_change(5)
            features_df['price_action_vol_normalized_move'] = (
                price_movement / volatility.replace(0, 0.0001)
            )
            
            return features_df
            
        except Exception as e:
            self.logger.critical("{0} : price action pillar error: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _calculate_momentum_pillar(self, features_df: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
        """Momentum oscillator analysis"""
        try:
            # RSI Momentum
            if 'RSI' in df.columns:
                # Normalize RSI to 0-1 range (0.5 = neutral)
                features_df['momentum_rsi_normalized'] = (df['RSI'] - 30) / (70 - 30)
                
                # RSI Trend
                features_df['momentum_rsi_trend'] = df['RSI'].diff(3) / 10
            
            # MACD Momentum
            if all(col in df.columns for col in ['MACD', 'MACD_signal']):
                macd_histogram = df['MACD'] - df['MACD_signal']
                features_df['momentum_macd_histogram'] = macd_histogram
                features_df['momentum_macd_trend'] = macd_histogram.diff(3)
            
            # Price Momentum
            features_df['momentum_price_roc_5'] = df['Close'].pct_change(5)
            features_df['momentum_price_roc_10'] = df['Close'].pct_change(10)
            
            # Momentum Convergence/Divergence
            if 'RSI' in df.columns:
                price_trend = df['Close'].pct_change(5)
                rsi_trend = df['RSI'].diff(5)
                features_df['momentum_rsi_divergence'] = (
                    np.sign(price_trend) != np.sign(rsi_trend)
                ).astype(int)
            
            return features_df
            
        except Exception as e:
            self.logger.critical("{0} : momentum pillar error: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _calculate_volume_pillar(self, features_df: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
        """Volume-based confirmation analysis"""
        try:
            if 'Volume' not in df.columns:
                return features_df
                
            # Volume Trend
            volume_ma = df['Volume'].rolling(20).mean()
            features_df['volume_trend_vs_ma'] = (df['Volume'] / volume_ma) - 1
            
            # Volume-Price Correlation
            price_change = df['Close'].pct_change()
            volume_change = df['Volume'].pct_change()
            features_df['volume_price_correlation_10'] = (
                price_change.rolling(10).corr(volume_change)
            )
            
            # OBV-based features
            if 'OBV' in df.columns:
                features_df['volume_obv_trend'] = df['OBV'].pct_change(5)
                features_df['volume_obv_vs_price'] = (
                    np.sign(df['OBV'].diff(5)) == np.sign(df['Close'].diff(5))
                ).astype(int)
            
            # VWAP Position
            if 'VWAP' in df.columns:
                features_df['volume_vwap_position'] = (df['Close'] / df['VWAP']) - 1
            
            return features_df
            
        except Exception as e:
            self.logger.critical("{0} : volume pillar error: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _calculate_structure_pillar(self, features_df: pd.DataFrame, df: pd.DataFrame) -> pd.DataFrame:
        """Market structure analysis"""
        try:
            # Higher Highs/Lower Lows analysis
            features_df['structure_higher_highs'] = self._detect_higher_highs(df=df)
            features_df['structure_higher_lows'] = self._detect_higher_lows(df=df)
            
            # Support/Resistance Proximity
            if all(col in df.columns for col in ['BB_upper', 'BB_lower']):
                bb_middle = (df['BB_upper'] + df['BB_lower']) / 2
                features_df['structure_bb_position'] = (
                    (df['Close'] - df['BB_lower']) / (df['BB_upper'] - df['BB_lower'])
                )
            
            # ATR-based volatility structure
            if 'ATR' in df.columns:
                features_df['structure_atr_position'] = (
                    (df['High'] - df['Low']) / df['ATR']
                )
            
            # Fractal-based structure
            features_df['structure_fractal_bullish'] = self._detect_bullish_fractals(df=df)
            features_df['structure_fractal_bearish'] = self._detect_bearish_fractals(df=df)
            
            return features_df
            
        except Exception as e:
            self.logger.critical("{0} : structure pillar error: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _calculate_multi_timeframe_pillar(self, features_df: pd.DataFrame, 
                                        df: pd.DataFrame, regime_data: pd.DataFrame) -> pd.DataFrame:
        """Multi-timeframe alignment analysis"""
        try:
            # Higher timeframe alignment
            features_df['multi_tf_higher_alignment'] = self._multi_timeframe_trend_confidence(df=df, timeframe='current_tf')
            
            # Regime consistency across lookback periods
            if 'composite_regime' in regime_data.columns:
                current_regime = regime_data['composite_regime'].iloc[-1]
                regime_consistency = (regime_data['composite_regime'] == current_regime).rolling(10).mean()
                features_df['multi_tf_regime_consistency'] = regime_consistency
            
            # Timeframe confluence scoring
            features_df['multi_tf_confluence_score'] = self._calculate_timeframe_confluence(df=df, regime_data=regime_data)
            
            return features_df
            
        except Exception as e:
            self.logger.critical("{0} : multi-timeframe pillar error: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    # Helper methods
    def _get_sorted_ema_columns(self, df: pd.DataFrame) -> list:
        """Get sorted EMA columns from dataframe"""
        ema_cols = [col for col in df.columns if col.startswith('EMA_')]
        return sorted(ema_cols, key=lambda x: int(x.split('_')[1]))

    #-----------------------------------------------------------------------------------------------
    def _calculate_ema_alignment_strength(self, ema_values: list) -> tuple:
        """Calculate EMA alignment and strength"""
        if len(ema_values) < 2:
            return 'neutral', 0.0
            
        # Check if all shorter EMAs > longer EMAs (bullish)
        bullish = all(ema_values[i] > ema_values[i+1] for i in range(len(ema_values)-1))
        
        # Check if all shorter EMAs < longer EMAs (bearish)
        bearish = all(ema_values[i] < ema_values[i+1] for i in range(len(ema_values)-1))
        
        # Calculate strength based on percentage differences
        if bullish:
            strength = sum((ema_values[i] - ema_values[i+1]) / ema_values[i+1] for i in range(len(ema_values)-1))
            return 'bullish', strength
        elif bearish:
            strength = sum((ema_values[i+1] - ema_values[i]) / ema_values[i] for i in range(len(ema_values)-1))
            return 'bearish', strength
        else:
            return 'neutral', 0.0

    #-----------------------------------------------------------------------------------------------
    def _detect_higher_highs(self, df: pd.DataFrame, period: int = 5) -> pd.Series:
        """Detect if making higher highs"""
        highs = df['High'].rolling(period)
        return (df['High'] > highs.max().shift(1)).astype(int)

    #-----------------------------------------------------------------------------------------------
    def _detect_higher_lows(self, df: pd.DataFrame, period: int = 5) -> pd.Series:
        """Detect if making higher lows"""
        lows = df['Low'].rolling(period)
        return (df['Low'] > lows.min().shift(1)).astype(int)

    #-----------------------------------------------------------------------------------------------
    def _detect_bullish_fractals(self, df: pd.DataFrame, period: int = 5) -> pd.Series:
        """Simplified bullish fractal detection"""
        return (
            (df['High'] > df['High'].shift(1)) & 
            (df['High'] > df['High'].shift(2)) &
            (df['High'] > df['High'].shift(-1)) &
            (df['High'] > df['High'].shift(-2))
        ).astype(int)

    #-----------------------------------------------------------------------------------------------
    def _detect_bearish_fractals(self, df: pd.DataFrame, period: int = 5) -> pd.Series:
        """Simplified bearish fractal detection"""
        return (
            (df['Low'] < df['Low'].shift(1)) & 
            (df['Low'] < df['Low'].shift(2)) &
            (df['Low'] < df['Low'].shift(-1)) &
            (df['Low'] < df['Low'].shift(-2))
        ).astype(int)

    #-----------------------------------------------------------------------------------------------
    def _multi_timeframe_trend_confidence(self, df: pd.DataFrame, timeframe: str) -> pd.Series:
        """Calculate multi-timeframe trend confidence (placeholder)"""
        # This would integrate with your actual multi-timeframe logic
        return pd.Series(0.5, index=df.index)

    #-----------------------------------------------------------------------------------------------
    def _calculate_timeframe_confluence(self, df: pd.DataFrame, regime_data: pd.DataFrame) -> pd.Series:
        """Calculate timeframe confluence score (placeholder)"""
        # This would integrate with your actual confluence logic
        return pd.Series(0.5, index=df.index)




#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser

    parser = argparseArgumentParser()
    parser.add_argument("--name", default="Pillars_features")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default="8000")
    parser.add_argument("--conf", default="C://Users//Ruzava//Desktop//backtest//backtest.cfg")
    parser.add_argument("--log_level", default="INFO")
    parser.add_argument("--ticker", default="AAPL", help="Ticker symbol to test")
    parser.add_argument("--timeframe", default="1d", help="Timeframe for analysis")
    parser.add_argument("--trading_style", default="day_trading", 
                       choices=["scalping", "day_trading", "swing_trading", "position_trading"],
                       help="Trading style for parameter selection")
    parser.add_argument("--asset_type", default="equity",
                       choices=["crypto", "forex", "equity", "default"],
                       help="Asset type for parameter selection")
    parser.add_argument("--start_date", default="2020-01-01", help="Start date for data")
    parser.add_argument("--end_date", default="2024-01-01", help="End date for data")
    args = parser.parse_args()

    print("{0} : starting regime detection test".format(PillarsCalculator.Name))


    # relative import
    from sys import path;path.extend("..")
    from toReplace import get_config_logger
    from src.data_loaders.yahoo_stock_loader import YahooStockLoader
    from src.calculators.TA_Lib_calculator import TALibCalculator
    from src.calculators.regime_detector import RegimeDetector

    # Initialize components
    config, logger = get_config_logger(config_path=args.conf)
    
    try:
        # Initialize data loader and get OHLCV data
        logger.info("{0} : loading data for {1}".format(PillarsCalculator.Name, args.ticker))
        
        # Initialize storage engine (you'll need to adjust this based on your setup)
        from src.backtest_storage import BacktestStorage
        arctic_connection = "lmdb://{0}".format(config.parser['BACKTEST']['ENGINE_STORAGE_URI'])
        store_engine = BacktestStorage(logger=logger, config=config, arctic_connection_string=arctic_connection)
        
        # Create data loader
        data_loader = YahooStockLoader(config=config, logger=logger, store_engine=store_engine)
        
        # Get OHLCV data
        ohlcv_data = data_loader.get_ohlcv_data(
            ticker=args.ticker,
            timeframe=args.timeframe,
            start_date=args.start_date,
            end_date=args.end_date
        )
        
        if ohlcv_data is None or ohlcv_data.empty:
            logger.error("{0} : no data retrieved for {1}".format(PillarsCalculator.Name, args.ticker))
            exit(1)
            
        logger.info("{0} : loaded {1} records for {2}".format(
            PillarsCalculator.Name, len(ohlcv_data), args.ticker))
        
        # Calculate technical indicators
        logger.info("{0} : calculating technical indicators".format(PillarsCalculator.Name))
        ta_calculator = TALibCalculator(config=config, logger=logger)
        
        ta_data = ta_calculator.calculate_indicators(
            df=ohlcv_data,
            ticker=args.ticker,
            trading_style=args.trading_style,
            asset_type=args.asset_type
        )
        
        if ta_data is None or ta_data.empty:
            logger.error("{0} : technical indicator calculation failed".format(PillarsCalculator.Name))
            exit(1)
            
        logger.info("{0} : calculated {1} technical indicators".format(
            PillarsCalculator.Name, ta_calculator.indicators_calculated))
        
        # Detect regimes
        logger.info("{0} : starting regime detection".format(PillarsCalculator.Name))
        regime_detector = RegimeDetector(config=config, logger=logger, name=args.name)
        
        regime_data = regime_detector.detect_regimes(
            df=ta_data,
            ticker=args.ticker,
            timeframe=args.timeframe,
            trading_style=args.trading_style,
            asset_type=args.asset_type
        )

        logger.info("{0} : calculated {1} regime indicators".format(
            PillarsCalculator.Name, ta_calculator.indicators_calculated))  

        pillars_calculator = PillarsCalculator(config=config, logger=logger, name=args.name)      

        pillars_data = pillars_calculator.calculate_pillars_features(
            df=ta_data,
            regime_data=regime_data
        )
        
        # Display results
        print("\n" + "="*80)
        print("REGIME DETECTION RESULTS")
        print("="*80)
        print(f"Ticker: {args.ticker}")
        print(f"Timeframe: {args.timeframe}")
        print(f"Trading Style: {args.trading_style}")
        print(f"Asset Type: {args.asset_type}")
        print(f"Period: {args.start_date} to {args.end_date}")
        print(f"Data Points: {len(regime_data)}")
        print("-"*80)
        
        # Show current regime info
        latest_data = regime_data.iloc[-1]
        print("CURRENT REGIME STATUS:")
        print(f"  Volatility Regime: {latest_data.get('volatility_regime', 'N/A')}")
        print(f"  Market Regime: {latest_data.get('market_regime', 'N/A')}")
        print(f"  Trend Strength: {latest_data.get('trend_strength', 'N/A')}")
        print(f"  Trend Direction: {latest_data.get('trend_direction', 'N/A')}")
        print(f"  Composite Regime: {latest_data.get('composite_regime', 'N/A')}")
        print(f"  Regime Confidence: {latest_data.get('regime_confidence', 'N/A'):.2f}")
        print(f"  Regime Complexity: {latest_data.get('regime_complexity', 'N/A')}")
        
        # Show regime distribution
        if 'composite_regime' in regime_data.columns:
            print("\nREGIME DISTRIBUTION:")
            regime_counts = regime_data['composite_regime'].value_counts()
            for regime, count in regime_counts.items():
                percentage = (count / len(regime_data)) * 100
                print(f"  {regime}: {count} ({percentage:.1f}%)")
        
        # Show parameter info
        print("\nACTIVE PARAMETERS:")
        for param, value in regime_detector.current_params.items():
            print(f"  {param}: {value}")
        
        # Show sample of recent regimes
        print(f"\nRECENT REGIME HISTORY (last 10 periods):")
        print(regime_data)
        
        # Save detailed results to CSV for analysis
        output_file = f"pillars_features_{args.ticker}_{args.timeframe}_{args.trading_style}.csv"
        pillars_data.to_csv(output_file)
        print(f"\nDetailed results saved to: {output_file}")
        
        # Generate regime transition analysis
        if 'composite_regime' in regime_data.columns:
            regime_changes = (regime_data['composite_regime'] != regime_data['composite_regime'].shift(1)).sum()
            print(f"\nREGIME TRANSITIONS: {regime_changes} changes detected")
            
            # Most common regime transitions
            regime_data['prev_regime'] = regime_data['composite_regime'].shift(1)
            transitions = regime_data[['prev_regime', 'composite_regime']].dropna()
            transition_counts = transitions.groupby(['prev_regime', 'composite_regime']).size().nlargest(5)
            
            if not transition_counts.empty:
                print("MOST COMMON TRANSITIONS:")
                for (prev, current), count in transition_counts.items():
                    print(f"  {prev} -> {current}: {count} times")
        
        print("\n" + "="*80)
        print("REGIME DETECTION TEST COMPLETED SUCCESSFULLY")
        print("="*80)
        
    except ImportError as e:
        logger.critical("{0} : required module not found -> {1}".format(PillarsCalculator.Name, str(e)))
        exit(1)
    except Exception as e:
        logger.critical("{0} : test failed -> {1}".format(PillarsCalculator.Name, str(e)))
        exit(1)