#!/usr/bin/env python
# coding:utf-8

from typing import Optional, Any


import pandas as pd
from yfinance import Ticker as yfTicker


def postgres_table_exists(sql_conn: object, table_name: str, schema: str = "public") -> bool:
    """
    Check if a PostgreSQL table exists in a given schema.
    Replaces the missing '/common/Helpers' dependency.
    """
    try:
        check_query = """
            SELECT EXISTS (
                SELECT FROM information_schema.tables 
                WHERE table_schema = %s 
                AND table_name = %s
            );
        """
        with sql_conn.cursor() as cur:
            cur.execute(check_query, (schema, table_name))
            return cur.fetchone()[0]
    except Exception:
        return False


def _get_yf_ticker_info(ticker: str, logger: object, sql_conn: object, instance_name: str) -> Optional[Any]:
    logger.info("{0} : requesting ticker information from yahoo finance, for ticker : '{1}'".format(instance_name, ticker))
    try:
        yf_ticker = yfTicker(ticker)
        info = yf_ticker.info
        if not info or "symbol" not in info:
            logger.error("{0} : recieved empty or invalid 'info' dictionnary from yf.Ticker(), for ticker : '{1}'".format(instance_name, ticker))
            return None
        
        from json import dumps as jsonDumps
        insert_query = """
            INSERT INTO ticker_infos (ticker, info)
            VALUES (%s, %s)
            ON CONFLICT (ticker)
            DO UPDATE SET info = EXCLUDED.info, created_at = NOW();
        """
        try:        
            with sql_conn.cursor() as cur:
                cur.execute(insert_query, (ticker, jsonDumps(info)))
            sql_conn.commit()
            logger.info("{0} : yahoo finance ticker informations have been save in database (table='ticker_infos'), for ticker : '{1}'".format(instance_name, ticker))
        except Exception as e:
            sql_conn.rollback()
            # use local implementation of table exists
            if not postgres_table_exists(sql_conn=sql_conn, table_name="ticker_infos"):
                logger.info("{0} : table='ticker_infos' doesn't exists in database trying create table and insert ticker informations, for ticker : '{1}'".format(instance_name, ticker))
                try:
                    with sql_conn.cursor() as cur:
                        cur.execute("""
                            CREATE TABLE IF NOT EXISTS ticker_infos (
                                ticker TEXT PRIMARY KEY,
                                info JSONB NOT NULL,
                                created_at TIMESTAMPTZ DEFAULT NOW()
                            );
                        """)
                        cur.execute(insert_query, (ticker, jsonDumps(info)))
                    sql_conn.commit()
                except Exception as e:
                    sql_conn.rollback()
                    logger.error("{0} : failed to save ticker information in database (table='ticker_infos'), for ticker : '{1}' -> {2}".format(instance_name, ticker, e))
            else:
                logger.error("{0} : failed to save ticker information in database (table='ticker_infos'), for ticker : '{1}' -> {2}".format(instance_name, ticker, e))
        
        return info
    
    except Exception as e:
        logger.error("{0} : failed fetch information from yf.Ticker(), for ticker : '{1}' -> {2}".format(instance_name, ticker, e))
        return None
    
def _get_db_ticker_info(ticker: str, logger: object, sql_conn: object, instance_name: str) -> Optional[Any]:
    """
    Retrieve the 'info' JSON for a ticker from the 'ticker_infos' table.

    Args:
        ticker (str): Ticker symbol (e.g. 'AAPL', 'BTC-USD').
        logger (logging.Logger): Logger instance for error reporting.
        sql_conn (psycopg2.Connection): Active PostgreSQL connection.
        instance_name (str): For contextual logging.

    Returns:
        Optional[Any]: Parsed 'info' dictionary if found, otherwise None.
    """
    logger.info("{0} : requesting ticker information from database (table='ticker_infos'), for ticker : '{1}'".format(instance_name, ticker))
    try:        
        with sql_conn.cursor() as cur:
            cur.execute(
                "SELECT info FROM ticker_infos WHERE ticker = %s LIMIT 1;",
                (ticker,)
            )
            row = cur.fetchone()
            if row and row[0]:
                from json import loads as jsonLoads
                # row[0] is JSON or text — parse if needed
                info = row[0] if isinstance(row[0], dict) else jsonLoads(row[0])
                return info
            else:
                logger.info("{0}: no record found in database (table='ticker_infos'), for ticker '{1}'".format(instance_name, ticker))
                return None
    except Exception as e:
        logger.error("{0} : unable to get ticker information from database (table='ticker_infos'), for ticker : '{1}' -> {2}".format(instance_name, ticker, e))
        return None
    
