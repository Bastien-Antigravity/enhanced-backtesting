#!/usr/bin/env python
# coding:utf-8

import pandas as pd
import os
from datetime import datetime


class ResultsVisualizer:
    """
    An enhanced HTML report generator from backtesting bt._results
    with interactive charts, performance analytics, and export capabilities.
    """
    
    Name = "ResultsVisualizer"
    
    def __init__(self, config, logger, name=None):
        if name is not None:
            self.Name = name
        self.config = config
        self.logger = logger
        self._color_scheme = {
            'primary': '#11998e',
            'secondary': '#38ef7d',
            'positive': '#27ae60',
            'negative': '#e74c3c',
            'warning': '#f39c12',
            'background': '#f8f9fa'
        }

    def create_report(self, ticker, backtest, stats, trades, filename='backtest_report.html', 
                     include_plots=True, include_trades=True, include_analytics=True):
        """Generate enhanced HTML report with multiple sections and interactive elements"""
        
        if stats is None:
            self.logger.error(f"{self.Name}: unable to get backtest stats for ticker '{ticker}', report generation cancelled...")
            return None
        
        try:
            # Generate components
            strategy_name = backtest.__class__.__name__
            strategy_params = self._get_strategy_params(backtest)
            
            # Generate chart if requested
            chart_html = ""
            if include_plots:
                chart_html = self._generate_chart_html(backtest)
            
            # Generate statistics section
            stats_html = self._generate_stats_html(stats)
            
            # Generate trades table if requested
            trades_table_html = ""
            if include_trades and trades is not None and not trades.empty:
                trades_table_html = self._generate_trades_table(trades)
            
            # Generate analytics if requested
            analytics_html = ""
            if include_analytics and trades is not None and not trades.empty:
                analytics_html = self._generate_analytics_html(trades, stats)
            
            # Create the enhanced report
            html_content = self._create_html_template(
                strategy_name=strategy_name,
                strategy_params=strategy_params,
                chart_html=chart_html,
                stats_html=stats_html,
                trades_table_html=trades_table_html,
                analytics_html=analytics_html,
                ticker=ticker
            )
            
            # Ensure directory exists
            os.makedirs(os.path.dirname(os.path.abspath(filename)), exist_ok=True)
            
            # Save to file
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            self.logger.info(f"{self.Name}: Enhanced report saved to: {filename}")
            return filename
            
        except Exception as e:
            self.logger.error(f"{self.Name}: Error generating report: {str(e)}")
            return None

    def _generate_chart_html(self, strategy):
        """Generate the main strategy chart"""
        try:
            import tempfile
            
            temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False, encoding='utf-8')
            temp_filename = temp_file.name
            temp_file.close()
            
            # Generate standard backtesting.py plot
            strategy.plot(filename=temp_filename, open_browser=False)
            
            # Read the generated chart
            with open(temp_filename, 'r', encoding='utf-8') as f:
                chart_html = f.read()
            
            # Clean up temporary file
            try:
                os.unlink(temp_filename)
            except Exception:
                pass
            
            # Enhance the chart with additional styling
            chart_html = self._enhance_chart_html(chart_html)
            
            return chart_html
            
        except Exception as e:
            self.logger.warning(f"{self.Name}: Could not generate chart: {str(e)}")
            return f'<div style="text-align: center; padding: 40px; color: #666;">Chart generation failed: {str(e)}</div>'

    def _enhance_chart_html(self, chart_html):
        """Add additional styling and functionality to the chart"""
        # This is a simple enhancement - you could add more interactive features here
        enhanced_html = chart_html.replace(
            '<head>',
            '<head><style>.bk-root .bk-tooltip { font-size: 12px; }</style>'
        )
        return enhanced_html

    def _get_strategy_params(self, strategy):
        """Extract strategy parameters for display"""
        try:
            params = {}
            for key, value in strategy.__dict__.items():
                if not key.startswith('_') and not callable(value):
                    if isinstance(value, (int, float, str, bool)):
                        params[key] = value
                    else:
                        params[key] = str(value)
            return params
        except Exception:
            return {}

    def _generate_stats_html(self, stats):
        """Generate HTML for performance statistics with enhanced formatting"""

        # Categorize metrics for better organization
        metrics_categories = {
            'Overview': [
                ('Start', str(stats.get('Start', 'N/A')), ''),
                ('End', str(stats.get('End', 'N/A')), ''),
                ('Duration', str(stats.get('Duration', 'N/A')), ''),
                ('Exposure Time [%]', f"{stats.get('Exposure Time [%]', 0):.2f}%", ''),
            ],
            'Returns': [
                ('Equity Final [$]', f"${stats.get('Equity Final [$]', 0):,.2f}", ''),
                ('Equity Peak [$]', f"${stats.get('Equity Peak [$]', 0):,.2f}", ''),
                ('Return [%]', f"{stats.get('Return [%]', 0):.2f}%", 'positive' if stats.get('Return [%]', 0) > 0 else 'negative'),
                ('Buy & Hold Return [%]', f"{stats.get('Buy & Hold Return [%]', 0):.2f}%", 'positive' if stats.get('Buy & Hold Return [%]', 0) > 0 else 'negative'),
                ('Return (Ann.) [%]', f"{stats.get('Return (Ann.) [%]', 0):.2f}%", 'positive' if stats.get('Return (Ann.) [%]', 0) > 0 else 'negative'),
            ],
            'Risk Metrics': [
                ('Volatility (Ann.) [%]', f"{stats.get('Volatility (Ann.) [%]', 0):.2f}%", ''),
                ('Sharpe Ratio', f"{stats.get('Sharpe Ratio', 0):.2f}", 'positive' if stats.get('Sharpe Ratio', 0) > 0 else 'negative'),
                ('Sortino Ratio', f"{stats.get('Sortino Ratio', 0):.2f}", 'positive' if stats.get('Sortino Ratio', 0) > 0 else 'negative'),
                ('Calmar Ratio', f"{stats.get('Calmar Ratio', 0):.2f}", 'positive' if stats.get('Calmar Ratio', 0) > 0 else 'negative'),
                ('Max. Drawdown [%]', f"{stats.get('Max. Drawdown [%]', 0):.2f}%", 'negative'),
                ('Avg. Drawdown [%]', f"{stats.get('Avg. Drawdown [%]', 0):.2f}%", 'negative'),
            ],
            'Trade Analysis': [
                ('# Trades', str(stats.get('# Trades', 0)), ''),
                ('Win Rate [%]', f"{stats.get('Win Rate [%]', 0):.2f}%", 'positive' if stats.get('Win Rate [%]', 0) > 50 else ''),
                ('Best Trade [%]', f"{stats.get('Best Trade [%]', 0):.2f}%", 'positive'),
                ('Worst Trade [%]', f"{stats.get('Worst Trade [%]', 0):.2f}%", 'negative'),
                ('Avg. Trade [%]', f"{stats.get('Avg. Trade [%]', 0):.2f}%", 'positive' if stats.get('Avg. Trade [%]', 0) > 0 else 'negative'),
                ('Profit Factor', f"{stats.get('Profit Factor', 0):.2f}", 'positive' if stats.get('Profit Factor', 0) > 1 else 'negative'),
                ('Expectancy [%]', f"{stats.get('Expectancy [%]', 0):.2f}%", 'positive' if stats.get('Expectancy [%]', 0) > 0 else 'negative'),
                ('SQN', f"{stats.get('SQN', 0):.2f}", 'positive' if stats.get('SQN', 0) > 0 else 'negative'),
            ]
        }

        html = ''
        for category, metrics in metrics_categories.items():
            html += f'<div class="metric-category">'
            html += f'<h4 class="category-title">{category}</h4>'
            html += '<div class="category-metrics">'

            for metric in metrics:
                label, value, css_class = metric
                html += f'''
                <div class="stat-row">
                    <span class="stat-label">{label}</span>
                    <span class="stat-value {css_class}">{value}</span>
                </div>
                '''

            html += '</div></div>'

        return html

    def _generate_trades_table(self, trades_df):
        """Generate enhanced HTML table for trades with sorting and filtering"""
        if trades_df.empty:
            return "<div class='no-data'>No trades executed</div>"
        
        # Create a copy to avoid modifying original data
        trades_display = trades_df.copy()
        
        # Format specific columns
        for col in trades_display.columns:
            if 'Date' in col:
                trades_display[col] = trades_display[col].apply(
                    lambda x: x.strftime('%Y-%m-%d %H:%M') if pd.notna(x) and hasattr(x, 'strftime') else str(x)
                )
            elif 'Price' in col:
                trades_display[col] = trades_display[col].apply(
                    lambda x: f"${x:.2f}" if isinstance(x, (int, float)) else str(x)
                )
            elif 'PnL' in col or 'Return' in col:
                trades_display[col] = trades_display[col].apply(
                    lambda x: self._format_trade_value(x, col)
                )
        
        html = '<div class="table-container">'
        html += '<table class="trades-table">'
        
        # Header
        html += '<thead><tr>'
        for col in trades_display.columns:
            html += f'<th data-sort="{col}">{col} <span class="sort-icon">↕</span></th>'
        html += '</tr></thead>'
        
        # Body
        html += '<tbody>'
        for _, row in trades_display.iterrows():
            html += '<tr>'
            for col in trades_display.columns:
                value = row[col]
                css_class = ''
                
                # Add color coding for PnL and Return columns
                if 'PnL' in col or 'Return' in col:
                    original_value = trades_df.loc[_, col]
                    if isinstance(original_value, (int, float)):
                        css_class = 'positive-pnl' if original_value > 0 else 'negative-pnl' if original_value < 0 else ''
                
                html += f'<td class="{css_class}">{value}</td>'
            html += '</tr>'
        
        html += '</tbody></table></div>'
        return html

    def _format_trade_value(self, value, col_name):
        """Format trade values for display"""
        if isinstance(value, (int, float)):
            if 'PnL' in col_name:
                return f"${value:+,.2f}"
            elif 'Return' in col_name:
                return f"{value:+.2f}%"
        return str(value)

    def _generate_analytics_html(self, trades_df, stats):
        """Generate additional analytics and visualizations"""
        if trades_df.empty or trades_df is None:
            return "<div class='no-data'>No trades data available for analytics</div>"

        try:
            html = '<div class="analytics-grid">'

            # Win/Loss distribution - this should always work
            winloss_html = self._generate_win_loss_analysis(trades_df)
            if winloss_html:
                html += winloss_html

            # Trade performance - this should always work
            performance_html = self._generate_trade_performance(trades_df)
            if performance_html:
                html += performance_html

            # Monthly performance - only if we have time data
            if 'ExitTime' in trades_df.columns or 'EntryTime' in trades_df.columns:
                monthly_html = self._generate_monthly_performance(trades_df)
                if monthly_html:
                    html += monthly_html

            # Trade duration analysis - only if we have both entry and exit times
            if 'EntryTime' in trades_df.columns and 'ExitTime' in trades_df.columns:
                duration_html = self._generate_trade_duration_analysis(trades_df)
                if duration_html:
                    html += duration_html

            html += '</div>'
            return html if html != '<div class="analytics-grid"></div>' else "<div class='no-data'>No analytics data available</div>"

        except Exception as e:
            self.logger.warning(f"{self.Name}: Analytics generation failed: {str(e)}")
            return f"<div class='no-data'>Analytics generation failed: {str(e)}</div>"

    def _generate_monthly_performance(self, trades_df):
        """Generate monthly performance summary using ExitTime"""
        try:
            # Use ExitTime if available, otherwise EntryTime
            time_column = 'ExitTime' if 'ExitTime' in trades_df.columns else 'EntryTime'

            if time_column not in trades_df.columns or 'PnL' not in trades_df.columns:
                return ""

            trades_df = trades_df.copy()

            # Convert to datetime and extract month
            trades_df['Month'] = pd.to_datetime(trades_df[time_column]).dt.to_period('M')

            monthly_stats = trades_df.groupby('Month').agg({
                'PnL': ['sum', 'count'],
            }).round(2)

            monthly_stats.columns = ['Total P&L', 'Trade Count']
            monthly_stats['Win Rate'] = (trades_df.groupby('Month')['PnL']
                                       .apply(lambda x: (x > 0).sum() / len(x) * 100)
                                       .round(2))

            # Format for display
            monthly_html = '<div class="monthly-performance">'
            monthly_html += '<h5>Monthly Performance</h5>'
            monthly_html += '<div class="monthly-table">'

            for month, row in monthly_stats.iterrows():
                pnl_class = 'profit' if row['Total P&L'] > 0 else 'loss'
                monthly_html += f'''
                <div class="monthly-row">
                    <span class="month">{month}</span>
                    <span class="pnl {pnl_class}">${row['Total P&L']:+.2f}</span>
                    <span class="count">{int(row['Trade Count'])} trades</span>
                    <span class="win-rate">{row['Win Rate']:.1f}%</span>
                </div>
                '''

            monthly_html += '</div></div>'

            full_html = f'''
            <div class="analytics-card">
                <h4>📅 Monthly Performance</h4>
                {monthly_html}
            </div>
            '''

            return full_html

        except Exception as e:
            self.logger.warning(f"{self.Name}: Monthly performance generation failed: {str(e)}")
            return ""

    def _generate_trade_duration_analysis(self, trades_df):
        """Generate trade duration analysis using EntryTime and ExitTime"""
        try:
            if 'EntryTime' not in trades_df.columns or 'ExitTime' not in trades_df.columns:
                return ""

            trades_df = trades_df.copy()
            trades_df['EntryTime'] = pd.to_datetime(trades_df['EntryTime'])
            trades_df['ExitTime'] = pd.to_datetime(trades_df['ExitTime'])
            trades_df['Duration'] = (trades_df['ExitTime'] - trades_df['EntryTime']).dt.total_seconds() / 3600  # in hours

            avg_duration = trades_df['Duration'].mean()
            min_duration = trades_df['Duration'].min()
            max_duration = trades_df['Duration'].max()

            # Convert to days/hours for better display
            def format_duration(hours):
                days = hours // 24
                remaining_hours = hours % 24
                if days > 0:
                    return f"{int(days)}d {int(remaining_hours)}h"
                else:
                    return f"{int(hours)}h"

            html = f'''
            <div class="analytics-card">
                <h4>⏱️ Trade Duration</h4>
                <div class="metric-display">
                    <div class="metric-value">{format_duration(avg_duration)}</div>
                    <div class="metric-label">Average Duration</div>
                </div>
                <div class="metric-grid">
                    <div class="metric-item">
                        <div class="metric-value">{format_duration(min_duration)}</div>
                        <div class="metric-label">Shortest</div>
                    </div>
                    <div class="metric-item">
                        <div class="metric-value">{format_duration(max_duration)}</div>
                        <div class="metric-label">Longest</div>
                    </div>
                </div>
            </div>
            '''
            return html

        except Exception as e:
            self.logger.warning(f"{self.Name}: Trade duration analysis failed: {str(e)}")
            return ""

    def _generate_win_loss_analysis(self, trades_df):
        """Generate win/loss analysis"""
        try:
            if 'PnL' not in trades_df.columns:
                return ""

            winning_trades = trades_df[trades_df['PnL'] > 0]
            losing_trades = trades_df[trades_df['PnL'] < 0]
            total_trades = len(trades_df)

            if total_trades == 0:
                return ""

            win_rate = (len(winning_trades) / total_trades * 100)
            loss_rate = (len(losing_trades) / total_trades * 100)
            avg_win = winning_trades['PnL'].mean() if not winning_trades.empty else 0
            avg_loss = losing_trades['PnL'].mean() if not losing_trades.empty else 0

            html = f'''
            <div class="analytics-card">
                <h4>📊 Win/Loss Analysis</h4>
                <div class="win-loss-stats">
                    <div class="win-loss-item">
                        <span class="label">Win Rate:</span>
                        <span class="value profit">{win_rate:.1f}%</span>
                    </div>
                    <div class="win-loss-item">
                        <span class="label">Loss Rate:</span>
                        <span class="value loss">{loss_rate:.1f}%</span>
                    </div>
                    <div class="win-loss-item">
                        <span class="label">Avg Win:</span>
                        <span class="value profit">${avg_win:+.2f}</span>
                    </div>
                    <div class="win-loss-item">
                        <span class="label">Avg Loss:</span>
                        <span class="value loss">${avg_loss:+.2f}</span>
                    </div>
                </div>
            </div>
            '''
            return html

        except Exception as e:
            self.logger.warning(f"{self.Name}: Win/loss analysis failed: {str(e)}")
            return ""

    def _generate_trade_performance(self, trades_df):
        """Generate trade performance summary"""
        try:
            if 'PnL' not in trades_df.columns:
                return ""

            total_trades = len(trades_df)
            if total_trades == 0:
                return ""

            best_trade = trades_df['PnL'].max()
            worst_trade = trades_df['PnL'].min()
            avg_trade = trades_df['PnL'].mean()
            total_pnl = trades_df['PnL'].sum()

            html = f'''
            <div class="analytics-card">
                <h4>📈 Trade Performance</h4>
                <div class="performance-stats">
                    <div class="performance-item">
                        <span class="label">Total P&L:</span>
                        <span class="value { 'profit' if total_pnl > 0 else 'loss' }">${total_pnl:+.2f}</span>
                    </div>
                    <div class="performance-item">
                        <span class="label">Best Trade:</span>
                        <span class="value profit">${best_trade:+.2f}</span>
                    </div>
                    <div class="performance-item">
                        <span class="label">Worst Trade:</span>
                        <span class="value loss">${worst_trade:+.2f}</span>
                    </div>
                    <div class="performance-item">
                        <span class="label">Avg Trade:</span>
                        <span class="value { 'profit' if avg_trade > 0 else 'loss' }">${avg_trade:+.2f}</span>
                    </div>
                </div>
            </div>
            '''
            return html

        except Exception as e:
            self.logger.warning(f"{self.Name}: Trade performance analysis failed: {str(e)}")
            return ""
    
    def _generate_additional_metrics(self, trades_df, stats):
        """Generate additional performance metrics"""
        try:
            if 'PnL' not in trades_df.columns:
                return ""
            
            total_trades = len(trades_df)
            if total_trades == 0:
                return ""
            
            # Calculate additional metrics
            best_trade = trades_df['PnL'].max()
            worst_trade = trades_df['PnL'].min()
            avg_trade = trades_df['PnL'].mean()
            
            html = f'''
            <div class="analytics-card">
                <h4>📈 Trade Performance</h4>
                <div class="metric-grid">
                    <div class="metric-item">
                        <div class="metric-value positive">${best_trade:+.2f}</div>
                        <div class="metric-label">Best Trade</div>
                    </div>
                    <div class="metric-item">
                        <div class="metric-value negative">${worst_trade:+.2f}</div>
                        <div class="metric-label">Worst Trade</div>
                    </div>
                    <div class="metric-item">
                        <div class="metric-value { 'positive' if avg_trade > 0 else 'negative' }">${avg_trade:+.2f}</div>
                        <div class="metric-label">Avg Trade</div>
                    </div>
                    <div class="metric-item">
                        <div class="metric-value">{total_trades}</div>
                        <div class="metric-label">Total Trades</div>
                    </div>
                </div>
            </div>
            '''
            return html
            
        except Exception as e:
            self.logger.warning(f"{self.Name}: Additional metrics generation failed: {str(e)}")
            return ""


    def _create_html_template(self, strategy_name, strategy_params, chart_html, stats_html, 
                             trades_table_html, analytics_html, ticker):
        """Create the main HTML template"""

        params_html = ""
        if strategy_params:
            params_html = '<div class="strategy-params"><h4>Strategy Parameters</h4>'
            for key, value in strategy_params.items():
                params_html += f'<div class="param-row"><span class="param-name">{key}:</span><span class="param-value">{value}</span></div>'
            params_html += '</div>'

        return f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Backtest Report : {ticker} - {strategy_name}</title>
        <style>
            {self._get_css_styles()}
        </style>
    </head>
    <body>
        <div class="container-fluid">
            <header>
                <h1>📊 Backtest Report</h1>
                <div class="subtitle">{strategy_name} - {ticker}</div>
                <div class="report-meta">Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</div>
            </header>

            <div class="row">
                <div class="col-lg-3 col-md-4 col-12 mb-3 sticky-sidebar">
                    <div class="sidebar">
                        {params_html}
                        <div class="performance-section">
                            <h3 class="section-title">Performance Metrics</h3>
                            {stats_html}
                        </div>
                    </div>
                </div>

                <div class="col-lg-9">
                    <div class="content">
                        <ul class="nav-tabs">
                            <li class="nav-item">
                                <a class="nav-link active" data-tab="chartTab">Strategy Chart</a>
                            </li>
                            <li class="nav-item">
                                <a class="nav-link" data-tab="tradesTab">Trade History</a>
                            </li>
                            <li class="nav-item">
                                <a class="nav-link" data-tab="analyticsTab">Analytics</a>
                            </li>
                        </ul>

                        <div id="chartTab" class="tab-content active">
                            <div class="chart-wrapper">
                                {chart_html}
                            </div>
                        </div>

                        <div id="tradesTab" class="tab-content">
                            <div class="section-header">
                                <h3>Trade History</h3>
                                <div class="table-controls">
                                    <input type="text" id="tradeSearch" placeholder="Search trades..." class="search-input">
                                </div>
                            </div>
                            <div class="table-container-wrapper">
                                {trades_table_html}
                            </div>
                        </div>

                        <div id="analyticsTab" class="tab-content">
                            <div class="section-header">
                                <h3>Performance Analytics</h3>
                            </div>
                            {analytics_html}
                        </div>
                    </div>
                </div>
            </div>
        </div>

        <script>
            {self._get_js_scripts()}
        </script>
    </body>
    </html>
    """

    def _get_css_styles(self):
        """Return enhanced CSS styles with green color scheme"""
        return f"""
         /* ... existing styles ... */

        .analytics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 1rem;
            margin-top: 1rem;
        }}
    
        .analytics-card {{
            background: white;
            padding: 1.5rem;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
            border-left: 4px solid #11998e;
        }}
    
        .analytics-card h4 {{
            margin-bottom: 1rem;
            color: #11998e;
            border-bottom: 1px solid #eee;
            padding-bottom: 0.5rem;
        }}
    
        .metric-display {{
            text-align: center;
            padding: 1rem;
            margin-bottom: 1rem;
            background: #f8f9fa;
            border-radius: 6px;
        }}
    
        .metric-value {{
            font-size: 2rem;
            font-weight: bold;
            margin-bottom: 0.5rem;
            color: #333;
        }}
    
        .metric-value.positive {{
            color: #11998e;
        }}
    
        .metric-value.negative {{
            color: #e74c3c;
        }}
    
        .metric-label {{
            color: #666;
            font-size: 0.9rem;
        }}
    
        .metric-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 1rem;
        }}
    
        .metric-item {{
            text-align: center;
            padding: 1rem;
            background: #f8f9fa;
            border-radius: 6px;
            border: 1px solid #e9ecef;
        }}
    
        .metric-item .metric-value {{
            font-size: 1.3rem;
            margin-bottom: 0.3rem;
        }}
    
        .metric-item .metric-label {{
            font-size: 0.8rem;
            color: #666;
        }}
    
        .analytics-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 0.8rem;
        }}
    
        .analytics-table th {{
            background: #11998e;
            color: white;
            padding: 8px;
            text-align: left;
            font-weight: 600;
        }}
    
        .analytics-table td {{
            padding: 8px;
            border-bottom: 1px solid #eee;
        }}
    
        .analytics-table tr:hover {{
            background: #f8f9fa;
        }}
    
        .no-data {{
            text-align: center;
            color: #999;
            padding: 40px;
            font-style: italic;
            background: #f8f9fa;
            border-radius: 8px;
            border: 2px dashed #ddd;
        }}

        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background-color: #f5f5f5;
            color: #333;
            line-height: 1.6;
        }}

        .container-fluid {{
            padding: 20px;
            max-width: 100%;
        }}

        header {{
            background: linear-gradient(135deg, #38ef7d 0%, #11998e 100%);
            color: white;
            text-align: center;
            border-radius: 10px;
            margin-bottom: 2rem;
            padding: 30px;
            position: relative;
        }}

        h1 {{
            font-size: 2.5rem;
            margin-bottom: 0.5rem;
        }}

        .subtitle {{
            font-size: 1.2rem;
            opacity: 0.9;
        }}

        .report-meta {{
            font-size: 0.9rem;
            opacity: 0.8;
            font-style: italic;
        }}

        .row {{
            display: flex;
            gap: 20px;
        }}

        .col-lg-3 {{
            flex: 0 0 350px;
        }}

        .col-lg-9 {{
            flex: 1;
            min-width: 0;
        }}

        .sticky-sidebar {{
            position: sticky;
            top: 2rem;
            align-self: flex-start;
            overflow-y: auto;
            max-height: calc(100vh - 4rem);
        }}

        .sidebar {{
            background: white;
            padding: 1.5rem;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
        }}

        .performance-section {{
            margin-top: 1rem;
        }}

        .section-title {{
            font-size: 1.3rem;
            margin-bottom: 1rem;
            color: #11998e;
            border-bottom: 2px solid #11998e;
            padding-bottom: 0.5rem;
        }}

        .metric-category {{
            margin-bottom: 1.5rem;
        }}

        .category-title {{
            font-size: 1.1rem;
            color: #555;
            margin-bottom: 0.8rem;
            padding-bottom: 0.3rem;
            border-bottom: 1px solid #eee;
        }}

        .stat-row {{
            display: flex;
            justify-content: space-between;
            padding: 10px 0;
            border-bottom: 1px solid #f8f9fa;
            transition: background-color 0.2s;
        }}

        .stat-row:hover {{
            background-color: #f8f9fa;
        }}

        .stat-row:last-child {{
            border-bottom: none;
        }}

        .stat-label {{
            color: #666;
            font-size: 13px;
            flex: 1;
        }}

        .stat-value {{
            font-weight: 600;
            color: #333;
            font-size: 13px;
            flex-shrink: 0;
            margin-left: 10px;
        }}

        .stat-value.positive {{
            color: #11998e;
        }}

        .stat-value.negative {{
            color: #e74c3c;
        }}

        .content {{
            background: white;
            padding: 1.5rem;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1);
        }}

        .nav-tabs {{
            display: flex;
            list-style: none;
            border-bottom: 2px solid #e9ecef;
            margin-bottom: 1.5rem;
            padding: 0;
            flex-wrap: wrap;
        }}

        .nav-item {{
            margin-right: 5px;
            margin-bottom: 5px;
        }}

        .nav-link {{
            display: block;
            padding: 12px 20px;
            text-decoration: none;
            color: #666;
            border: 1px solid transparent;
            border-bottom: none;
            border-radius: 5px 5px 0 0;
            cursor: pointer;
            transition: all 0.3s ease;
            font-size: 14px;
        }}

        .nav-link:hover {{
            background: #f8f9fa;
            color: #11998e;
        }}

        .nav-link.active {{
            background: #11998e;
            color: white;
            font-weight: 600;
        }}

        .tab-content {{
            display: none;
        }}

        .tab-content.active {{
            display: block;
        }}

        .chart-wrapper {{
            width: 100%;
            min-height: 600px;
        }}

        .chart-wrapper iframe {{
            width: 100%;
            height: 700px;
            border: none;
            border-radius: 8px;
        }}

        /* Enhanced Table Styles */
        .table-container-wrapper {{
            width: 100%;
            overflow-x: auto;
            border: 1px solid #e9ecef;
            border-radius: 5px;
            background: white;
        }}

        .table-container {{
            min-width: 100%;
            width: max-content;
        }}

        .trades-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
            min-width: 800px;
        }}

        .trades-table th {{
            padding: 12px 10px;
            text-align: left;
            background: #11998e;
            color: white;
            font-weight: 600;
            border-bottom: 2px solid #0d7a6f;
            position: sticky;
            top: 0;
            z-index: 10;
            cursor: pointer;
            user-select: none;
            white-space: nowrap;
        }}

        .trades-table th:hover {{
            background: #0d7a6f;
        }}

        .trades-table td {{
            padding: 10px;
            border-bottom: 1px solid #f0f0f0;
            white-space: nowrap;
        }}

        .trades-table tr:hover {{
            background: #f9f9f9;
        }}

        .positive-pnl {{
            color: #11998e;
            font-weight: 600;
        }}

        .negative-pnl {{
            color: #e74c3c;
            font-weight: 600;
        }}

        .section-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 1rem;
            flex-wrap: wrap;
            gap: 1rem;
        }}

        .section-header h3 {{
            color: #11998e;
            margin: 0;
        }}

        .search-input {{
            padding: 8px 12px;
            border: 1px solid #ddd;
            border-radius: 4px;
            font-size: 14px;
            min-width: 200px;
        }}

        .analytics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 1rem;
            margin-top: 1rem;
        }}

        .analytics-card {{
            background: #f8f9fa;
            padding: 1.5rem;
            border-radius: 8px;
            border-left: 4px solid #11998e;
        }}

        .analytics-card h4 {{
            margin-bottom: 1rem;
            color: #555;
        }}

        .strategy-params {{
            margin-bottom: 1.5rem;
            padding-bottom: 1rem;
            border-bottom: 1px solid #eee;
        }}

        .strategy-params h4 {{
            color: #11998e;
            margin-bottom: 1rem;
        }}

        .param-row {{
            display: flex;
            justify-content: space-between;
            padding: 5px 0;
            font-size: 13px;
        }}

        .param-name {{
            color: #666;
        }}

        .param-value {{
            font-weight: 600;
            color: #333;
        }}

        .no-data {{
            text-align: center;
            color: #999;
            padding: 40px;
            font-style: italic;
        }}

        .sort-icon {{
            margin-left: 5px;
            opacity: 0.6;
        }}

        /* Scrollbar styling */
        .table-container-wrapper::-webkit-scrollbar {{
            height: 8px;
        }}

        .table-container-wrapper::-webkit-scrollbar-track {{
            background: #f1f1f1;
            border-radius: 0 0 5px 5px;
        }}

        .table-container-wrapper::-webkit-scrollbar-thumb {{
            background: #11998e;
            border-radius: 4px;
        }}

        .table-container-wrapper::-webkit-scrollbar-thumb:hover {{
            background: #0d7a6f;
        }}

        @media (max-width: 992px) {{
            .row {{
                flex-direction: column;
            }}

            .col-lg-3, .col-lg-9 {{
                flex: 1 1 100%;
            }}

            .sticky-sidebar {{
                position: static;
                max-height: none;
                margin-bottom: 2rem;
            }}

            .analytics-grid {{
                grid-template-columns: 1fr;
            }}

            .trades-table {{
                min-width: 1000px;
            }}
        }}

        @media (max-width: 768px) {{
            .container-fluid {{
                padding: 10px;
            }}

            header {{
                padding: 20px;
            }}

            h1 {{
                font-size: 2rem;
            }}

            .content {{
                padding: 1rem;
            }}

            .nav-tabs {{
                flex-direction: column;
            }}

            .nav-item {{
                margin-bottom: 5px;
            }}

            .nav-link {{
                border-radius: 5px;
                text-align: center;
            }}
        }}
        """

    def _get_js_scripts(self):
        """Return JavaScript for interactive features"""
        return """
        document.addEventListener('DOMContentLoaded', function() {
            // Tab functionality
            const navLinks = document.querySelectorAll('.nav-link');
            navLinks.forEach(link => {
                link.addEventListener('click', function(e) {
                    e.preventDefault();
                    
                    // Remove active from all
                    navLinks.forEach(l => l.classList.remove('active'));
                    document.querySelectorAll('.tab-content').forEach(tc => tc.classList.remove('active'));
                    
                    // Add active to clicked
                    this.classList.add('active');
                    const tabId = this.getAttribute('data-tab');
                    document.getElementById(tabId).classList.add('active');
                });
            });

            // Table sorting
            const tableHeaders = document.querySelectorAll('th[data-sort]');
            tableHeaders.forEach(header => {
                header.addEventListener('click', function() {
                    const table = this.closest('table');
                    const column = this.getAttribute('data-sort');
                    const isNumeric = column.includes('PnL') || column.includes('Return') || column.includes('Price');
                    sortTable(table, Array.from(this.parentNode.cells).indexOf(this), isNumeric);
                });
            });

            // Search functionality
            const searchInput = document.getElementById('tradeSearch');
            if (searchInput) {
                searchInput.addEventListener('input', function() {
                    const searchTerm = this.value.toLowerCase();
                    const table = document.querySelector('.trades-table');
                    const rows = table.querySelectorAll('tbody tr');
                    
                    rows.forEach(row => {
                        const text = row.textContent.toLowerCase();
                        row.style.display = text.includes(searchTerm) ? '' : 'none';
                    });
                });
            }

            function sortTable(table, column, isNumeric) {
                const tbody = table.querySelector('tbody');
                const rows = Array.from(tbody.querySelectorAll('tr'));
                
                rows.sort((a, b) => {
                    let aValue = a.cells[column].textContent.trim();
                    let bValue = b.cells[column].textContent.trim();
                    
                    if (isNumeric) {
                        // Extract numeric value from formatted strings
                        aValue = extractNumber(aValue);
                        bValue = extractNumber(bValue);
                        return aValue - bValue;
                    } else {
                        return aValue.localeCompare(bValue);
                    }
                });
                
                // Clear and re-append sorted rows
                while (tbody.firstChild) {
                    tbody.removeChild(tbody.firstChild);
                }
                rows.forEach(row => tbody.appendChild(row));
            }

            function extractNumber(value) {
                // Remove currency symbols, commas, and percentage signs
                const cleaned = value.replace(/[$,%]/g, '');
                return parseFloat(cleaned) || 0;
            }
        });
        """
    
#================================================================
if __name__ == "__main__":
    from sys import argv
    from common.Helpers.helpers import init_logger
    
    name = "data_loader"

    if len(argv) > 1:
        name = argv[0]

    config, logger = init_logger(name=name, config_path="C://Users//Ruzava//Desktop//articDB//arcticDB.cfg")
    visualizer = ResultsVisualizer(config=config, logger=logger)


    from backtesting import Backtest, Strategy
    from backtesting.lib import crossover
    from backtesting.test import SMA, GOOG  

    class SmaCross(Strategy):
        n1 = 10
        n2 = 20 

        def init(self):
            close = self.data.Close
            self.sma1 = self.I(SMA, close, self.n1)
            self.sma2 = self.I(SMA, close, self.n2) 

        def next(self):
            if crossover(self.sma1, self.sma2):
                self.position.close()
                self.buy()
            elif crossover(self.sma2, self.sma1):
                self.position.close()
                self.sell() 


    bt = Backtest(GOOG, SmaCross,
                  cash=10000, commission=.002,
                  exclusive_orders=True)    

    stats = bt.run()

    filename = visualizer.create_report("GOOG", bt, stats, stats._trades, filename='goog_backtest_report.html')
    print(f"Report generated: {filename}")
