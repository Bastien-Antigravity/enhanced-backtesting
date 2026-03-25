#!/usr/bin/env python
# coding:utf-8

from typing import Dict, Any, Optional, List
from os import listdir as osListdir, walk as osWalk
from os.path import dirname as osPathDirname, join as osPathJoin, abspath as osPathAbspath, exists as osPathExists

from json import load as jsonLoad, dumps as jsonDumps
import psycopg2


class ParamsLoader:
    """
    Generic Parameter Loader with Config -> DB synchronization.
    
    Workflow:
    1. Load JSON config files from `config/<Name>`.
    2. Upsert parameters into PostgreSQL table `schema.<Name>`.
    3. Load final parameters from Database (Source of Truth).
    4. Fallback to hardcoded defaults only if DB is empty and no config files found.
    """
    Name = "ParamsLoader"

    #-----------------------------------------------------------------------------------------------
    def __init__(self, config: object, logger: object, name: str = None, schema: str = "enhanced_backtesting"):
        """
        Initialize the loader.
        
        Args:
            config: Configuration object with database credentials.
            logger: Logger instance.
            name: Subsystem name (e.g., 'ta_lib_params', 'regime_detector').
                  Matches config subdirectory and DB table name.
            schema: Database schema name (default: 'enhanced_backtesting').
        """
        self.config = config
        self.logger = logger
        if not name is None: self.Name = name

        self.table_names = ["ta_lib_params", "regime_detector", "broker_params", "strategy_params"]
        self.schema = schema
        self._parameters = None

        # Determine project root
        script_dir = osPathDirname(osPathAbspath(__file__))
        self.project_root = osPathDirname(osPathDirname(script_dir))
        
        # Verify config directories for ALL subsystems
        self._verify_config_directories()
        
        # Ensure Schema and Tables exist for ALL subsystems
        self._ensure_schema_and_table()

    #-----------------------------------------------------------------------------------------------
    def _verify_config_directories(self):
        """Check if config exists for each folder in config, generate warning if not."""
        for table_name in self.table_names:
            config_dir = osPathJoin(self.project_root, 'config', table_name)
            if not osPathExists(config_dir):
                self.logger.warning("{0} : Config directory NOT found for: {1}".format(self.Name, config_dir))

    #-----------------------------------------------------------------------------------------------
    def  _ensure_schema_and_table(self):
        """Ensure the target schema and table exist for ALL configured tables."""
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            
            # Create Schema
            cursor.execute('CREATE SCHEMA IF NOT EXISTS "{0}"'.format(self.schema))
            
            for table_name in self.table_names:
                # Create Table
                # Structure matches: name is indexed key, JSON payload
                # Unique constraint on (name, trading_style, asset_type)
                try:
                    cursor.execute("""
                        CREATE TABLE IF NOT EXISTS "{0}"."{1}" (
                        id SERIAL PRIMARY KEY,
                        name VARCHAR(255) NOT NULL,
                        trading_style VARCHAR(100) NOT NULL,
                        asset_type VARCHAR(100) NOT NULL,
                        description TEXT,
                        parameters JSONB NOT NULL,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE (name, trading_style, asset_type)
                    );
                    """.format(self.schema, table_name))
                
                    # Create Index on name
                    cursor.execute("""
                        CREATE INDEX IF NOT EXISTS "idx_{0}_{1}_name" 
                        ON "{0}"."{1}" (name);
                    """.format(self.schema, table_name))
                except Exception as e:
                     self.logger.error("{0} : Error creating table {1}: {2}".format(self.Name, table_name, str(e)))
                     conn.rollback() 
                     continue

            conn.commit()
            cursor.close()
            conn.close()
            
        except Exception as e:
            self.logger.error("{0} : Critical Error ensuring schema/tables: {1}".format(self.Name, str(e)))

    #-----------------------------------------------------------------------------------------------
    def _load_parameters(self):
        """
        Main entry point to get parameters.
        Syncs config files to DB, then loads from DB.
        """
     
        # 1. Load config files from disk
        file_configs = self._load_from_config_files()
        
        # 2. Sync to Database (Upsert)
        if file_configs:
            self._update_db_params(file_configs)
        else:
            self.logger.warning("{0} : No configuration files found on disk for '{1}'...".format(self.Name, self.Name))    

        # 3. Load from Database (Source of Truth)
        db_params = self._load_params_from_db()
        
        if db_params:
            self._parameters = db_params
            self.logger.info("{0} : Parameters loaded from database successfully !".format(self.Name))
        else:
            # 4. Fallback if DB is empty (First run with no config?)
            self.logger.warning("{0} : Database is empty and no config files found, using hardcoded defaults...".format(self.Name))
            self._parameters = self._get_default_parameters()
            
        return self._parameters
    
    # helper alias for compatibility
    get_parameters = _load_parameters

    #-----------------------------------------------------------------------------------------------
    def _load_from_config_files(self) -> List[Dict[str, Any]]:
        """Scans `config/<Name>` for JSON/YAML files."""
        configs = []
        
        # Determine config directory: project_root/config/<Name>
        # Use self.Name which should match one of self.table_names (e.g. ta_lib_params)
        config_dir = osPathJoin(self.project_root, 'config', self.Name)
        
        if not osPathExists(config_dir):
            self.logger.warning("{0} : Config directory not found: {1}".format(self.Name, config_dir))
            return configs

        # Patterns to match
        from fnmatch import fnmatch
        from yaml import safe_load as yamlSafe_load
        patterns = ['*.json', '*.yaml']
        
        for root, dirs, files in osWalk(config_dir):
            for filename in files:
                for pattern in patterns:
                    if fnmatch(filename, pattern):
                        full_path = osPathJoin(root, filename)
                        try:
                            with open(full_path, 'r') as f:
                                if filename.endswith('.json'):
                                    data = jsonLoad(f)
                                else:
                                    data = yamlSafe_load(f)
                                
                                # Validate minimum structure
                                if all(k in data for k in ['name', 'trading_style', 'asset_type', 'parameters']):
                                    configs.append(data)
                                    self.logger.debug("{0} : Loaded config file: {1}".format(self.Name, filename))
                                else:
                                    self.logger.warning("{0} : Skipping invalid config file (missing fields): {1}".format(self.Name, filename))
                        except Exception as e:
                            self.logger.error("{0} : Error loading file {1}: {2}".format(self.Name, filename, str(e)))
                            
        return configs

    #-----------------------------------------------------------------------------------------------
    def _update_db_params(self, configs: List[Dict[str, Any]]):
        """Upsert loaded configs into the database."""
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            
            count = 0
            for cfg in configs:
                # Upsert query
                # Uses self.Name as table name
                query = """
                    INSERT INTO "{0}"."{1}" (name, trading_style, asset_type, description, parameters, updated_at)
                    VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
                    ON CONFLICT (name, trading_style, asset_type) 
                    DO UPDATE SET 
                        parameters = EXCLUDED.parameters,
                        description = EXCLUDED.description,
                        updated_at = CURRENT_TIMESTAMP;
                """.format(self.schema, self.Name)
                
                cursor.execute(query, (
                    cfg['name'],
                    cfg['trading_style'],
                    cfg['asset_type'],
                    cfg.get('description', ''),
                    jsonDumps(cfg['parameters'])
                ))
                count += 1
                
            conn.commit()
            cursor.close()
            conn.close()
            self.logger.info("{0} : Synced {1} config entries to database.".format(self.Name, count))
            
        except Exception as e:
            self.logger.error("{0} : Error syncing to database: {1}".format(self.Name, str(e)))

    #-----------------------------------------------------------------------------------------------
    def _load_params_from_db(self) -> Optional[Dict[str, Any]]:
        """Load all parameters from the table and structure them."""
        try:
            conn = self._get_db_connection()
            cursor = conn.cursor()
            
            # Select from the table corresponding to self.Name
            cursor.execute('SELECT trading_style, asset_type, parameters FROM "{0}"."{1}"'.format(self.schema, self.Name))
            rows = cursor.fetchall()
            
            cursor.close()
            conn.close()
            
            if not rows:
                return None
                
            # Structure: parameters[trading_style][asset_type] = params
            parameters = {}
            for row in rows:
                style, asset, params = row
                if style not in parameters:
                    parameters[style] = {}
                parameters[style][asset] = params
                
            return parameters
            
        except Exception as e:
            self.logger.error("{0} : Error loading from database: {1}".format(self.Name, str(e)))
            return None

    #-----------------------------------------------------------------------------------------------
    def _get_db_connection(self):
        """Create a new database connection."""
        return psycopg2.connect(
            host=getattr(self.config, 'DB_SERVER', "127.0.0.1"),
            database=getattr(self.config, 'DB_MAIN', "dbmain"),
            user=getattr(self.config, 'DB_USER', "dbuser"),
            password=getattr(self.config, 'DB_PASSWORD', "dbuser"),
            port=getattr(self.config, 'DB_PORT', 5432)
        )

    #-----------------------------------------------------------------------------------------------
    def _get_default_parameters(self) -> Dict[str, Any]:
        """
        Minimal hardcoded defaults.
        Used ONLY if no config files exist AND database is empty.
        """
        defaults = {}
        
        if self.Name == "ta_lib_params":
            defaults = {
                "day_trading": {
                    "default": {
                        "sma_periods": [20, 50, 100],
                        "ema_periods": [21, 50, 100],
                        "rsi_period": 14,
                        "bb_period": 20,
                        "atr_period": 14,
                        "macd_fast": 12,
                        "macd_slow": 26,
                        "macd_signal": 9,
                        "stoch_k": 14,
                        "stoch_d": 3,
                        "adx_period": 14,
                        "adxr_period": 14,
                        "apo_fast": 12,
                        "apo_slow": 26,
                        "aroon_period": 14,
                        "cci_period": 20,
                        "cmo_period": 14,
                        "dx_period": 14,
                        "mfi_period": 14,
                        "minus_di_period": 14,
                        "minus_dm_period": 14,
                        "mom_period": 10,
                        "plus_di_period": 14,
                        "plus_dm_period": 14,
                        "ppo_fast": 12,
                        "ppo_slow": 26,
                        "roc_period": 10,
                        "rocr_period": 10,
                        "stochrsi_period": 14,
                        "trix_period": 30,
                        "willr_period": 14,
                        "dema_period": 30,
                        "tema_period": 30,
                        "wma_period": 30,
                        "trima_period": 30,
                        "kama_period": 30,
                        "midpoint_period": 14,
                        "adosc_fast": 3,
                        "adosc_slow": 10
                    }
                }
            }
        
        elif self.Name == "broker_params":
            # Matching backtest_engine.py requirements
            defaults = {
                'default': {
                    'default': {
                        'cash': 100000,
                        'commission': 0.002,
                        'exclusive_orders': True
                    }
                }
            }
            
        elif self.Name == "regime_detector":
            defaults = {
                "day_trading": {
                    "default": {
                        "vol_lookback": 55,
                        "stationarity_lookback": 45,
                        "vol_zscore_high": 1.0,
                        "vol_zscore_low": -1.0,
                        "trend_threshold_strong": 20,
                        "trend_threshold_weak": 10,
                        "bb_overbought": 0.80,
                        "bb_oversold": 0.20,
                        "price_deviation_high": 0.05,
                        "price_deviation_low": 0.02,
                        "volume_lookback": 25
                    }
                }
            }

        elif self.Name == "strategy_params":
             defaults = {
                'default': {
                    'default': {
                        'stop_loss_pct': 0.02,
                        'take_profit_pct': 0.05
                    }
                }
            }
            
        return defaults