# JARVIS Nifty 50 Options AI

[![Python Version](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://python.org)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/status-stable-brightgreen.svg)]()

A sophisticated, zero-hardcoding options trading system built specifically for Nifty 50 index options trading with advanced AI/ML capabilities.

## Features

### Core Trading System
- **Zero Hardcoding Architecture** - All parameters configurable via YAML files
- **Multi-Broker Support** - AngelOne (primary) with Upstox (backup) failover
- **Real-Time Data Processing** - WebSocket streaming with intelligent caching
- **Advanced Risk Management** - Circuit breakers, position sizing, drawdown control
- **Live Trading Detection** - Opportunity detection (live trading disabled by default)

### Advanced Analytics (9 ALL Features)
- **Advanced PCR Analysis** - Multi-timeframe Put-Call Ratio with momentum
- **OI Velocity Detection** - Institutional activity tracking
- **Gamma Exposure** - Real Black-Scholes gamma calculations
- **Volatility Surface** - IV skew and term structure analysis
- **Options Flow** - Large order detection and flow imbalance
- **Market Microstructure** - Bid-ask spread analysis
- **Correlation Analysis** - Global market correlation (SGX, Dow, USD/INR, Crude)
- **Momentum Cycles** - Multi-period momentum analysis
- **Support/Resistance** - Dynamic S/R levels with OI confirmation

### Strategy Engine
- **ORB + OI Strategy** - Momentum with OI confirmation
- **VWAP + PCR Strategy** - Mean reversion with PCR support
- **Supertrend + OI Strategy** - Trend following with OI walls
- **Confidence Scoring** - 8-factor weighted scoring system
- **Regime Detection** - ML-based market regime identification

### Trading Modes
- **Paper Trading** - Real-time simulation with portfolio management
- **Backtesting** - Historical data simulation with realistic cost modeling
- **Live Trading** - Real capital deployment (blocked by default)

## Quick Start

### Prerequisites
- Python 3.10 or higher
- Required dependencies (see requirements.txt)
- Broker API credentials (for live trading)

### Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/jarvis-nifty50-options-ai.git
cd jarvis-nifty50-options-ai
```

2. Install dependencies:
```bash
pip install -r requirements_new.txt
```

3. Configure environment variables:
```bash
# Copy and edit environment template
cp .env.example .env
# Edit .env with your API credentials
```

4. Run paper trading:
```bash
python main_new.py --mode paper
```

### Configuration

The system uses YAML configuration files for zero hardcoding:

- `config/settings.yaml` - Main application settings
- `config/strategies.yaml` - Strategy parameters
- `config/broker_config.yaml` - Broker configurations
- `config/regime_params.yaml` - Regime-specific parameters

### Usage Examples

**Paper Trading:**
```bash
python main_new.py --mode paper
```

**Backtesting:**
```bash
python main_new.py --mode backtest
```

**System Status:**
```bash
python main_new.py --status
```

**Enable Live Trading (DANGEROUS - Real Money):**
```bash
python main_new.py --enable-live --mode live
```

## Architecture

```
JARVIS Omega v2.0/
|
|-- config/                 # YAML configuration (zero hardcoding)
|-- utils/                  # Core utilities (logger, config, time)
|-- data/                   # Data layer (AngelOne, Upstox, NSE, Global)
|-- indicators/             # Technical & options indicators
|-- signals/                # Signal generation (6 signal types)
|-- strategies/             # Trading strategies (3 strategies)
|-- scoring/                # Confidence scoring & regime detection
|-- risk/                   # Risk management
|-- execution/              # Order execution
|-- backtesting/            # Historical testing
|-- paper_trading/          # Paper trading engine
|-- analytics/              # Performance & self-learning
|-- live_trading/           # Live trading detection
|-- features/               # 9 ALL features
```

## Performance

### System Performance
- **Initialization**: < 2 seconds
- **Signal Generation**: Sub-second processing
- **Memory Usage**: Efficient component loading
- **Error Handling**: Comprehensive exception management

### Trading Performance
- **Paper Trading**: Real-time simulation
- **Risk Management**: Circuit breakers and limits
- **Position Sizing**: Kelly criterion based
- **Cost Modeling**: Realistic broker fees and taxes

## Safety Features

### Trading Safety
- **Live Trading Disabled** by default
- **Risk Limits**: Configurable daily/weekly limits
- **Circuit Breakers**: Automatic trading halt on losses
- **Position Limits**: Maximum exposure controls
- **Market Hours**: Trading only during market hours

### System Safety
- **Zero Hardcoding**: All parameters configurable
- **Comprehensive Logging**: Structured error tracking
- **Graceful Shutdown**: Clean termination
- **Validation**: Trade validation before execution

## Documentation

- [Complete Project Documentation](PROJECT_DOCUMENTATION.md)
- [Future Updates Roadmap](FUTURE_UPDATES.md)
- [Nifty 50 AI Blueprint](Nifty50_AI_Complete_Blueprint.md)

## Requirements

### Python Dependencies
- Python 3.10+
- pandas, numpy, scipy
- smartapi-python, upstox-python-sdk
- pyotp, loguru, pyyaml
- scikit-learn, joblib

### Broker APIs
- AngelOne SmartAPI (primary)
- Upstox API v2 (backup)
- NSE web scraper (supplementary)

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Disclaimer

**WARNING**: This is an advanced options trading system. Trading options involves significant risk including the potential loss of principal. This software is for educational and research purposes only. Always test thoroughly with paper trading before considering live trading.

- **Live trading is disabled by default**
- **Use at your own risk**
- **Past performance does not guarantee future results**
- **Consult with financial advisors before trading**

## Support

For issues and questions:
- Create an issue on GitHub
- Check the documentation
- Review the configuration files

---

**Built with passion for quantitative finance and AI-driven trading.**
