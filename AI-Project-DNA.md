# 🧬 Project DNA: enhanced-backtesting

## 🎯 High-Level Intent (BDD)
- **Goal**: Simulate trading strategies against historical market data with high fidelity, accounting for latency, slippage, and exchange fees.
- **Key Pattern**: **Event-Driven Simulation** (Tick-by-tick replay) and **Performance Attribution** (Sharpe, Sortino, Drawdown calculation).
- **Behavioral Source of Truth**: [[business-bdd-brain/02-Behavior-Specs/enhanced-backtesting]]

## 🛠️ Role Specifics
- **Architect**: 
    - Ensure that the simulation clock is strictly decoupled from the system clock.
    - Implement a pluggable "Slippage Model" to simulate different market conditions.
- **QA**: 
    - Verify that the simulation results match live trading results when replaying the same market period.
    - Test the "Backtest Report" generation for data accuracy and visual clarity.
- **Developer**:
    - Follow the Python coding rules and use `microservice-toolbox` for configuration consistency.

## 🚦 Lifecycle & Versioning
- **Primary Branch**: `develop`
- **Protected Branches**: `main`, `master`
- **Versioning Strategy**: Semantic Versioning (vX.Y.Z).
- **Version Source of Truth**: `VERSION.txt`.
