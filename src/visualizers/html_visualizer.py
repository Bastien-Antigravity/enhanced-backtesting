#!/usr/bin/env python
# coding:utf-8

import pandas as pd
import os
import json
from datetime import datetime
from .data_extractor import extract_backtest_data

class ResultsVisualizer:
    """
    Modernized HTML report generator using Bootstrap and Lightweight Charts.
    """
    
    Name = "ResultsVisualizer"
    
    def __init__(self, config, logger, name=None):
        if name is not None:
            self.Name = name
        self.config = config
        self.logger = logger
        self._template_path = os.path.join(os.path.dirname(__file__), 'report_template.html')

    def create_report(self, ticker, backtest, stats, trades, filename='backtest_report.html'):
        """Generate enhanced HTML report with Bootstrap and Lightweight Charts"""
        
        if stats is None:
            self.logger.error(f"{self.Name}: unable to get backtest stats for ticker '{ticker}'")
            return None
        
        try:
            # 1. Extract Data
            extracted_data = extract_backtest_data(backtest, stats)
            
            # 2. Generate Component HTML
            strategy_name = backtest.__class__.__name__
            stats_html = self._generate_stats_html(stats)
            params_html = self._generate_params_html(backtest)
            trades_html = self._generate_trades_table(trades)
            analytics_html = self._generate_analytics_blocks(trades, stats)
            
            # 3. Read Template
            with open(self._template_path, 'r', encoding='utf-8') as f:
                template = f.read()
            
            # 4. Inject Data
            html_content = template.replace('{{ticker}}', ticker)
            html_content = html_content.replace('{{strategy_name}}', strategy_name)
            html_content = html_content.replace('{{gen_date}}', datetime.now().strftime('%Y-%m-%d %H:%M'))
            html_content = html_content.replace('{{stats_html}}', stats_html)
            html_content = html_content.replace('{{params_html}}', params_html)
            html_content = html_content.replace('{{trades_html}}', trades_html)
            html_content = html_content.replace('{{analytics_html}}', analytics_html)
            html_content = html_content.replace('{{chart_json}}', json.dumps(extracted_data))
            
            # 5. Save Report
            os.makedirs(os.path.dirname(os.path.abspath(filename)), exist_ok=True)
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(html_content)
            
            self.logger.info(f"{self.Name}: Modernized report saved to: {filename}")
            return filename
            
        except Exception as e:
            self.logger.error(f"{self.Name}: Error generating report: {str(e)}")
            import traceback
            self.logger.debug(traceback.format_exc())
            return None

    def _generate_stats_html(self, stats):
        """Generate Bootstrap-styled stats rows"""
        metrics = [
            ('Total Return', f"{stats.get('Return [%]', 0):.2f}%", 'positive' if stats.get('Return [%]', 0) > 0 else 'negative'),
            ('Sharpe Ratio', f"{stats.get('Sharpe Ratio', 0):.2f}", ''),
            ('Max Drawdown', f"{stats.get('Max. Drawdown [%]', 0):.2f}%", 'negative'),
            ('Win Rate', f"{stats.get('Win Rate [%]', 0):.2f}%", ''),
            ('Total Trades', str(stats.get('# Trades', 0)), ''),
            ('Profit Factor', f"{stats.get('Profit Factor', 0):.2f}", ''),
        ]
        
        html = '<div class="list-group list-group-flush">'
        for label, value, css in metrics:
            html += f'''
            <div class="list-group-item d-flex justify-content-between align-items-center">
                <span class="text-muted small">{label}</span>
                <span class="font-weight-bold {css}">{value}</span>
            </div>'''
        html += '</div>'
        return html

    def _generate_params_html(self, strategy):
        """Extract and format strategy parameters"""
        html = '<div class="small">'
        for key, value in strategy.__dict__.items():
            if not key.startswith('_') and not callable(value):
                if isinstance(value, (int, float, str, bool)):
                    html += f'<div class="d-flex justify-content-between"><span>{key}:</span><span class="text-primary">{value}</span></div>'
        html += '</div>'
        return html

    def _generate_trades_table(self, trades_df):
        """Generate Bootstrap-styled trades table"""
        if trades_df is None or trades_df.empty:
            return '<div class="p-4 text-center text-muted italic">No trades executed</div>'
            
        html = '<div class="table-responsive"><table class="table table-hover table-sm mb-0">'
        html += '<thead class="thead-light"><tr><th>Time</th><th>Type</th><th>Price</th><th>PnL</th><th>Return</th></tr></thead><tbody>'
        
        for _, t in trades_df.iterrows():
            pnl_css = 'text-success' if t['PnL'] > 0 else 'text-danger' if t['PnL'] < 0 else ''
            row_type = 'BUY' if t['Size'] > 0 else 'SELL'
            html += f'''
            <tr>
                <td>{t['EntryTime'].strftime('%m-%d %H:%M')}</td>
                <td><span class="badge {'badge-primary' if row_type == 'BUY' else 'badge-danger'}">{row_type}</span></td>
                <td>{t['EntryPrice']:.2f}</td>
                <td class="{pnl_css} font-weight-bold">{t['PnL']:+.2f}</td>
                <td class="{pnl_css}">{t['Return [%]']:+.2f}%</td>
            </tr>'''
        html += '</tbody></table></div>'
        return html

    def _generate_analytics_blocks(self, trades, stats):
        """Placeholder for advanced analytics blocks"""
        return '<div class="row px-3"><div class="col-12 card p-4 text-center text-muted">Additional analytics integrated into tabs.</div></div>'
