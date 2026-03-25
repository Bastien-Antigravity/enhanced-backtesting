# Enhanced Backtesting Framework

A robust, flexible Python backtesting engine built on-top of the `backtesting` package, wrapped in a scalable architecture tailored for quant workflows. It integrates database storage, dynamic parameter configuration, flexible data ingestion, and rich HTML visualizations.

## Architecture & Components

The framework is organized into distinct submodules (`src/`):

* **`backtest_engine.py`**: A wrapper around the `backtesting.Backtest` class, abstracting configuration loading and logging, returning structured metrics.
* **`config/`**: Contains the `ParamsLoader` which handles syncing JSON configuration definitions for various algorithms (like TA-Lib heuristics or regime detection) directly into PostgreSQL, making the database the source of truth across cluster workers.
* **`data_loaders/`**: Modules handling data retrieval (e.g., `YahooStockLoader`, `OandaForexLoader`). Base classes define a scalable way to integrate new brokers/data-sources.
* **`calculators/`**: Modules for indicator crunching, such as `TALibCalculator` leveraging `TA-Lib` to augment dataframes with technical indicators before feeding them to the backtester.
* **`strategies/`**: Your custom strategy repository (`backtesting.Strategy` implementations), e.g., `EmaCross`.
* **`storage_engines/` / `backtest_storage.py`**: Implementations to store backtest results, trades, and metrics into a persistent backend (e.g., ArcticDB or Postgres) for historical comparison and analytics.
* **`visualizers/`**: Output generation (e.g., `ResultsVisualizer` to render HTML reports using Bokeh).

## Prerequisites & Installation

1. Create a Python Virtual Environment:
```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```
> **Note:** The `requirements.txt` includes core data science dependencies (`pandas`, `numpy`, `scipy`), backtesting tools (`backtesting.py`, `TA-Lib`), DB engines (`psycopg2-binary`, `arcticdb`), and plotting libraries (`bokeh`). For `TA-Lib`, make sure the C-library is installed on your OS system first.

3. Configuration Setup:
Create a default configuration file if not already provided, and configure your Database connections (Postgres / Arctic LMDB locations) if using the datastore.

## Usage Guide

A basic workflow is encapsulated in `main.py`. It requires passing configurations via CLI (managed via argparse):

```bash
python main.py --name "MyBacktestRun" --log_level "INFO"
```

In a typical script (like `main.py`), the flow is:
1. Identify Config/Logger paths.
2. Initialize components (Storage, DataLoader, TALibCalculator).
3. Fetch raw data (`loader.get_data("GOOG")`).
4. Apply technical analysis (`ta_calculator.calculate_indicators(df)`).
5. Pass DataFrame to the `BacktestEngine` along with the Custom Strategy (e.g. `EmaCross`).
6. Consume results, store in DB (`store_engine.store_backtest(...)`), and visualize (`visualizer.create_report(...)`).

## Test Automation

The repository includes a standard `pytest` framework directory:
- `tests/unit/`: Quick logic checks of loaders and components without DB setups.
- `tests/integration/`: End-to-end setups where the Postgres config syncing and Backtesting engine run as a whole pipeline.

Run all tests:
```bash
pytest tests/
```
