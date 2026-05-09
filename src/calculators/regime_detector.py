#!/usr/bin/env python
# coding:utf-8
"""
ESSENTIAL PROCESS:
    Advanced Market Regime Detection System. Categorizes market states 
    into actionable clusters (Bullish/Bearish/Neutral) using statistical multi-pillar analysis.

DATA FLOW:
    1. Receives OHLCV price series.
    2. Calculates independent Pillars (Trend, Volatility, Stationarity).
    3. Merges pillar scores into a Composite Market State.
    4. Provides confidence metrics and transition probabilities.

KEY PARAMETERS:
    - TIMEFRAME_MULTIPLIERS: Adjusts lookback sensitivity for different intervals.
    - REGIME_PARAMETERS: Dynamic thresholds loaded from JSON or Database.
"""

from typing import Optional, Dict, Any, List, Tuple

from os.path import join as osPathJoin, exists as osPathExists, dirname as osPathDirname
from os import listdir as osListdir
from json import load as jsonLoad, loads as jsonLoads, dumps as jsonDumps

import pandas as pd
import numpy as np
from psycopg2 import connect as psycopg2Connect



class RegimeDetector:
    """
    Enhanced Market Regime Detection System with Volume Confirmation and Multi-Timeframe Analysis
    
    This class provides comprehensive market regime detection using multiple methodologies:
    - Volatility-based regimes (short, medium, long-term volatility analysis)
    - Stationarity and mean-reversion regimes (Bollinger Bands, price vs MA)
    - Trend strength and direction regimes (ADX, moving average alignment with volume confirmation)
    - Multi-timeframe trend confirmation
    - Composite market state combining all regime types
    
    The detector helps identify different market conditions (trending, ranging, high/low volatility)
    which can be used for regime-aware trading strategies and risk management.
    
    Attributes:
        config (Dict): Configuration dictionary containing parameters
        logger (logging.Logger): Logger instance for tracking operations
        Name (str): Class identifier for logging purposes
    """
    Name = "RegimeDetector"

    #-----------------------------------------------------------------------------------------------
    # Class properties for dynamic parameter scaling
    REGIME_PARAMETERS = {
        'scalping': {
            'crypto': {
                'vol_lookback': 20,
                'stationarity_lookback': 15,
                'vol_zscore_high': 1.5,
                'vol_zscore_low': -1.0,
                'trend_threshold_strong': 30,
                'trend_threshold_weak': 10,
                'bb_overbought': 0.85,
                'bb_oversold': 0.15,
                'price_deviation_high': 0.03,
                'price_deviation_low': 0.01,
                'volume_lookback': 10,
                'regime_persistence': 3
            },
            'forex': {
                'vol_lookback': 25,
                'stationarity_lookback': 20,
                'vol_zscore_high': 1.3,
                'vol_zscore_low': -1.2,
                'trend_threshold_strong': 25,
                'trend_threshold_weak': 12,
                'bb_overbought': 0.80,
                'bb_oversold': 0.20,
                'price_deviation_high': 0.02,
                'price_deviation_low': 0.008,
                'volume_lookback': 15
            },
            'equity': {
                'vol_lookback': 30,
                'stationarity_lookback': 25,
                'vol_zscore_high': 1.4,
                'vol_zscore_low': -1.1,
                'trend_threshold_strong': 28,
                'trend_threshold_weak': 15,
                'bb_overbought': 0.82,
                'bb_oversold': 0.18,
                'price_deviation_high': 0.025,
                'price_deviation_low': 0.012,
                'volume_lookback': 20
            },
            'default': {
                'vol_lookback': 25,
                'stationarity_lookback': 20,
                'vol_zscore_high': 1.4,
                'vol_zscore_low': -1.1,
                'trend_threshold_strong': 25,
                'trend_threshold_weak': 12,
                'bb_overbought': 0.80,
                'bb_oversold': 0.20,
                'price_deviation_high': 0.025,
                'price_deviation_low': 0.01,
                'volume_lookback': 15
            }
        },
        'day_trading': {
            'crypto': {
                'vol_lookback': 63,
                'stationarity_lookback': 50,
                'vol_zscore_high': 1.2,
                'vol_zscore_low': -1.0,
                'trend_threshold_strong': 25,
                'trend_threshold_weak': 15,
                'bb_overbought': 0.80,
                'bb_oversold': 0.20,
                'price_deviation_high': 0.05,
                'price_deviation_low': 0.02,
                'volume_lookback': 30,
                'regime_persistence': 5
            },
            'forex': {
                'vol_lookback': 50,
                'stationarity_lookback': 40,
                'vol_zscore_high': 1.0,
                'vol_zscore_low': -1.0,
                'trend_threshold_strong': 20,
                'trend_threshold_weak': 10,
                'bb_overbought': 0.75,
                'bb_oversold': 0.25,
                'price_deviation_high': 0.04,
                'price_deviation_low': 0.015,
                'volume_lookback': 25
            },
            'equity': {
                'vol_lookback': 60,
                'stationarity_lookback': 45,
                'vol_zscore_high': 1.1,
                'vol_zscore_low': -0.9,
                'trend_threshold_strong': 22,
                'trend_threshold_weak': 12,
                'bb_overbought': 0.78,
                'bb_oversold': 0.22,
                'price_deviation_high': 0.045,
                'price_deviation_low': 0.018,
                'volume_lookback': 30
            },
            'default': {
                'vol_lookback': 55,
                'stationarity_lookback': 45,
                'vol_zscore_high': 1.0,
                'vol_zscore_low': -1.0,
                'trend_threshold_strong': 20,
                'trend_threshold_weak': 10,
                'bb_overbought': 0.80,
                'bb_oversold': 0.20,
                'price_deviation_high': 0.05,
                'price_deviation_low': 0.02,
                'volume_lookback': 25
            }
        },
        'swing_trading': {
            'default': {
                'vol_lookback': 126,
                'stationarity_lookback': 100,
                'vol_zscore_high': 0.8,
                'vol_zscore_low': -0.8,
                'trend_threshold_strong': 18,
                'trend_threshold_weak': 8,
                'bb_overbought': 0.70,
                'bb_oversold': 0.30,
                'price_deviation_high': 0.08,
                'price_deviation_low': 0.03,
                'volume_lookback': 50,
                'regime_persistence': 8
            }
        },
        'position_trading': {
            'default': {
                'vol_lookback': 252,
                'stationarity_lookback': 200,
                'vol_zscore_high': 0.6,
                'vol_zscore_low': -0.6,
                'trend_threshold_strong': 15,
                'trend_threshold_weak': 5,
                'bb_overbought': 0.65,
                'bb_oversold': 0.35,
                'price_deviation_high': 0.12,
                'price_deviation_low': 0.05,
                'volume_lookback': 100,
                'regime_persistence': 10
            }
        }
    }

    TIMEFRAME_MULTIPLIERS = {
        '1m': 0.1, '2m': 0.15, '5m': 0.25, '15m': 0.4, '30m': 0.6,
        '1h': 1.0, '2h': 1.3, '4h': 1.6, '6h': 1.8, '8h': 2.0,
        '12h': 2.2, '1d': 2.5, '3d': 3.0, '1w': 4.0, '1M': 6.0
    }

    #-----------------------------------------------------------------------------------------------
    # -----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, name: Optional[str] = None):
        """
        Initialize the RegimeDetector.
        """
        self.config = config
        self.logger = logger
        if not name is None: self.Name = name
        
        self.current_params = {}
        self.regime_confidence = {}
        
        # Ensure database table exists and load parameters
        self._ensure_table_exists()
        self.REGIME_PARAMETERS = self._load_parameters()
        
        self.logger.info("{0} : regime detector initialization done...".format(self.Name))

    # -----------------------------------------------------------------------------------------------



    #-----------------------------------------------------------------------------------------------
    def _ensure_table_exists(self) -> None:
        """Create the regime_detector_parameters table if it doesn't exist"""
        try:
            connection = psycopg2Connect(
                host=self.config.DB_SERVER,
                database=self.config.DB_MAIN,
                user=self.config.DB_USER,
                password=self.config.DB_PASSWORD
            )
            
            cursor = connection.cursor()
            
            # Create schema if it doesn't exist
            cursor.execute("CREATE SCHEMA IF NOT EXISTS backtest")
            
            # Create table if it doesn't exist
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS backtest.regime_detector_parameters (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(50) NOT NULL,
                    trading_style VARCHAR(50) NOT NULL,
                    asset_type VARCHAR(50) NOT NULL,
                    parameters JSONB NOT NULL,
                    description TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(trading_style, asset_type)
                )
            """)
            
            # Create indexes if they don't exist
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_regime_params_style_asset 
                ON backtest.regime_detector_parameters(trading_style, asset_type)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_regime_params_json 
                ON backtest.regime_detector_parameters USING GIN (parameters)
            """)
            
            connection.commit()
            cursor.close()
            connection.close()
            
            self.logger.info("{0} : ensured backtest.regime_detector_parameters table exists".format(self.Name))
            
        except Exception as e:
            self.logger.error("{0} : error creating table -> {1}".format(self.Name, str(e)))

    #-----------------------------------------------------------------------------------------------
    def _load_parameters(self) -> Dict:
        """Load parameters from JSON config files and merge with database parameters"""
        try:
            # First load from database
            db_params = self._load_parameters_from_db()
            
            # Then load and merge JSON config files (and save them to database)
            json_params = self._load_parameters_from_json()
            
            # Merge parameters (JSON configs override database defaults)
            merged_params = self._merge_parameters(db_params, json_params)
            
            self.logger.info("{0} : successfully loaded parameters from database and JSON configs".format(self.Name))
            return merged_params
            
        except Exception as e:
            self.logger.error("{0} : unable to load parameters -> {1}".format(self.Name, str(e)))
            self.logger.error("{0} : using default parameters only".format(self.Name))
            return self.REGIME_PARAMETERS

    #-----------------------------------------------------------------------------------------------
    def _load_parameters_from_json(self) -> Dict:
        """Load parameters from JSON config files and save them to database"""
        json_params = {}
        
        try:
            # Determine project root and config path
            project_root = osPathDirname(osPathDirname(osPathDirname(__file__)))
            config_dir = osPathJoin(project_root, "config", "regime_detector")
            
            if not osPathExists(config_dir):
                self.logger.warning("{0} : JSON config directory not found: {1}".format(self.Name, config_dir))
                return {}
            
            # Load all JSON files in the config directory
            json_files = [f for f in osListdir(config_dir) if f.endswith('.json')]
            
            for json_file in json_files:
                file_path = osPathJoin(config_dir, json_file)
                try:
                    with open(file_path, 'r') as f:
                        config_data = jsonLoad(f)
                    
                    # Validate required fields
                    if not all(key in config_data for key in ['name', 'trading_style', 'asset_type']):
                        self.logger.warning("{0} : skipping invalid JSON config '{1}' - missing required fields".format(
                            self.Name, json_file))
                        continue
                    
                    name = config_data['name']
                    trading_style = config_data['trading_style']
                    asset_type = config_data['asset_type']
                    parameters = config_data.get('parameters', {})
                    description = config_data.get('description', 'Custom parameters from JSON config')
                    
                    # Save to database
                    self._save_parameters_to_db(name, trading_style, asset_type, parameters, description)
                    
                    # Initialize structure if needed
                    if trading_style not in json_params:
                        json_params[trading_style] = {}
                    
                    # Store parameters
                    json_params[trading_style][asset_type] = parameters
                    self.logger.info("{0} : loaded and saved JSON config '{1}' for {2}/{3}".format(
                        self.Name, name, trading_style, asset_type))
                        
                except Exception as e:
                    self.logger.error("{0} : error loading JSON config '{1}' -> {2}".format(
                        self.Name, json_file, str(e)))
            
            self.logger.info("{0} : loaded and saved {1} JSON config files to database".format(self.Name, len(json_files)))
            return json_params
            
        except Exception as e:
            self.logger.error("{0} : error loading JSON parameters -> {1}".format(self.Name, str(e)))
            return {}

    #-----------------------------------------------------------------------------------------------
    def _save_parameters_to_db(self, name: str, trading_style: str, asset_type: str, 
                              parameters: Dict, description: str) -> bool:
        """Save parameters to database, only insert new records"""
        try:
            connection = psycopg2Connect(
                host=self.config.DB_SERVER,
                database=self.config.DB_MAIN,
                user=self.config.DB_USER,
                password=self.config.DB_PASSWORD
            )
            
            cursor = connection.cursor()
            
            # Check if parameters already exist for this trading_style/asset_type
            cursor.execute("""
                SELECT id, name FROM backtest.regime_detector_parameters 
                WHERE trading_style = %s AND asset_type = %s
            """, (trading_style, asset_type))
            
            existing_record = cursor.fetchone()
            
            if existing_record:
                # Log warning and do NOT update existing record
                existing_id, existing_name = existing_record
                self.logger.warning("{0} : parameters already exist for {1}/{2} (ID: {3}, Name: '{4}') - skipping save".format(
                    self.Name, trading_style, asset_type, existing_id, existing_name))
                cursor.close()
                connection.close()
                return False
            else:
                # Insert new record
                cursor.execute("""
                    INSERT INTO backtest.regime_detector_parameters 
                    (name, trading_style, asset_type, parameters, description)
                    VALUES (%s, %s, %s, %s, %s)
                """, (name, trading_style, asset_type, jsonDumps(parameters), description))
                connection.commit()
                self.logger.info("{0} : created new parameters '{1}' for {2}/{3}".format(
                    self.Name, name, trading_style, asset_type))
                
                cursor.close()
                connection.close()
                return True
                
        except Exception as e:
            self.logger.error("{0} : error saving parameters to database for {1}/{2} -> {3}".format(
                self.Name, trading_style, asset_type, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    def save_custom_parameters(self, name: str, trading_style: str, asset_type: str, 
                              parameters: Dict, description: str = "Custom parameters") -> bool:
        """Public method to save custom parameters to database"""
        try:
            success = self._save_parameters_to_db(name, trading_style, asset_type, parameters, description)
            if success:
                # Update the in-memory parameter dictionary
                if trading_style not in self.REGIME_PARAMETERS:
                    self.REGIME_PARAMETERS[trading_style] = {}
                self.REGIME_PARAMETERS[trading_style][asset_type] = parameters
                self.logger.info("{0} : successfully saved custom parameters '{1}' for {2}/{3}".format(
                    self.Name, name, trading_style, asset_type))
            return success
        except Exception as e:
            self.logger.error("{0} : error saving custom parameters -> {1}".format(self.Name, str(e)))
            return False

    #-----------------------------------------------------------------------------------------------
    def get_available_parameters(self) -> Dict[str, List[str]]:
        """Get available trading styles and asset types"""
        available = {}
        for style in self.REGIME_PARAMETERS:
            available[style] = list(self.REGIME_PARAMETERS[style].keys())
        return available

    #-----------------------------------------------------------------------------------------------
    def _merge_parameters(self, db_params: Dict, json_params: Dict) -> Dict:
        """Merge database parameters with JSON config parameters (JSON overrides DB)"""
        merged = db_params.copy()
        
        for trading_style, asset_types in json_params.items():
            if trading_style not in merged:
                merged[trading_style] = {}
            
            for asset_type, params in asset_types.items():
                if asset_type in merged[trading_style]:
                    # Merge individual parameters (JSON overrides DB)
                    merged[trading_style][asset_type].update(params)
                else:
                    # Add new asset type
                    merged[trading_style][asset_type] = params
        
        return merged

    #-----------------------------------------------------------------------------------------------
    def _load_parameters_from_db(self) -> Dict:
        """Load parameters from PostgreSQL database with new schema"""
        try:
            connection = psycopg2Connect(
                host=self.config.DB_SERVER,
                database=self.config.DB_MAIN,
                user=self.config.DB_USER,
                password=self.config.DB_PASSWORD
            )
            
            cursor = connection.cursor()
            cursor.execute("""
                SELECT trading_style, asset_type, parameters 
                FROM backtest.regime_detector_parameters 
                ORDER BY trading_style, asset_type
            """)
            
            parameters = {}
            for row in cursor.fetchall():
                trading_style, asset_type, params_json = row
                
                if trading_style not in parameters:
                    parameters[trading_style] = {}
                
                # Load JSON parameters from database
                try:
                    params_dict = jsonLoads(params_json)
                    parameters[trading_style][asset_type] = params_dict
                except Exception as e:
                    self.logger.warning("{0} : invalid JSON in database for {1}/{2} -> {3}".format(
                        self.Name, trading_style, asset_type, str(e)))
                    continue
            
            cursor.close()
            connection.close()
            
            self.logger.info("{0} : loaded parameters from backtest.regime_detector_parameters table".format(self.Name))
            return parameters
        
        except Exception as e:
            self.logger.warning("{0} : unable to load parameters from database -> {1}".format(self.Name, str(e)))
            self.logger.info("{0} : using default parameters".format(self.Name))
            return self.REGIME_PARAMETERS

    #-----------------------------------------------------------------------------------------------
    def detect_regimes(self, df: pd.DataFrame, ticker: str, timeframe: str,
                      trading_style: str, asset_type: str) -> pd.DataFrame:
        """
        Enhanced regime detection with multiple methods and volume confirmation.
        
        Applies multiple layers of regime detection:
        1. Volatility-based regimes
        2. Stationarity-based regimes  
        3. Trend strength regimes with volume confirmation
        4. Multi-timeframe trend alignment
        5. Composite market state
        
        Args:
            df: DataFrame with OHLCV data and TA-Lib indicators
            ticker: Ticker symbol for logging
            timeframe: Chart timeframe
            trading_style: Trading style for parameter selection
            asset_type: Asset type for parameter selection
            
        Returns:
            pd.DataFrame: Original DataFrame augmented with regime columns
        """
        try:
            self.logger.info("{0} : starting regime detection for {1} ({2}) on {3} timeframe".format(
                self.Name, ticker, asset_type, timeframe))
            
            # Validate input data
            if df.empty or 'Close' not in df.columns:
                self.logger.critical("{0} : empty dataframe or missing Close column".format(self.Name))
                self.logger.critical("{0} : critical error, exiting...".format(self.Name))
                exit(1)
            
            # Get scaled parameters
            self.current_params = self._get_scaled_parameters(timeframe, trading_style, asset_type)
            
            df_result = df.copy()
            returns = df_result['Close'].pct_change().dropna()
            if returns.empty:
                self.logger.critical("{0} : error while trying to detect regime, no price change (abnormal dataframe)...".format(self.Name))
                self.logger.critical("{0} : critical error, exiting...".format(self.Name))
                exit(1)

            # 1. Volatility-based regimes
            self.logger.info("{0} : starting calculation on volatility regimes...".format(self.Name))
            df = self._volatility_regimes(df=df)
            if df is None:
                self.logger.critical("{0} : error while trying to calculate volatility regimes...".format(self.Name))
                self.logger.critical("{0} : critical error, exiting...".format(self.Name))
                exit(1)
            
            # 2. Stationarity-based regimes
            self.logger.info("{0} : starting calculation on stationarity regimes...".format(self.Name))
            df = self._stationarity_regimes(df=df)
            if df is None:
                self.logger.critical("{0} : error while trying to calculate stationarity regimes...".format(self.Name))
                self.logger.critical("{0} : critical error, exiting...".format(self.Name))
                exit(1)
            self.logger.info("{0} : stationarity regimes calculation done successfully !".format(self.Name))              
            
            # 3. Trend strength regimes
            self.logger.info("{0} : starting calculation on trend regimes...".format(self.Name))
            df = self._trend_regimes(df=df)
            if df is None:
                self.logger.critical("{0} : error while trying to calculate trend regimes...".format(self.Name))
                self.logger.critical("{0} : critical error, exiting...".format(self.Name))
                exit(1)
            self.logger.info("{0} : trend regimes calculation done successfully !".format(self.Name))                
            
            # 3.5 Trend Pillar Scoring (NEW)
            df = self.calculate_trend_pillar_score(df)

            # 4. Multi-timeframe confirmation
            self.logger.info("{0} : starting multi-timeframe analysis...".format(self.Name))
            df['multi_timeframe_confidence'] = self._multi_timeframe_trend_confidence(df, timeframe)
            self.logger.info("{0} : multi-timeframe analysis done successfully !".format(self.Name))
            
            # 5. Market state composite
            self.logger.info("{0} : starting calculation on composite market state...".format(self.Name))
            df = self._composite_market_state(df=df)
            if df is None:
                self.logger.critical("{0} : error while trying to calculate composite market state...".format(self.Name))
                self.logger.critical("{0} : critical error, exiting...".format(self.Name))
                exit(1)
            
            # Apply Regime Persistence Filter (NEW)
            persistence = self.current_params.get('regime_persistence', 3)
            if persistence > 1:
                self.logger.info("{0} : applying regime persistence filter (window={1})".format(self.Name, persistence))
                # Note: .apply on categorical/strings in rolling is tricky in newer pandas.
                # Use a safer approach for categorical persistence by iterating through the values.
                regimes = df['composite_regime'].values
                stable_regimes = regimes.copy()
                for i in range(persistence, len(regimes)):
                    window = regimes[i-persistence+1:i+1]
                    # Find mode (most frequent regime in window)
                    counts = {}
                    for r in window:
                        counts[r] = counts.get(r, 0) + 1
                    mode_regime = max(counts, key=counts.get)
                    stable_regimes[i] = mode_regime
                df['composite_regime'] = stable_regimes

            self.logger.info("{0} : composite market state calculation done successfully !".format(self.Name))
            
            # Calculate regime confidence scores
            df = self._calculate_regime_confidence(df=df)
            
            # Log regime distribution
            if 'composite_regime' in df.columns:
                regime_counts = df['composite_regime'].value_counts()
                self.logger.info("{0} : regime distribution - {1}".format(self.Name, regime_counts.to_dict()))
            
            self.logger.info("{0} : regime detection has been completed successfully !".format(self.Name))
            return df
            
        except Exception as e:
            self.logger.critical("{0} : error while trying to detect regimes: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _get_scaled_parameters(self, timeframe: str, trading_style: str, asset_type: str) -> Dict[str, Any]:
        """Get dynamically scaled parameters based on timeframe and asset type"""
        try:
            # Get base parameters
            if trading_style not in self.REGIME_PARAMETERS:
                self.logger.warning("{0} : trading style '{1}' not found, using day_trading".format(
                    self.Name, trading_style))
                trading_style = 'day_trading'
            
            style_params = self.REGIME_PARAMETERS[trading_style]
            if asset_type not in style_params:
                self.logger.warning("{0} : asset type '{1}' not found, using default".format(
                    self.Name, asset_type))
                asset_type = 'default'
            
            base_params = style_params[asset_type]
            
            # Apply timeframe multiplier
            multiplier = self.TIMEFRAME_MULTIPLIERS.get(timeframe, 1.0)
            scaled_params = {}
            
            for key, value in base_params.items():
                if 'lookback' in key or 'period' in key or 'threshold' in key:
                    # Scale lookback periods and thresholds
                    scaled_params[key] = int(value * multiplier)
                elif 'zscore' in key or 'deviation' in key:
                    # Adjust sensitivity parameters
                    scaled_params[key] = value * (1.0 / multiplier) if multiplier > 0 else value
                else:
                    scaled_params[key] = value
            
            self.logger.debug("{0} : parameters scaled with multiplier {1:.2f}".format(self.Name, multiplier))
            return scaled_params
            
        except Exception as e:
            self.logger.error("{0} : parameter scaling error: {1}".format(self.Name, str(e)))
            return self.REGIME_PARAMETERS['day_trading']['default']

    #-----------------------------------------------------------------------------------------------
    def _volatility_regimes(self, df: pd.DataFrame) -> pd.DataFrame:
        """Enhanced volatility regime detection"""
        try:
            lookback = self.current_params['vol_lookback']
            vol_zscore_high = self.current_params['vol_zscore_high']
            vol_zscore_low = self.current_params['vol_zscore_low']

            # Calculate cumulative rolling window requirements
            historical_lookback = min(lookback * 4, len(df))
            total_warmup_periods = (lookback - 1) + (historical_lookback - 1)

            # Check if we have enough data
            if len(df) <= total_warmup_periods:
                err = "insufficient data: Need {0} points, have {1}".format(total_warmup_periods + 1, len(df))
                self.logger.warning("{0} : error while trying to calculate volatility regime : {1}".format(self.Name, err))
                # Add default columns to prevent downstream crashes
                df['volatility_regime'] = 'ranging_neutral'
                df['volatility_regime_confidence'] = 0.5
                return df



            
            # Current volatility
            current_volatility = df["Close"].rolling(lookback).std()
            
            # Historical context (use longer period for comparison)
            historical_vol_mean = current_volatility.rolling(historical_lookback).mean()
            historical_vol_std = current_volatility.rolling(historical_lookback).std()
            
            # Volatility Z-score with error handling
            df['volatility_zscore'] = vol_zscore = np.where(
                historical_vol_std > 0,
                (current_volatility - historical_vol_mean) / historical_vol_std,
                0
            )

            # Calculate confidence
            confidence_denominator = max(vol_zscore_high, abs(vol_zscore_low))
            df['volatility_regime_confidence'] = np.where(
                vol_zscore > 0,
                np.abs(vol_zscore / confidence_denominator),
                0
            )

            # Classify regimes based on statistical significance
            df['volatility_regime'] = np.select([
                vol_zscore > vol_zscore_high,
                vol_zscore < vol_zscore_low,  
            ], [
                'high_volatility',
                'low_volatility',
            ], default='normal_volatility') 
            
            self.logger.info("{0} : volatility regimes calculated - Z-score range: {1:.2f} to {2:.2f}".format(
                self.Name, np.nanmin(vol_zscore), np.nanmax(vol_zscore)))          
            return df
            
        except Exception as e:
            self.logger.critical("{0} : error while trying to calculate volatility regime : {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)
    
    #-----------------------------------------------------------------------------------------------
    def _stationarity_regimes(self, df: pd.DataFrame) -> pd.DataFrame:
        """Enhanced stationarity detection with dynamic parameters"""
        try:
            lookback = self.current_params['stationarity_lookback']
            price_deviation_high = self.current_params['price_deviation_high']
            price_deviation_low = self.current_params['price_deviation_low']
            bb_overbought = self.current_params['bb_overbought']
            bb_oversold = self.current_params['bb_oversold']
            
            # Price relative to dynamic moving averages
            ma_periods = [lookback // 4, lookback // 2, lookback]  # Short, medium, long
            for period in ma_periods:
                if period >= 5:  # Ensure minimum period
                    ma_col = f'SMA_{period}'
                    df[ma_col] = df['Close'].rolling(period).mean()
                    df[f'price_vs_ma_{period}'] = (df['Close'] / df[ma_col]) - 1.0  # Percentage deviation
            
            # Bollinger Band position with dynamic thresholds
            if all(col in df.columns for col in ['BB_upper', 'BB_lower']):
                bb_width = df['BB_upper'] - df['BB_lower']
                bb_position = np.where(
                    bb_width > 0,
                    (df['Close'] - df['BB_lower']) / bb_width,
                    0.5
                )
                df['bb_regime'] = np.select(
                    [bb_position > bb_overbought, bb_position < bb_oversold],
                    ['overbought', 'oversold'],
                    default='neutral'
                )
                df['bb_position'] = bb_position
            
            # Trend vs Range detection using medium-term MA
            medium_ma_deviation = abs(df[f'price_vs_ma_{ma_periods[1]}']) if f'price_vs_ma_{ma_periods[1]}' in df.columns else 0
            df['market_regime'] = np.select(
                [medium_ma_deviation > price_deviation_high, medium_ma_deviation < price_deviation_low],
                ['trending', 'ranging'],
                default='normal'
            )
            return df
            
        except Exception as e:
            self.logger.critical("{0} : error in stationarity regime calculation: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _get_sorted_ema_columns(self, df: pd.DataFrame) -> List[str]:
        """Extract and sort EMA columns by their period numerically"""
        ema_columns = [col for col in df.columns if col.startswith('EMA_')]
        
        # Extract periods and sort numerically
        ema_periods = []
        for col in ema_columns:
            try:
                period = int(col.split('_')[1])
                ema_periods.append((period, col))
            except (IndexError, ValueError):
                continue
        
        # Sort by period (ascending: fastest EMA first)
        ema_periods.sort(key=lambda x: x[0])
        return [col for period, col in ema_periods]

    #-----------------------------------------------------------------------------------------------
    def _calculate_ema_alignment_strength(self, ema_values: List[float]) -> Tuple[str, float]:
        """Calculate both direction and strength of EMA alignment"""
        if len(ema_values) < 2:
            return 'neutral', 0.0
        
        # Calculate alignment scores
        bullish_score = 0.0
        bearish_score = 0.0
        
        for i in range(len(ema_values) - 1):
            diff = ema_values[i] - ema_values[i + 1]  # faster - slower EMA
            if diff > 0:
                bullish_score += diff / ema_values[i + 1]  # normalized difference
            else:
                bearish_score += abs(diff) / ema_values[i + 1]
        
        # Determine direction and confidence
        total_pairs = len(ema_values) - 1
        avg_bullish = bullish_score / total_pairs if total_pairs > 0 else 0
        avg_bearish = bearish_score / total_pairs if total_pairs > 0 else 0
        
        if avg_bullish > avg_bearish and avg_bullish > 0.001:  # 0.1% threshold
            return 'bullish', min(avg_bullish * 100, 1.0)  # cap at 1.0
        elif avg_bearish > avg_bullish and avg_bearish > 0.001:
            return 'bearish', min(avg_bearish * 100, 1.0)
        else:
            return 'neutral', 0.0

    #-----------------------------------------------------------------------------------------------
    def calculate_trend_pillar_score(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate trend confidence from multiple independent methods as recommended"""
        try:
            self.logger.info("{0} : calculating trend pillar scores...".format(self.Name))
            
            # 1. Price Action Pillar (EMA Alignment)
            df['pillar_price_action'] = self._price_based_trend(df)
            
            # 2. Momentum Pillar (RSI / MACD)
            df['pillar_momentum'] = self._momentum_based_trend(df)
            
            # 3. Volume Pillar (OBV / MFI / Confirmation) 
            df['pillar_volume'] = self._volume_confirmed_trend(df)
            
            # 4. Market Structure Pillar (Higher Highs/Lows)
            df['pillar_market_structure'] = self._structure_based_trend(df)
            
            # Calculate aggregate trend confidence (0.0 to 1.0)
            pillars = ['pillar_price_action', 'pillar_momentum', 'pillar_volume', 'pillar_market_structure']
            df['trend_pillar_score'] = df[pillars].mean(axis=1)
            
            return df
        except Exception as e:
            self.logger.error("{0} : error in trend pillar score calculation: {1}".format(self.Name, str(e)))
            df['trend_pillar_score'] = 0.5
            return df

    #-----------------------------------------------------------------------------------------------
    def _price_based_trend(self, df: pd.DataFrame) -> pd.Series:
        """Calculate trend confidence from EMA alignment and price relative to MAs"""
        try:
            sorted_ema_cols = [col for col in df.columns if col.startswith('EMA_')]
            if not sorted_ema_cols:
                return pd.Series(0.5, index=df.index)
                
            # Re-use existing alignment strength logic but normalize to 0-1
            # Current logic already calculates trend_direction and ema_alignment_strength
            # We want: 1.0 (Strong Bullish), 0.5 (Neutral), 0.0 (Strong Bearish)
            
            alignment_score = pd.Series(0.5, index=df.index)
            if 'trend_direction' in df.columns and 'ema_alignment_strength' in df.columns:
                alignment_score = np.where(
                    df['trend_direction'] == 'bullish',
                    0.5 + (df['ema_alignment_strength'] * 0.5),
                    np.where(
                        df['trend_direction'] == 'bearish',
                        0.5 - (df['ema_alignment_strength'] * 0.5),
                        0.5
                    )
                )
            
            return pd.Series(alignment_score, index=df.index)
        except Exception:
            return pd.Series(0.5, index=df.index)

    #-----------------------------------------------------------------------------------------------
    def _momentum_based_trend(self, df: pd.DataFrame) -> pd.Series:
        """Calculate trend confidence from RSI and MACD"""
        try:
            scores = pd.Series(0.5, index=df.index)
            
            # RSI Component (Normalized 0 to 1)
            rsi_score = 0.5
            if 'RSI' in df.columns:
                rsi_score = df['RSI'] / 100.0
            
            # MACD Component
            macd_score = 0.5
            if all(col in df.columns for col in ['MACD', 'MACD_signal']):
                # Normalized MACD crossover: 1.0 if MACD >> Signal, 0.0 if MACD << Signal
                macd_diff = df['MACD'] - df['MACD_signal']
                macd_diff_std = macd_diff.rolling(50).std()
                macd_score = 0.5 + (macd_diff / (3 * macd_diff_std.replace(0, 1))) * 0.5
                macd_score = np.clip(macd_score, 0, 1)
            
            # Combine RSI and MACD
            return (rsi_score + macd_score) / 2
        except Exception:
            return pd.Series(0.5, index=df.index)

    #-----------------------------------------------------------------------------------------------
    def _structure_based_trend(self, df: pd.DataFrame, lookback: int = 20) -> pd.Series:
        """Calculate trend confidence from Higher Highs / Lower Lows"""
        try:
            # Check for higher highs and higher lows in recent window
            recent_highs = df['High'].rolling(lookback).max()
            recent_lows = df['Low'].rolling(lookback).min()
            
            # Trend in the highs/lows themselves
            high_trend = np.where(recent_highs > recent_highs.shift(lookback//2), 1, -1)
            low_trend = np.where(recent_lows > recent_lows.shift(lookback//2), 1, -1)
            
            # Average direction: 1 (Bullish Structure), -1 (Bearish structure)
            structure_dir = (high_trend + low_trend) / 2
            
            # Map -1..1 to 0..1
            score = (structure_dir + 1) / 2
            return pd.Series(score, index=df.index).fillna(0.5)
        except Exception:
            return pd.Series(0.5, index=df.index)

    #-----------------------------------------------------------------------------------------------
    def _volume_confirmed_trend(self, df: pd.DataFrame) -> pd.Series:
        """Enhanced volume trend confirmation using OBV and MFI as recommended"""
        if 'Volume' not in df.columns:
            return pd.Series(0.5, index=df.index)
        
        lookback = self.current_params.get('volume_lookback', 20)
        
        # 1. OBV Alignment
        obv_score = 0.5
        if 'OBV' in df.columns:
            # Check if OBV is trending in same direction as price
            price_roc = df['Close'].pct_change(lookback)
            obv_roc = df['OBV'].pct_change(lookback)
            # If both up or both down, confirmation is high (0.8), if diverging, low (0.2)
            obv_score = np.where(
                np.sign(price_roc) == np.sign(obv_roc),
                0.8, 
                np.where(abs(price_roc) < 0.005, 0.5, 0.2)
            )
            
        # 2. MFI Assessment
        mfi_score = 0.5
        if 'MFI' in df.columns:
            mfi_score = df['MFI'] / 100.0
            
        # Combine OBV confidence and MFI state
        confirmation = (pd.Series(obv_score, index=df.index) + mfi_score) / 2
        return confirmation.fillna(0.5)

    #-----------------------------------------------------------------------------------------------
    def _multi_timeframe_trend_confidence(self, df: pd.DataFrame, timeframe: str) -> pd.Series:
        """Check trend alignment across multiple internal timeframes"""
        try:
            # Use resampling to get higher timeframe perspective
            confidences = pd.Series(0.5, index=df.index)  # Default neutral
            
            # Define higher timeframe mappings
            higher_timeframes = {
                '1m': '5m', '5m': '15m', '15m': '1h',
                '30m': '2h', '1h': '4h', '2h': '6h',
                '4h': '12h', '6h': '1d', '12h': '1d',
                '1d': '3d', '3d': '1w'
            }
            
            if timeframe in higher_timeframes:
                higher_tf = higher_timeframes[timeframe]
                
                # Resample to higher timeframe
                if higher_tf in ['5m', '15m', '1h', '2h', '4h', '6h', '12h']:
                    # For intraday resampling
                    resample_rule = higher_tf
                    higher_tf_data = df.resample(resample_rule).agg({
                        'Open': 'first', 'High': 'max', 'Low': 'min', 
                        'Close': 'last', 'Volume': 'sum'
                    }).dropna()
                else:
                    # For daily+ resampling
                    resample_rule = higher_tf.replace('3d', '3D').replace('1w', '1W').replace('1M', '1M')
                    higher_tf_data = df.resample(resample_rule).agg({
                        'Open': 'first', 'High': 'max', 'Low': 'min', 
                        'Close': 'last', 'Volume': 'sum'
                    }).dropna()
                
                if len(higher_tf_data) > 5:
                    # Calculate trend on higher timeframe
                    higher_trend = self._calculate_basic_trend_strength(higher_tf_data)
                    
                    # Map higher timeframe trend back to original index
                    higher_tf_data['trend_strength'] = higher_trend
                    
                    # Forward fill to align with original dataframe
                    aligned_trend = higher_tf_data['trend_strength'].reindex(df.index, method='ffill')
                    confidences = aligned_trend.fillna(0.5)
            
            return confidences
            
        except Exception as e:
            self.logger.critical("{0} : multi-timeframe analysis error: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _calculate_basic_trend_strength(self, df: pd.DataFrame) -> pd.Series:
        """Basic trend strength calculation for multi-timeframe analysis"""
        if len(df) < 10:
            return pd.Series(0.5, index=df.index)
        
        # Simple trend: price position relative to medium-term MA
        ma_period = min(20, len(df) // 2)
        ma = df['Close'].rolling(ma_period).mean()
        
        # Normalize price deviation to 0-1 range
        price_deviation = (df['Close'] / ma) - 1
        trend_strength = np.clip(np.abs(price_deviation) * 10, 0, 1)  # Scale deviation
        
        # Add direction bias
        trend_direction = np.where(price_deviation > 0, 1, -1)
        directional_strength = trend_strength * trend_direction
        
        # Normalize to 0-1 range (0.5 = neutral)
        normalized_strength = (directional_strength + 1) / 2
        
        return normalized_strength
    #-----------------------------------------------------------------------------------------------
    def _trend_regimes(self, df: pd.DataFrame) -> pd.DataFrame:
        """Enhanced trend detection with dynamic parameters and volume confirmation"""
        try:
            trend_strong = self.current_params['trend_threshold_strong']
            trend_weak = self.current_params['trend_threshold_weak']
            
            # Trend strength using ADX combined with ROC as recommended
            if 'ADX' in df.columns:
                # Use a combination of ADX (trend existence) and ROC (trend velocity)
                roc_abs = df['Close'].pct_change(20).abs() * 100
                trend_score = (df['ADX'] + roc_abs * 2) / 3 # Weighted average
                
                df['trend_strength'] = np.select(
                    [trend_score > trend_strong * 1.2, trend_score < trend_weak],
                    ['strong_trend', 'weak_trend'],
                    default='moderate_trend'
                )
                df['trend_strength_confidence'] = np.clip(trend_score / 60.0, 0, 1)
            else:
                self.logger.critical("{0} : error in trend regime calculation : 'ADX' column not found".format(self.Name))
                self.logger.critical("{0} : critical error, exiting...".format(self.Name))
                exit(1)
            
            # Enhanced EMA alignment with strength scoring
            sorted_ema_cols = self._get_sorted_ema_columns(df)
            if len(sorted_ema_cols) >= 2:
                df['trend_direction'] = 'neutral'
                df['ema_alignment_strength'] = 0.0
                
                for i in range(len(df)):
                    ema_values = [df[col].iloc[i] for col in sorted_ema_cols]
                    direction, strength = self._calculate_ema_alignment_strength(ema_values)
                    df.loc[df.index[i], 'trend_direction'] = direction
                    df.loc[df.index[i], 'ema_alignment_strength'] = strength
            else:
                self.logger.critical("{0} : error in MA alignment calculation, not enough EMA columns in dataframe".format(self.Name))
                self.logger.critical("{0} : critical error, exiting...".format(self.Name))
                exit(1)
            
            # Volume trend confirmation
            df['volume_trend_confidence'] = self._volume_confirmed_trend(df)
            
            return df
            
        except Exception as e:
            self.logger.critical("{0} :  error while trying to calculate trend regime : {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _composite_market_state(self, df: pd.DataFrame) -> pd.DataFrame:
        """Composite market state combining all regimes"""
        try:
            # Ensure required columns with defaults
            required_cols = ['volatility_regime', 'market_regime', 'trend_strength', 'trend_direction']
            for col in required_cols:
                if col not in df.columns:
                    self.logger.critical("{0} : missing column {1} for composite regime".format(self.Name, col))
                    self.logger.critical("{0} : critical error, exiting...".format(self.Name))
                    exit(1)
            
            # Create a comprehensive market state
            conditions = [
                # High volatility scenarios
                (df['volatility_regime'] == 'high_volatility') & (df['market_regime'] == 'trending'),
                (df['volatility_regime'] == 'high_volatility') & (df['market_regime'] == 'ranging'),
                (df['volatility_regime'] == 'high_volatility') & (df['trend_strength'] == 'strong_trend'),
                
                # Low volatility scenarios  
                (df['volatility_regime'] == 'low_volatility') & (df['market_regime'] == 'trending'),
                (df['volatility_regime'] == 'low_volatility') & (df['market_regime'] == 'ranging'),
                (df['volatility_regime'] == 'low_volatility') & (df['trend_strength'] == 'weak_trend'),
                
                # Trend direction combinations
                (df['trend_strength'] == 'strong_trend') & (df['trend_direction'] == 'bullish'),
                (df['trend_strength'] == 'strong_trend') & (df['trend_direction'] == 'bearish'),
            ]
            
            choices = [
                'high_vol_trending', 'high_vol_ranging', 'high_vol_strong_trend',
                'low_vol_trending', 'low_vol_ranging', 'low_vol_weak_trend',
                'strong_bull_trend', 'strong_bear_trend'
            ]
            
            df['composite_regime'] = np.select(conditions, choices, default='normal')
            
            # Add regime complexity score
            regime_complexity = {
                'normal': 1, 'low_vol_ranging': 1, 'low_vol_weak_trend': 1,
                'low_vol_trending': 2, 'high_vol_ranging': 2,
                'high_vol_trending': 3, 'high_vol_strong_trend': 3,
                'strong_bull_trend': 4, 'strong_bear_trend': 4
            }
            df['regime_complexity'] = df['composite_regime'].map(regime_complexity).fillna(1)
            self.logger.info("{0} : composite market state calculated successfully".format(self.Name))
            return df
            
        except Exception as e:
            self.logger.error("{0} : composite regime error: {1}".format(self.Name, str(e)))
            self.logger.critical("{0} : critical error, exiting...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _calculate_regime_confidence(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate confidence scores for regime detection with enhanced pillars"""
        try:
            confidence_columns = []
            weights = []
            
            # Trend pillar score (NEW - very high weight)
            if 'trend_pillar_score' in df.columns:
                confidence_columns.append(df['trend_pillar_score'])
                weights.append(2.0)

            # Volatility confidence
            if 'volatility_regime_confidence' in df.columns:
                confidence_columns.append(df['volatility_regime_confidence'])
                weights.append(1.0)
            
            # Trend strength confidence
            if 'trend_strength_confidence' in df.columns:
                confidence_columns.append(df['trend_strength_confidence'])
                weights.append(1.2)
            
            # EMA alignment strength (NEW - higher weight)
            if 'ema_alignment_strength' in df.columns:
                confidence_columns.append(df['ema_alignment_strength'])
                weights.append(1.5)
            
            # Volume trend confidence (NEW - higher weight for confirmation)
            if 'volume_trend_confidence' in df.columns:
                confidence_columns.append(df['volume_trend_confidence'])
                weights.append(1.5)
            
            # Multi-timeframe confidence (NEW - higher weight for confirmation)
            if 'multi_timeframe_confidence' in df.columns:
                confidence_columns.append(df['multi_timeframe_confidence'])
                weights.append(1.5)
            
            # BB position confidence (distance from neutral)
            if 'bb_position' in df.columns:
                bb_confidence = 1 - 2 * abs(df['bb_position'] - 0.5)  # 1 at middle, 0 at edges
                confidence_columns.append(bb_confidence)
                weights.append(0.8)
            
            # Composite confidence score (weighted average)
            if confidence_columns:
                total_weight = sum(weights)
                weighted_sum = sum(col * weight for col, weight in zip(confidence_columns, weights))
                df['regime_confidence'] = weighted_sum / total_weight
                df['regime_confidence'] = np.clip(df['regime_confidence'], 0, 1)
                
                # Log confidence components for debugging
                self.logger.debug("{0} : regime confidence components - {1}".format(
                    self.Name, {f'pillar_{i}': round(float(col.iloc[-1]), 3) 
                               for i, col in enumerate(confidence_columns)}))
            else:
                df['regime_confidence'] = 0.5  # Default medium confidence
            
            return df
            
        except Exception as e:
            self.logger.error("{0} : confidence calculation error: {1}".format(self.Name, str(e)))
            df['regime_confidence'] = 0.5
            return df



#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser

    parser = argparseArgumentParser()
    parser.add_argument("--name", default="RegimeDetector")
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


    # CRITICAL: Handle missing dependencies properly
    try:
        from sys import path
        path.extend([".."])
        from toReplace import get_config_logger
    except ImportError as e:
        print("CRITICAL: Could not import required modules - {0}".format(str(e)))
        print("This module is designed to be part of a larger project structure")
        exit(1)

    from src.calculators.TA_Lib_calculator import TALibCalculator

    # Initialize components
    config, logger = get_config_logger(config=args.conf)
    
    print("{0} : starting regime detection test".format(RegimeDetector.Name))
    
    try:
        # Initialize data loader and get OHLCV data
        logger.info("{0} : loading data for {1}".format(RegimeDetector.Name, args.ticker))
        
        from os import name as osName
        if osName != "darwin":
            arctic_connection = "lmdb://{0}".format(config.parser['BACKTEST']['ENGINE_STORAGE_URI'])
        
        from src.backtest_storage import BacktestStorage
        store_engine = BacktestStorage(logger=logger, config=config, arctic_connection_string=arctic_connection)   
        
        # Create data loader
        from data_loaders import YahooStockLoader
        data_loader = YahooStockLoader(config=config, logger=logger, store_engine=store_engine)
        
        # Get OHLCV data
        ohlcv_data = data_loader.get_ohlcv_data(
            ticker=args.ticker,
            timeframe=args.timeframe,
            start_date=args.start_date,
            end_date=args.end_date
        )
        
        if ohlcv_data is None or ohlcv_data.empty:
            logger.error("{0} : no data retrieved for {1}".format(RegimeDetector.Name, args.ticker))
            exit(1)
            
        logger.info("{0} : loaded {1} records for {2}".format(
            RegimeDetector.Name, len(ohlcv_data), args.ticker))
        
        # Calculate technical indicators
        logger.info("{0} : calculating technical indicators".format(RegimeDetector.Name))
        ta_calculator = TALibCalculator(config=config, logger=logger)
        
        ta_data = ta_calculator.calculate_indicators(
            df=ohlcv_data,
            ticker=args.ticker,
            trading_style=args.trading_style,
            asset_type=args.asset_type
        )
        
        if ta_data is None or ta_data.empty:
            logger.error("{0} : technical indicator calculation failed".format(RegimeDetector.Name))
            exit(1)
            
        logger.info("{0} : calculated {1} technical indicators".format(
            RegimeDetector.Name, ta_calculator.indicators_calculated))
        
        # Detect regimes
        logger.info("{0} : starting regime detection".format(RegimeDetector.Name))
        regime_detector = RegimeDetector(config=config, logger=logger, name=args.name)
        
        regime_data = regime_detector.detect_regimes(
            df=ta_data,
            ticker=args.ticker,
            timeframe=args.timeframe,
            trading_style=args.trading_style,
            asset_type=args.asset_type
        )
        
        if regime_data is None or regime_data.empty:
            logger.error("{0} : regime detection failed".format(RegimeDetector.Name))
            exit(1)
        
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
        output_file = f"regime_analysis_{args.ticker}_{args.timeframe}_{args.trading_style}.xlsx"
        regime_data.index = regime_data.index.tz_localize(None)  
        regime_data.to_excel(output_file)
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
        logger.critical("{0} : required module not found -> {1}".format(RegimeDetector.Name, str(e)))
        exit(1)
    except Exception as e:
        logger.critical("{0} : test failed -> {1}".format(RegimeDetector.Name, str(e)))
        exit(1)