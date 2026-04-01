#!/usr/bin/env python
# coding:utf-8

from typing import Any, Dict, Optional, List
from os.path import join as osPathJoin, exists as osPathExists, dirname as osPathDirname
from os import listdir as osListdir
from json import load as jsonLoad, loads as jsonLoads

from psycopg2 import connect as psycopg2Connect
import talib
import pandas as pd
import numpy as np



          
class TALibCalculator:
    """
    Comprehensive TA-Lib technical indicator calculator with multi-timeframe support
    Optimized parameters for different trading styles and asset types
    """
    Name = "TALibCalculator"


    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, name: Optional[str] = None):
        """
        Initialize the TA-Lib calculator
        Args:
            config: Config instance
            logger: Logger instance
        """

        self.config = config
        self.logger = logger
        if not name is None: self.Name = name
        self.indicators_calculated = 0
        self._ensure_table_exists()
        self.PARAMETER_DICT = self._load_parameters()

    #-----------------------------------------------------------------------------------------------
    def _ensure_table_exists(self) -> None:
        """Create the ta_lib_parameters table if it doesn't exist"""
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
                CREATE TABLE IF NOT EXISTS backtest.ta_lib_parameters (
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
                CREATE INDEX IF NOT EXISTS idx_ta_lib_params_style_asset 
                ON backtest.ta_lib_parameters(trading_style, asset_type)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_ta_lib_params_json 
                ON backtest.ta_lib_parameters USING GIN (parameters)
            """)
            
            connection.commit()
            cursor.close()
            connection.close()
            
            self.logger.info("{0} : ensured backtest.ta_lib_parameters table exists".format(self.Name))
            
        except Exception as e:
            self.logger.error("{0} : error creating table -> {1}".format(self.Name, str(e)))
            # Don't exit here, as we can fall back to default parameters

    #-----------------------------------------------------------------------------------------------
    def _load_parameters(self) -> Dict:
        """Load parameters from JSON config files and merge with database parameters"""
        try:
            # Start with internal defaults
            merged_params = self._get_default_parameters()
            
            # Load from database
            db_params = self._load_parameters_from_db()
            
            # Load and merge JSON config files (and save them to database)
            json_params = self._load_parameters_from_json()
            
            # Merge parameters (JSON/DB configs override defaults)
            merged_params = self._merge_parameters(merged_params, db_params)
            merged_params = self._merge_parameters(merged_params, json_params)
            
            self.logger.info("{0} : successfully loaded parameters from database and JSON configs".format(self.Name))
            return merged_params
            
        except Exception as e:
            self.logger.error("{0} : unable to load parameters -> {1}".format(self.Name, str(e)))
            self.logger.error("{0} : using default parameters only".format(self.Name))
            return self._get_default_parameters()

    #-----------------------------------------------------------------------------------------------
    def _load_parameters_from_json(self) -> Dict:
        """Load parameters from JSON config files and save them to database"""
        json_params = {}
        
        try:
            # Determine project root and config path
            project_root = osPathDirname(osPathDirname(osPathDirname(__file__)))
            config_dir = osPathJoin(project_root, "config", "TA_Lib_calculator")
            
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
            from psycopg2 import connect as psycopg2Connect
            from json import dumps as jsonDumps
            
            connection = psycopg2Connect(
                host=self.config.DB_SERVER,
                database=self.config.DB_MAIN,
                user=self.config.DB_USER,
                password=self.config.DB_PASSWORD
            )
            
            cursor = connection.cursor()
            
            # Check if parameters already exist for this trading_style/asset_type
            cursor.execute("""
                SELECT id, name FROM "backtest"."ta_lib_parameters" 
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
                    INSERT INTO "backtest"."ta_lib_parameters" 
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
                if trading_style not in self.PARAMETER_DICT:
                    self.PARAMETER_DICT[trading_style] = {}
                self.PARAMETER_DICT[trading_style][asset_type] = parameters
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
        for style in self.PARAMETER_DICT:
            available[style] = list(self.PARAMETER_DICT[style].keys())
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
            from psycopg2 import connect as psycopg2Connect
            
            connection = psycopg2Connect(
                host=self.config.DB_SERVER,
                database=self.config.DB_MAIN,
                user=self.config.DB_USER,
                password=self.config.DB_PASSWORD
            )
            
            cursor = connection.cursor()
            cursor.execute("""
                SELECT trading_style, asset_type, parameters 
                FROM "backtest"."ta_lib_parameters" 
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
            
            self.logger.info("{0} : loaded parameters from backtest.ta_lib_parameters table".format(self.Name))
            return parameters
        
        except Exception as e:
            self.logger.warning("{0} : unable to load parameters from database -> {1}".format(self.Name, str(e)))
            self.logger.info("{0} : using default parameters".format(self.Name))
            return self._get_default_parameters()

    #-----------------------------------------------------------------------------------------------
    def _get_default_parameters(self) -> Dict:
        """Get comprehensive default parameters"""
        return {
            'day_trading': {
                'default': {
                    'sma_periods': [20, 50, 100],
                    'ema_periods': [21, 50, 100],
                    'rsi_period': 14,
                    'bb_period': 20,
                    'atr_period': 14,
                    'macd_fast': 12,
                    'macd_slow': 26,
                    'macd_signal': 9,
                    'stoch_k': 14,
                    'stoch_d': 3,
                    'adx_period': 14,
                    'adxr_period': 14,
                    'apo_fast': 12,
                    'apo_slow': 26,
                    'aroon_period': 14,
                    'cci_period': 20,
                    'cmo_period': 14,
                    'dx_period': 14,
                    'mfi_period': 14,
                    'minus_di_period': 14,
                    'minus_dm_period': 14,
                    'mom_period': 10,
                    'plus_di_period': 14,
                    'plus_dm_period': 14,
                    'ppo_fast': 12,
                    'ppo_slow': 26,
                    'roc_period': 10,
                    'rocr_period': 10,
                    'stochrsi_period': 14,
                    'trix_period': 30,
                    'willr_period': 14,
                    'dema_period': 30,
                    'tema_period': 30,
                    'wma_period': 30,
                    'trima_period': 30,
                    'kama_period': 30,
                    'midpoint_period': 14,
                    'adosc_fast': 3,
                    'adosc_slow': 10
                }
            }
        }
    
    #-----------------------------------------------------------------------------------------------
    def calculate_indicators(self, df: pd.DataFrame, ticker: str,
                             trading_style: str = 'day_trading', 
                             asset_type: str = 'default') -> pd.DataFrame:
        """
        Calculate all technical indicators with optimized parameters
        Args:
            df: DataFrame with OHLCV data
            trading_style: Trading style ('scalping', 'day_trading', 'swing_trading', 'position_trading')
            asset_type: Asset type ('crypto', 'snp500', 'currency', 'default')
            
        Returns:
            DataFrame with added technical indicators
        """
        self.logger.info("{0} : starting Ta-lib calculation for ticker : {1}".format(self.Name, ticker))
        # Create a copy to avoid modifying original data

        if df is None:
            self.logger.error("{0} : received an empty dataframe for ticker : '{1}', please check...".format(self.Name, ticker))
            self.logger.error("{0} : exiting TA calculation...".format(self.Name))
            exit(1)

        df_result = df.copy()
        
        # Validate inputs
        if trading_style not in self.PARAMETER_DICT:
            self.logger.warning("{0} : trading style '{1}' for ticker '{2}' not found, using day_trading parameters...".format(self.Name, trading_style, ticker))
            trading_style = 'day_trading'
        
        if asset_type not in self.PARAMETER_DICT[trading_style]:
            self.logger.warning("{0} : asset type '{1}' for ticker '{2}' not found, using default parameters...".format(self.Name, asset_type, ticker))
            asset_type = 'default'
        
        # Get parameters
        params = self.PARAMETER_DICT[trading_style][asset_type]
        
        # Extract numpy arrays
        try:
            open_prices = df_result['Open'].values
            high_prices = df_result['High'].values
            low_prices = df_result['Low'].values
            close_prices = df_result['Close'].values
            volume = df_result['Volume'].values
        except KeyError as e:
            self.logger.error("{0} : required column not found : {1} available columns -> {2}".format(self.Name, e, list(df_result.columns)))
            self.logger.error("{0} : exiting TA calculation...".format(self.Name))
            exit(1)
        
        self.logger.info("{0} : starting indicators calculation for {1} on {2} asset type for ticker : {3}".format(self.Name, trading_style, asset_type, ticker))

        # Calculate indicators
        df_result = self._calculate_pct_change(df_result, close_prices, volume, params)
        df_result = self._calculate_overlap_studies(df_result, close_prices, params)
        df_result = self._calculate_momentum_indicators(df_result, open_prices, high_prices, low_prices, close_prices, volume, params)
        df_result = self._calculate_volatility_indicators(df_result, high_prices, low_prices, close_prices, params)
        df_result = self._calculate_volume_indicators(df_result, high_prices, low_prices, close_prices, volume, params)
        df_result = self._calculate_cycle_indicators(df_result, close_prices)
        df_result = self._calculate_pattern_recognition(df_result, open_prices, high_prices, low_prices, close_prices)
        
        # Count indicators
        self.indicators_calculated = len([col for col in df_result.columns if col not in ['open', 'high', 'low', 'close', 'volume']])
        self.logger.info("{0} : successful calculation of {1} technical indicators '{3}-{4}' for ticker : '{2}'!".format(self.Name, self.indicators_calculated, ticker, trading_style, asset_type))
        
        return df_result
    
    #----------------------------------------------------------------------------------------------- 
    def _calculate_pct_change(self, df: pd.DataFrame, close_prices: np.ndarray, volume: np.ndarray, params: Dict[str, Any]) -> pd.DataFrame:
        """Percentage change for 5, 10, 15, 30 period unit for price and volume"""
        try:
            pct_change_studies = {}
            pct_change_period = [1, 2, 3, 5, 10, 15, 30]
            # percentage change on price
            for pct_period in pct_change_period:
                pct_change_studies['PRICE_CHANGE_{0}'.format(pct_period)] = talib.ROCP(close_prices, timeperiod=pct_period)     

            # percentage change on price
            for pct_period in pct_change_period:
                pct_change_studies['VOLUME_CHANGE_{0}'.format(pct_period)] = talib.ROCP(volume, timeperiod=pct_period) 

            # To prevent fragmentation
            new_df = pd.DataFrame(pct_change_studies, index=df.index)
            return pd.concat([df, new_df], axis=1)
        except Exception as e:
            self.logger.error("{0} : unable to make overlap studies -> {1}".format(self.Name, e))
            self.logger.error("{0} : exiting TA calculation...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _calculate_overlap_studies(self, df: pd.DataFrame, close_prices: np.ndarray, params: Dict[str, Any]) -> pd.DataFrame:
        """Calculate overlap studies (moving averages, etc.) using params"""
        try:
            overlap_studies = {}
            # SMAs
            for period in params['sma_periods']:
                overlap_studies['SMA_{0}'.format(period)] = talib.SMA(close_prices, timeperiod=period)

            # EMAs
            for period in params['ema_periods']:
                overlap_studies['EMA_{0}'.format(period)] = talib.EMA(close_prices, timeperiod=period)

            # Bollinger Bands
            overlap_studies['BB_upper'], overlap_studies['BB_middle'], overlap_studies['BB_lower'] = talib.BBANDS(
                close_prices, 
                timeperiod=params['bb_period'],
                nbdevup=2, 
                nbdevdn=2
            )

            # Additional overlap studies using params
            overlap_studies['DEMA'] = talib.DEMA(close_prices, timeperiod=params['dema_period'])
            overlap_studies['TEMA'] = talib.TEMA(close_prices, timeperiod=params['tema_period'])
            overlap_studies['WMA'] = talib.WMA(close_prices, timeperiod=params['wma_period'])
            overlap_studies['TRIMA'] = talib.TRIMA(close_prices, timeperiod=params['trima_period'])
            overlap_studies['KAMA'] = talib.KAMA(close_prices, timeperiod=params['kama_period'])
            overlap_studies['MIDPOINT'] = talib.MIDPOINT(close_prices, timeperiod=params['midpoint_period'])
        
            # To prevent fragmentation
            new_df = pd.DataFrame(overlap_studies, index=df.index)
            return pd.concat([df, new_df], axis=1)
        except Exception as e:
            self.logger.error("{0} : unable to make overlap studies -> {1}".format(self.Name, e))
            self.logger.error("{0} : exiting TA calculation...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _calculate_momentum_indicators(self, df: pd.DataFrame, open_prices: np.ndarray, 
                                     high_prices: np.ndarray, low_prices: np.ndarray, 
                                     close_prices: np.ndarray, volume: np.ndarray, params: Dict[str, Any]) -> pd.DataFrame:
        """Calculate momentum indicators using params"""
        try:
            momentum_indicators = {}

            # RSI
            momentum_indicators['RSI'] = talib.RSI(close_prices, timeperiod=params['rsi_period'])

            # MACD
            momentum_indicators['MACD'], momentum_indicators['MACD_signal'], momentum_indicators['MACD_hist'] = talib.MACD(
                close_prices,
                fastperiod=params['macd_fast'],
                slowperiod=params['macd_slow'],
                signalperiod=params['macd_signal']
            )

            # Stochastic
            momentum_indicators['STOCH_k'], momentum_indicators['STOCH_d'] = talib.STOCH(
                high_prices, low_prices, close_prices,
                fastk_period=params['stoch_k'],
                slowk_period=params['stoch_d'],
                slowd_period=params['stoch_d']
            )

            # Additional momentum indicators using params
            momentum_indicators['ADX'] = talib.ADX(high_prices, low_prices, close_prices, timeperiod=params['adx_period'])
            momentum_indicators['ADXR'] = talib.ADXR(high_prices, low_prices, close_prices, timeperiod=params['adxr_period'])
            momentum_indicators['APO'] = talib.APO(close_prices, fastperiod=params['apo_fast'], slowperiod=params['apo_slow'])
            momentum_indicators['AROON_down'], momentum_indicators['AROON_up'] = talib.AROON(high_prices, low_prices, timeperiod=params['aroon_period'])
            momentum_indicators['AROONOSC'] = talib.AROONOSC(high_prices, low_prices, timeperiod=params['aroon_period'])
            momentum_indicators['BOP'] = talib.BOP(open_prices, high_prices, low_prices, close_prices)
            momentum_indicators['CCI'] = talib.CCI(high_prices, low_prices, close_prices, timeperiod=params['cci_period'])
            momentum_indicators['CMO'] = talib.CMO(close_prices, timeperiod=params['cmo_period'])
            momentum_indicators['DX'] = talib.DX(high_prices, low_prices, close_prices, timeperiod=params['dx_period'])
            momentum_indicators['MFI'] = talib.MFI(high_prices, low_prices, close_prices, volume, timeperiod=params['mfi_period'])
            momentum_indicators['MINUS_DI'] = talib.MINUS_DI(high_prices, low_prices, close_prices, timeperiod=params['minus_di_period'])
            momentum_indicators['MINUS_DM'] = talib.MINUS_DM(high_prices, low_prices, timeperiod=params['minus_dm_period'])
            momentum_indicators['MOM'] = talib.MOM(close_prices, timeperiod=params['mom_period'])
            momentum_indicators['PLUS_DI'] = talib.PLUS_DI(high_prices, low_prices, close_prices, timeperiod=params['plus_di_period'])
            momentum_indicators['PLUS_DM'] = talib.PLUS_DM(high_prices, low_prices, timeperiod=params['plus_dm_period'])
            momentum_indicators['PPO'] = talib.PPO(close_prices, fastperiod=params['ppo_fast'], slowperiod=params['ppo_slow'])
            momentum_indicators['ROC'] = talib.ROC(close_prices, timeperiod=params['roc_period'])
            momentum_indicators['ROCP'] = talib.ROCP(close_prices, timeperiod=params['rocr_period'])
            momentum_indicators['ROCR'] = talib.ROCR(close_prices, timeperiod=params['rocr_period'])
            momentum_indicators['STOCHF_fastk'], momentum_indicators['STOCHF_fastd'] = talib.STOCHF(high_prices, low_prices, close_prices)
            momentum_indicators['STOCHRSI_fastk'], momentum_indicators['STOCHRSI_fastd'] = talib.STOCHRSI(close_prices, timeperiod=params['stochrsi_period'])
            momentum_indicators['TRIX'] = talib.TRIX(close_prices, timeperiod=params['trix_period'])
            momentum_indicators['ULTOSC'] = talib.ULTOSC(high_prices, low_prices, close_prices)
            momentum_indicators['WILLR'] = talib.WILLR(high_prices, low_prices, close_prices, timeperiod=params['willr_period'])
            
            # To prevent fragmentation
            new_df = pd.DataFrame(momentum_indicators, index=df.index)
            return pd.concat([df, new_df], axis=1)
        except Exception as e:
            self.logger.error("{0} : unable to make momentum indicators -> {1}".format(self.Name, e))
            self.logger.error("{0} : exiting TA calculation...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------
    def _calculate_volatility_indicators(self, df: pd.DataFrame, high_prices: np.ndarray, 
                                       low_prices: np.ndarray, close_prices: np.ndarray, params: Dict):
        """Calculate volatility indicators using params"""
        try:
            volatility_indicators = {}

            volatility_indicators['ATR'] = talib.ATR(high_prices, low_prices, close_prices, timeperiod=params['atr_period'])
            volatility_indicators['NATR'] = talib.NATR(high_prices, low_prices, close_prices, timeperiod=params['atr_period'])
            volatility_indicators['TRANGE'] = talib.TRANGE(high_prices, low_prices, close_prices)
            
            # To prevent fragmentation
            new_df = pd.DataFrame(volatility_indicators, index=df.index)
            return pd.concat([df, new_df], axis=1)
        except Exception as e:
            self.logger.error("{0} : unable to make momentum indicators -> {1}".format(self.Name, e))
            self.logger.error("{0} : exiting TA calculation...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------    
    def _calculate_volume_indicators(self, df: pd.DataFrame, high_prices: np.ndarray, 
                                   low_prices: np.ndarray, close_prices: np.ndarray, volume: np.ndarray, params: Dict[str, Any]) -> pd.DataFrame:
        """Calculate volume indicators using params"""
        try:
            volume_indicators = {}

            volume_indicators['AD'] = talib.AD(high_prices, low_prices, close_prices, volume)
            volume_indicators['ADOSC'] = talib.ADOSC(high_prices, low_prices, close_prices, volume, 
                                     fastperiod=params['adosc_fast'], slowperiod=params['adosc_slow'])
            volume_indicators['OBV'] = talib.OBV(close_prices, volume)
            
            # To prevent fragmentation
            new_df = pd.DataFrame(volume_indicators, index=df.index)
            return pd.concat([df, new_df], axis=1)
        except Exception as e:
            self.logger.error("{0} : unable to make volume indicators -> {1}".format(self.Name, e))
            self.logger.error("{0} : exiting TA calculation...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------    
    def _calculate_cycle_indicators(self, df: pd.DataFrame, close_prices: np.ndarray) -> pd.DataFrame:
        """Calculate cycle indicators (no parameters needed)"""
        try:
            cycle_indicators = {}
            
            cycle_indicators['HT_TRENDLINE'] = talib.HT_TRENDLINE(close_prices)
            cycle_indicators['HT_DCPERIOD'] = talib.HT_DCPERIOD(close_prices)
            cycle_indicators['HT_DCPHASE'] = talib.HT_DCPHASE(close_prices)
            cycle_indicators['HT_PHASOR_inphase'], cycle_indicators['HT_PHASOR_quadrature'] = talib.HT_PHASOR(close_prices)
            cycle_indicators['HT_SINE_sine'], cycle_indicators['HT_SINE_leadsine'] = talib.HT_SINE(close_prices)
            cycle_indicators['HT_TRENDMODE'] = talib.HT_TRENDMODE(close_prices)
        
            # To prevent fragmentation
            new_df = pd.DataFrame(cycle_indicators, index=df.index)
            return pd.concat([df, new_df], axis=1)
        except Exception as e:
            self.logger.error("{0} : unable to make cycle indicators -> {1}".format(self.Name, e))
            self.logger.error("{0} : exiting TA calculation...".format(self.Name))
            exit(1)

    #-----------------------------------------------------------------------------------------------    
    def _calculate_pattern_recognition(self, df: pd.DataFrame, open_prices: np.ndarray, 
                                     high_prices: np.ndarray, low_prices: np.ndarray, close_prices: np.ndarray) -> pd.DataFrame:
        """Calculate pattern recognition indicators (no parameters needed)"""
        try:
            pattern_recognition = {}

            # All pattern recognition functions (no period parameters)
            pattern_recognition['CDL2CROWS'] = talib.CDL2CROWS(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDL3BLACKCROWS'] = talib.CDL3BLACKCROWS(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDL3INSIDE'] = talib.CDL3INSIDE(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDL3LINESTRIKE'] = talib.CDL3LINESTRIKE(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDL3OUTSIDE'] = talib.CDL3OUTSIDE(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDL3STARSINSOUTH'] = talib.CDL3STARSINSOUTH(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDL3WHITESOLDIERS'] = talib.CDL3WHITESOLDIERS(open_prices, high_prices, low_prices, close_prices)

            # Additional patterns
            pattern_recognition['CDLABANDONEDBABY'] = talib.CDLABANDONEDBABY(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLADVANCEBLOCK'] = talib.CDLADVANCEBLOCK(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLBELTHOLD'] = talib.CDLBELTHOLD(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLBREAKAWAY'] = talib.CDLBREAKAWAY(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLCLOSINGMARUBOZU'] = talib.CDLCLOSINGMARUBOZU(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLCONCEALBABYSWALL'] = talib.CDLCONCEALBABYSWALL(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLCOUNTERATTACK'] = talib.CDLCOUNTERATTACK(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLDARKCLOUDCOVER'] = talib.CDLDARKCLOUDCOVER(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLDOJI'] = talib.CDLDOJI(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLDOJISTAR'] = talib.CDLDOJISTAR(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLDRAGONFLYDOJI'] = talib.CDLDRAGONFLYDOJI(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLENGULFING'] = talib.CDLENGULFING(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLEVENINGDOJISTAR'] = talib.CDLEVENINGDOJISTAR(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLEVENINGSTAR'] = talib.CDLEVENINGSTAR(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLGAPSIDESIDEWHITE'] = talib.CDLGAPSIDESIDEWHITE(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLGRAVESTONEDOJI'] = talib.CDLGRAVESTONEDOJI(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLHAMMER'] = talib.CDLHAMMER(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLHANGINGMAN'] = talib.CDLHANGINGMAN(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLHARAMI'] = talib.CDLHARAMI(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLHARAMICROSS'] = talib.CDLHARAMICROSS(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLHIGHWAVE'] = talib.CDLHIGHWAVE(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLHIKKAKE'] = talib.CDLHIKKAKE(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLHIKKAKEMOD'] = talib.CDLHIKKAKEMOD(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLHOMINGPIGEON'] = talib.CDLHOMINGPIGEON(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLIDENTICAL3CROWS'] = talib.CDLIDENTICAL3CROWS(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLINNECK'] = talib.CDLINNECK(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLINVERTEDHAMMER'] = talib.CDLINVERTEDHAMMER(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLKICKING'] = talib.CDLKICKING(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLKICKINGBYLENGTH'] = talib.CDLKICKINGBYLENGTH(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLLADDERBOTTOM'] = talib.CDLLADDERBOTTOM(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLLONGLEGGEDDOJI'] = talib.CDLLONGLEGGEDDOJI(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLLONGLINE'] = talib.CDLLONGLINE(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLMARUBOZU'] = talib.CDLMARUBOZU(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLMATCHINGLOW'] = talib.CDLMATCHINGLOW(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLMATHOLD'] = talib.CDLMATHOLD(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLMORNINGDOJISTAR'] = talib.CDLMORNINGDOJISTAR(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLMORNINGSTAR'] = talib.CDLMORNINGSTAR(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLONNECK'] = talib.CDLONNECK(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLPIERCING'] = talib.CDLPIERCING(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLRICKSHAWMAN'] = talib.CDLRICKSHAWMAN(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLRISEFALL3METHODS'] = talib.CDLRISEFALL3METHODS(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLSEPARATINGLINES'] = talib.CDLSEPARATINGLINES(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLSHOOTINGSTAR'] = talib.CDLSHOOTINGSTAR(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLSHORTLINE'] = talib.CDLSHORTLINE(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLSPINNINGTOP'] = talib.CDLSPINNINGTOP(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLSTALLEDPATTERN'] = talib.CDLSTALLEDPATTERN(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLSTICKSANDWICH'] = talib.CDLSTICKSANDWICH(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLTAKURI'] = talib.CDLTAKURI(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLTASUKIGAP'] = talib.CDLTASUKIGAP(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLTHRUSTING'] = talib.CDLTHRUSTING(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLTRISTAR'] = talib.CDLTRISTAR(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLUNIQUE3RIVER'] = talib.CDLUNIQUE3RIVER(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLUPSIDEGAP2CROWS'] = talib.CDLUPSIDEGAP2CROWS(open_prices, high_prices, low_prices, close_prices)
            pattern_recognition['CDLXSIDEGAP3METHODS'] = talib.CDLXSIDEGAP3METHODS(open_prices, high_prices, low_prices, close_prices)
            
            # To prevent fragmentation
            new_df = pd.DataFrame(pattern_recognition, index=df.index)
            return pd.concat([df, new_df], axis=1)
        except Exception as e:
            self.logger.error("{0} : unable to make pattern recognition -> {1}".format(self.Name, e))
            self.logger.error("{0} : exiting TA calculation...".format(self.Name))
            exit(1)



#================================================================
if __name__ == "__main__":
    from argparse import ArgumentParser as argparseArgumentParser
    
    parser = argparseArgumentParser()
    parser.add_argument("--name", default="TALibCalculator")
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default="5432")
    parser.add_argument("--database", default="test_db")
    parser.add_argument("--username", default="postgres")
    parser.add_argument("--password", default="password")
    parser.add_argument("--conf", default="config.json")
    parser.add_argument("--log_level", default="INFO")
    args = parser.parse_args()

    # Example usage
    print("{0} started".format(TALibCalculator.Name))

    # CRITICAL: Handle missing dependencies properly
    try:
        from sys import path
        path.extend([".."])
        from ..toReplace import get_config_logger
    except ImportError as e:
        print("CRITICAL: Could not import required modules - {0}".format(str(e)))
        print("This module is designed to be part of a larger project structure")
        exit(1)
    
    config, logger = get_config_logger(config="C://Users//Ruzava//Desktop//articDB//arcticDB.cfg")

    from os import name as osName
    if osName != "darwin":
        arctic_connection = "lmdb://{0}".format(config.parser['BACKTEST']['ENGINE_STORAGE_URI'])
    
    from src.backtest_storage import BacktestStorage
    store_engine = BacktestStorage(logger=logger, config=config, arctic_connection_string=arctic_connection)   

    from data_loaders import YahooStockLoader
    loader = YahooStockLoader(config=config, logger=logger, store_engine=store_engine) 
    TA_Calculator = TALibCalculator(config=config, logger=logger)

    # Example: Save custom parameters programmatically
    custom_params = {
        'sma_periods': [15, 45, 90],
        'ema_periods': [15, 45, 90],
        'rsi_period': 12,
        'bb_period': 18,
        'atr_period': 12
    }
    
    success = TA_Calculator.save_custom_parameters(
        name="custom_talib_params",
        trading_style="day_trading",
        asset_type="crypto",
        parameters=custom_params,
        description="My custom parameters for crypto day trading"
    )
    
    if success:
        print("Custom parameters saved successfully!")
    
    # Continue with normal usage
    ticker = "GC=F"
    OHLCV_df = loader.get_data(ticker=ticker, timeframe="1d", data_type="OHLCV")
    OHLCV_TA = TA_Calculator.calculate_indicators(df=OHLCV_df, ticker=ticker, trading_style='day_trading', asset_type='default')

    OHLCV_TA.to_html(
            'ta lib.html',
            classes='table table-striped table-bordered',
            index=True,
            escape=False
        )

    # Different usage examples:
    # df_scalping_crypto = calculate_all_indicators(df, 'scalping', 'crypto')
    # df_swing_sp500 = calculate_all_indicators(df, 'swing_trading', 'snp500')
    # df_day_forex = calculate_all_indicators(df, 'day_trading', 'currency')
    # df_position_default = calculate_all_indicators(df, 'position_trading')
