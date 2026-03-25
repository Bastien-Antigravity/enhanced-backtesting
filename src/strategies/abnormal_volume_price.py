from scipy.stats import median_abs_deviation # -> abnormarl volume / price 


        ## Check for abnormal volumes
        #if 'volume' in clean_data.columns:
        #    pct_changes_volume = clean_data.loc[valid_mask, 'volume'].pct_change()
        #    window = 10
        #    rolling_median = pct_changes_volume.rolling(window, min_periods=1).median()
        #    rolling_mad = pct_changes_volume.rolling(window, min_periods=1).apply(
        #        lambda x: median_abs_deviation(x, scale='normal')
        #    )
        #    abnormal_mask_volume = (pct_changes_volume - rolling_median).abs() > 3 * rolling_mad
        #    if abnormal_mask_volume.any():
        #        issues.append("Abnormal volume change detected for ticker '{0}' : {1} occurence(s) found\n".format(ticker, abnormal_mask_volume.sum()))
        #        self.logger.error("{0} : abnormal volume change detected for ticker '{1}' : {2} occurence(s) found".format(self.Name, ticker, abnormal_mask_volume.sum()))
        ## Check for abnormal prices
        #if 'close' in clean_data.columns:
        #    pct_changes_price = clean_data.loc[valid_mask, 'close'].pct_change()
        #    window = 10
        #    rolling_median = pct_changes_price.rolling(window, min_periods=1).median()
        #    rolling_mad = pct_changes_price.rolling(window, min_periods=1).apply(
        #        lambda x: median_abs_deviation(x, scale='normal')
        #    )
        #    abnormal_mask_price = (pct_changes_price - rolling_median).abs() > 3 * rolling_mad
        #    if abnormal_mask_price.any():
        #        issues.append("Abnormal price change detected for ticker '{0}' : {1} occurence(s) found\n".format(ticker, abnormal_mask_price.sum()))
        #        self.logger.error("{0} : abnormal price change detected for ticker '{1}' : {2} occurence(s) found".format(self.Name, ticker, abnormal_mask_price.sum()))