# JARVIS Nifty 50 Options AI - Complete Project Documentation

## Project Overview
JARVIS Nifty 50 Options AI is a sophisticated, zero-hardcoding options trading system built for Nifty 50 index options trading. The system implements a complete blueprint with modular architecture, comprehensive data integration, advanced signal generation, and self-learning capabilities.

## Architecture Summary

### Core System Design
- **Zero Hardcoding Principle**: All parameters configurable via YAML files
- **Modular Architecture**: Clean separation of concerns across all modules
- **Multi-Broker Support**: AngelOne (primary) with Upstox (backup) failover
- **Real-Time Processing**: Live data feeds with WebSocket streaming
- **Risk Management**: Comprehensive circuit breakers and position sizing
- **Self-Learning**: Machine learning-based optimization and adaptation

### Folder Structure
```
JARVIS Omega v2.0/
|
|-- config/                 # YAML configuration (zero hardcoding)
|   |-- settings.yaml        # Main application settings
|   |-- strategies.yaml      # Strategy parameters
|   |-- broker_config.yaml   # Broker configurations
|   |-- regime_params.yaml   # Regime-specific parameters
|
|-- utils/                  # Core utilities
|   |-- config_loader.py     # Configuration management
|   |-- logger.py           # Structured logging
|   |-- time_utils.py       # Market time utilities
|   |-- notifier.py         # Telegram notifications
|
|-- data/                   # Data layer
|   |-- angelone_feed.py    # AngelOne SmartAPI integration
|   |-- upstox_feed.py       # Upstox API integration
|   |-- nse_scraper.py       # NSE web scraper
|   |-- global_feed.py       # Global market feeds
|   |-- news_sentiment.py    # News sentiment analysis
|   |-- manager.py          # Unified data manager
|
|-- indicators/             # Technical & options indicators
|   |-- technical.py        # Technical indicators (EMA, RSI, VWAP, etc.)
|   |-- options_data.py     # Options-specific indicators (PCR, OI, GEX)
|   |-- iv_analysis.py       # Implied volatility analysis
|   |-- cpr.py              # Central Pivot Range indicator
|
|-- signals/                # Signal generation
|   |-- base_signal.py       # Base signal class
|   |-- orb_signal.py       # Opening Range Breakout signal
|   |-- oi_signal.py         # Open Interest direction signal
|   |-- vwap_signal.py       # VWAP bounce signal
|   |-- supertrend_signal.py # Supertrend flip signal
|   |-- pcr_signal.py        # Put-Call Ratio signal
|   |-- global_signal.py     # Global correlation signal
|
|-- strategies/             # Trading strategies
|   |-- base_strategy.py     # Base strategy class
|   |-- orb_oi_strategy.py   # ORB + OI Confirmation strategy
|   |-- vwap_pcr_strategy.py # VWAP + PCR Support strategy
|   |-- supertrend_oi_strategy.py # Supertrend + OI Wall strategy
|
|-- scoring/                # Confidence & regime
|   |-- confidence_scorer.py # Multi-factor confidence scoring
|   |-- regime_detector.py   # Market regime detection
|
|-- risk/                   # Risk management
|   |-- risk_manager.py     # Comprehensive risk management
|
|-- execution/              # Order execution
|   |-- execution_engine.py # Multi-broker execution engine
|
|-- backtesting/            # Historical testing
|   |-- backtest_engine.py  # Realistic backtesting engine
|
|-- paper_trading/          # Paper trading
|   |-- paper_engine.py     # Live paper trading engine
|
|-- analytics/              # Performance & learning
|   |-- performance_analytics.py # Performance analysis
|   |-- self_learning.py     # Self-learning system
|
|-- main_new.py             # Main entry point
|-- requirements_new.txt    # Dependencies
```

## Key Components & Features

### 1. Data Layer
**Purpose**: Unified market data integration with automatic failover

**Key Features**:
- AngelOne SmartAPI integration with TOTP authentication
- Upstox API v2 backup with automatic failover
- NSE web scraper for supplementary data
- Global market feeds (SGX Nifty, Dow, USD/INR, Crude Oil)
- News sentiment analysis from RSS feeds
- Real-time WebSocket streaming
- Intelligent caching and rate limiting

