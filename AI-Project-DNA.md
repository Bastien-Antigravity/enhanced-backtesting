# Metadata
- Version: 0.0.1
- Classification: Level 1 Microservice

# 🧬 Project DNA: enhanced-backtesting

## 🎯 High-Level Intent (BDD)
- **Goal**: Simulate trading strategies against historical market data with high fidelity, accounting for latency, slippage, and exchange fees.
- **Key Pattern**: **Event-Driven Simulation** (Tick-by-tick replay) and **Performance Attribution** (Sharpe, Sortino, Drawdown calculation).
- **Behavioral Source of Truth**: [[business-bdd-brain/02-Behavior-Specs/enhanced-backtesting]]

## 🛠️ Role Specifics
- **Architect**: 
    - Ensure that the simulation clock is strictly decoupled from the system clock.
    - Implement a pluggable "Slippage Model" to simulate different market conditions.
    - **Report Standard**: Standardize HTML reports using the Lightweight Charts and Bootstrap guidelines in [[GEMINI.md]].
- **QA**: 
    - Verify that the simulation results match live trading results when replaying the same market period.
    - Test the "Backtest Report" generation for data accuracy and visual clarity as per [[GEMINI.md]] standards.
- **Developer**:
    - Follow the Python coding rules and use `microservice-toolbox` for configuration consistency.
    - Implement chart visualization using the `data_extractor.py` and `report_template.html` patterns.

## 🚦 Lifecycle & Versioning
- **Primary Branch**: `develop`
- **Protected Branches**: `main`, `master`
- **Versioning Strategy**: Semantic Versioning (vX.Y.Z).
- **Version Source of Truth**: `VERSION.txt`.
