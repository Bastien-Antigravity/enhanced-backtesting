-- Insert parameters for requested combinations
INSERT INTO backtest.regime_parameters 
(trading_style, asset_class, vol_lookback, stationarity_lookback, vol_zscore_high, vol_zscore_low, trend_threshold_strong, trend_threshold_weak, bb_overbought, bb_oversold, price_deviation_high, price_deviation_low, volume_lookback) VALUES
-- Scalping Parameters (Ultra-short term)
('scalping', 'crypto', 20, 15, 1.5, -1.0, 30.0, 10.0, 0.85, 0.15, 0.030, 0.010, 10),
('scalping', 'forex', 25, 20, 1.3, -1.2, 25.0, 12.0, 0.80, 0.20, 0.020, 0.008, 15),
('scalping', 'equity', 30, 25, 1.4, -1.1, 28.0, 15.0, 0.82, 0.18, 0.025, 0.012, 20),
('scalping', 'default', 25, 20, 1.4, -1.1, 25.0, 12.0, 0.80, 0.20, 0.025, 0.010, 15),

-- Day Trading Parameters (Intraday)
('day_trading', 'crypto', 63, 50, 1.2, -1.0, 25.0, 15.0, 0.80, 0.20, 0.050, 0.020, 30),
('day_trading', 'forex', 50, 40, 1.0, -1.0, 20.0, 10.0, 0.75, 0.25, 0.040, 0.015, 25),
('day_trading', 'equity', 60, 45, 1.1, -0.9, 22.0, 12.0, 0.78, 0.22, 0.045, 0.018, 30),
('day_trading', 'default', 55, 45, 1.0, -1.0, 20.0, 10.0, 0.80, 0.20, 0.050, 0.020, 25),

-- Swing Trading Parameters (Multi-day to weeks)
('swing_trading', 'crypto', 126, 100, 0.8, -0.8, 18.0, 8.0, 0.70, 0.30, 0.080, 0.030, 50),
('swing_trading', 'forex', 100, 80, 0.7, -0.7, 15.0, 6.0, 0.68, 0.32, 0.060, 0.025, 40),
('swing_trading', 'equity', 120, 95, 0.8, -0.7, 17.0, 7.0, 0.70, 0.30, 0.075, 0.028, 45),
('swing_trading', 'default', 126, 100, 0.8, -0.8, 18.0, 8.0, 0.70, 0.30, 0.080, 0.030, 50),

-- Position Trading Parameters (Weeks to months)
('position_trading', 'crypto', 252, 200, 0.6, -0.6, 15.0, 5.0, 0.65, 0.35, 0.120, 0.050, 100),
('position_trading', 'forex', 200, 160, 0.5, -0.5, 12.0, 4.0, 0.62, 0.38, 0.090, 0.040, 80),
('position_trading', 'equity', 240, 190, 0.6, -0.5, 14.0, 5.0, 0.65, 0.35, 0.110, 0.045, 90),
('position_trading', 'default', 252, 200, 0.6, -0.6, 15.0, 5.0, 0.65, 0.35, 0.120, 0.050, 100);