**Technical Details**:
- Multi-broker failover with health monitoring
- Configurable retry mechanisms
- Data validation and normalization
- Error handling and logging

### 2. Indicators System
**Purpose**: Technical and options-specific calculations for signal generation

**Technical Indicators**:
- EMA (Exponential Moving Average) - Multiple periods
- RSI (Relative Strength Index) - 14-period
- VWAP (Volume Weighted Average Price) - Intraday
- Supertrend - Trend following indicator
- MACD (Moving Average Convergence Divergence)
- ATR (Average True Range) - Volatility
- ADX (Average Directional Index) - Trend strength
- Bollinger Bands - Volatility bands
- MFI (Money Flow Index) - Volume-weighted RSI

**Options-Specific Indicators**:
- PCR (Put-Call Ratio) - Market sentiment indicator
- OI Analysis - Open Interest changes and buildup
- Max Pain - Price point of maximum option buyer pain
- GEX (Gamma Exposure) - Real Black-Scholes calculations
- IV Analysis - Implied volatility rank and term structure
- CPR (Central Pivot Range) - Support/resistance levels

**Enhanced Features**:
- Black-Scholes gamma calculations for accurate GEX
- IV rank and percentile calculations
- PCR momentum and extreme detection
- OI velocity and institutional activity detection

### 3. Signal Generation System
**Purpose**: Generate trading signals from market data and indicators

**Signal Types**:
- **ORB Signal**: Opening Range Breakout detection (9:15-9:30 range)
- **OI Signal**: Open Interest direction confirmation
- **VWAP Signal**: VWAP bounce/rejection signals
- **Supertrend Signal**: Supertrend direction flip detection
- **PCR Signal**: Put-Call Ratio extreme signals
- **Global Signal**: Global market correlation signals

**Signal Architecture**:
- Base signal class for consistency
- Multi-factor strength calculation
- Signal validation and filtering
- Time-based activation windows
- Signal consistency checking

### 4. Strategy Engine
**Purpose**: Combine signals into actionable trade setups with confidence scoring

**Strategies**:
- **ORB + OI Strategy**: Momentum trading with OI confirmation
  - Time window: 9:20-10:30
  - Entry: ORB breakout + OI direction match
  - Exit: Price re-enters OR range or targets
  
- **VWAP + PCR Strategy**: Mean reversion with PCR support
  - Time window: 10:30-14:30
  - Entry: VWAP bounce + PCR confirmation
  - Exit: VWAP cross or targets
  
- **Supertrend + OI Strategy**: Trend following with OI walls
  - Time window: 9:30-14:30
  - Entry: Supertrend flip + OI wall confirmation
  - Exit: Supertrend reverse or targets

**Confidence Scoring**:
- 8-factor confidence calculation
- Weighted scoring system
- Regime-aware adjustments
- Minimum confidence thresholds

### 5. Risk Management
**Purpose**: Comprehensive risk control and position management

**Risk Features**:
- Position sizing with Kelly criterion
- Maximum risk per trade (7% default)
- Daily loss limits (4000 default)
- Weekly loss limits (6000 default)
- Consecutive loss limits (2 default)
- Circuit breaker system
- Real-time margin monitoring

**Risk Metrics**:
- Drawdown tracking and alerts
- VaR and CVaR calculations
- Sharpe ratio monitoring
- Position exposure limits

### 6. Execution Engine
**Purpose**: Order execution with multi-broker support

**Execution Features**:
- AngelOne primary broker integration
- Upstox backup with automatic failover
- Order lifecycle management
- Cost modeling with realistic commissions
- Slippage estimation
- Rate limiting and retry logic

### 7. Analytics & Self-Learning
**Purpose**: Performance analysis and system optimization

**Analytics Features**:
- Comprehensive performance metrics
- Strategy-by-strategy analysis
- Time-based performance patterns
- Risk pattern analysis
- Improvement recommendations

**Self-Learning Features**:
- Strategy selection prediction
- Position size optimization
- Exit type prediction
- Performance pattern recognition
- Automatic parameter tuning

## Configuration System