def get_ticker_info(ticker: str, logger: object, sql_conn: object, instance_name: str) -> Optional[Any]:
    # trying to get ticker info from database first
    ticker_info = _get_db_ticker_info(ticker=ticker, logger=logger, sql_conn=sql_conn, instance_name=instance_name)
    if ticker_info is None:
        # if no ticker info found trying to get ticker info from yahoo finance
        ticker_info = _get_yf_ticker_info(ticker=ticker, logger=logger, sql_conn=sql_conn, instance_name=instance_name)
        if ticker_info is None:
            logger.error("{0} : unable to get ticker information, for ticker : '{1}', please do manual research...".format(instance_name, ticker))
    return ticker_info

def normalize_timezone(df: pd.DataFrame, ticker: str, logger: object, sql_conn: object, instance_name: str) -> pd.DataFrame:
    """
    Normalize Yahoo Finance dataframe timezone based on exchange suffix.

    - Detects timezone via EXCHANGE_MAP → exchange_calendars.
    - Localizes timestamps to exchange's timezone.
    - Converts to target timezone (default UTC).

    Args:
        df (pd.DataFrame): OHLCV dataframe from yfinance.
        ticker (str): Yahoo Finance ticker (e.g., 'AAPL', 'TSLA', 'BTC-USD', 'AIR.PA').
        logger (logging.Logger, optional): Optional logger.
        instance_name: name of the caller
    Returns:
        pd.DataFrame: With DatetimeIndex normalized to target_tz.
    """
    # relative import
    from sys import path;path.extend("..")
    from src.utils.trading_calendar import get_calendar

    if df is None or df.empty:
        if logger: logger.warning(f"{0} : empty dataframe, skipping dataframe timezone normalization for ticker : '{1}'...".format(instance_name, ticker))
        return df

    # localize exchange tz if missing
    if df.index.tz is None:
        exch_tz = None
        # trying to determine exchange timezone using exchange_calendars first
        exch_calendar = get_calendar(ticker=ticker, logger=logger, instance_name=instance_name, return_default=False)
        if exch_calendar:
            exch_tz = exch_calendar.tz.zone
        else:
            # trying to determine exchange timezone using database record else using yahoo finance request
            ticker_info = get_ticker_info(ticker=ticker, logger=logger, sql_conn=sql_conn, instance_name=instance_name)
            if ticker_info:
                exch_tz = ticker_info.get("exchangeTimezoneName", None)

        if exch_tz is None:
            logger.error("{0} : unable to get timezone information, for ticker : '{1}'".format(instance_name, ticker))
            logger.error("{0} : critical error, exiting...".format(instance_name))
            exit(1)
            
        try:
            df.index = df.index.tz_localize(exch_tz, ambiguous="infer")
            df.index = df.index.tz_convert('UTC')
            logger.info("{0} : date index timezone normalized to 'UTC' from '{1}', for ticker : '{2}' (rows={3})".format(instance_name, exch_tz, ticker, len(df)))
        except Exception as e:
            logger.error("{0} : timezone normalization, failed for ticker : '{1}' -> {2}".format(instance_name, ticker, e))
            logger.error("{0} : critical error, exiting...".format(instance_name))
            exit(1)

    return df