### Zero Hardcoding Architecture
All system parameters are configurable via YAML files:

**settings.yaml**: Main application settings
- Capital and risk management
- Trading hours and windows
- Broker configurations
- Confidence scoring weights
- Cost modeling parameters

**strategies.yaml**: Strategy-specific parameters
- Strategy activation status
- Time windows and filters
- Entry/exit rules
- Stop-loss mechanisms

**broker_config.yaml**: Broker configurations
- API credentials (environment variables)
- Instrument tokens
- Rate limiting parameters

**regime_params.yaml**: Regime-specific parameters
- Market regime definitions
- Parameter overrides by regime
- Strategy weights by regime

## Trading Modes

### Paper Trading Mode
- Real-time simulation without capital risk
- Live market data integration
- Complete strategy execution simulation
- Performance tracking and analytics
- Risk limit enforcement

### Backtesting Mode
- Historical data simulation
- Realistic cost modeling
- Strategy comparison and optimization
- Performance metrics calculation
- Parameter sensitivity analysis

### Live Trading Mode
- Real capital deployment (blocked by default)
- Full system integration
- Real-time execution
- Risk management enforcement
- Performance monitoring

## Key Technical Enhancements

### Enhanced AngelOne Integration
- TOTP authentication support
- WebSocket live data streaming
- Comprehensive error handling
- Retry mechanisms with exponential backoff

### Advanced OI Analysis
- Real Black-Scholes gamma calculations
- Institutional activity detection (3-sigma threshold)
- OI velocity tracking for predictions
- Price-level OI analysis

### Improved CPR Calculations
- Enhanced CPR classification system
- Better bias determination
- Width-based filtering
- Support/resistance level calculations

### Enhanced Notifications
- Rich message formatting
- Trade entry/exit notifications
- Daily summary reports
- Circuit breaker alerts
- Performance metrics

## Performance Characteristics

### System Performance
- Real-time data processing (sub-second)
- Multi-threaded signal generation
- Efficient caching mechanisms
- Configurable update intervals

### Trading Performance
- Sub-1% slippage estimation
- Realistic commission modeling
- Multiple timeframe analysis
- Risk-adjusted return optimization

### Scalability
- Modular component design
- Configurable resource limits
- Efficient memory usage
- Horizontal scaling capability

## Integration Points

### External APIs
- AngelOne SmartAPI (primary)
- Upstox API v2 (backup)
- NSE website (scraper)
- yfinance (global data)
- Telegram (notifications)

### Internal Systems
- Unified data manager
- Signal coordination system
- Risk management engine
- Analytics and learning system

## Security & Safety

### API Security
- Environment variable credential storage
- TOTP-based authentication
- API rate limiting
- Secure token management

### Trading Safety
- Circuit breaker protection
- Position sizing limits
- Time-based trading restrictions
- Risk validation at multiple levels

## Monitoring & Logging

### Logging System
- Structured logging with loguru
- Multiple log levels
- Daily log rotation
- Error-specific logging
- Trade and decision logging

### Performance Monitoring
- Real-time system status
- Component health checks
- Performance metrics tracking
- Error rate monitoring

## Future Enhancement Opportunities

### Advanced Features
- Machine learning model integration
- Additional strategy types
- More sophisticated risk models
- Enhanced analytics capabilities

### Market Expansion
- Additional index support (BankNifty, Finnifty)
- International market integration
- Cryptocurrency options support
- Commodity options integration

### Technology Improvements
- Microservices architecture
- Cloud deployment options
- Advanced visualization
- Mobile application support

## Development Guidelines

### Code Quality
- Type hints throughout
- Comprehensive error handling
- Structured logging
- Modular design principles
- Comprehensive testing

### Configuration Management
- Environment-specific configurations
- Runtime parameter validation
- Backward compatibility
- Migration support

### Documentation
- Inline code documentation
- API documentation
- Configuration guides
- Troubleshooting guides

---

**This documentation provides comprehensive information for AI assistants to understand, maintain, and enhance the JARVIS Nifty 50 Options AI system. The system implements advanced options trading capabilities with zero hardcoding, comprehensive risk management, and self-learning features.**
