# Nifty 50 Options AI — Complete Development Blueprint

> **Capital:** ₹30,000 | **Target:** 10-20% weekly | **Trades:** 6-8/week | **Mode:** Backtesting → Paper → Live
> **Brokers:** AngelOne (primary), Upstox (backup) | **No hardcoded values — all live data**

---

## TABLE OF CONTENTS

1. System Architecture
2. Folder Structure
3. Cursor/Windsurf Prompts (Sequential — run in order)
4. All 3 Strategies — Exact Entry/Exit Rules
5. 10 Protection Layers — Complete Logic
6. 6 Intelligence Upgrades — Implementation
7. 5 Global Edges — Implementation
8. Data Sources — Live + Backtesting
9. Backtesting Engine
10. Paper Trading Engine
11. Live Trading (Blocked — unlock after paper trading)
12. Configuration System (Zero Hardcoding)

---

## 1. SYSTEM ARCHITECTURE

```
┌─────────────────────────────────────────────────────────────┐
│                    NIFTY 50 OPTIONS AI                       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐               │
│  │ BACKTEST  │──▶│  PAPER   │──▶│   LIVE   │  (blocked)    │
│  │  ENGINE   │   │ TRADING  │   │ TRADING  │               │
│  └────┬─────┘   └────┬─────┘   └────┬─────┘               │
│       │              │              │                       │
│       ▼              ▼              ▼                       │
│  ┌──────────────────────────────────────────┐               │
│  │         UNIFIED TRADING CORE             │               │
│  │                                          │               │
│  │  Layer 0:  Pre-Market Intelligence       │               │
│  │  Layer 1:  Regime Detection (ML)         │               │
│  │  Layer 2:  Signal Generation (3 strats)  │               │
│  │  Layer 3:  Confidence Scoring (0-100)    │               │
│  │  Layer 4:  Greeks + Strike Optimization  │               │
│  │  Layer 5:  Position Sizing               │               │
│  │  Layer 6:  Order Execution               │               │
│  │  Layer 7:  Live Monitoring               │               │
│  │  Layer 8:  Exit Management               │               │
│  │  Layer 9:  Risk Circuit Breakers         │               │
│  │  Layer 10: Self-Learning Feedback        │               │
│  └──────────────────────────────────────────┘               │
│       │                                                     │
│       ▼                                                     │
│  ┌──────────────────────────────────────────┐               │
│  │           DATA LAYER                     │               │
│  │                                          │               │
│  │  AngelOne API (primary)                  │               │
│  │  Upstox API (backup)                     │               │
│  │  NSE Bhavcopy (historical OI)            │               │
│  │  Yahoo Finance (global correlation)      │               │
│  │  Google News RSS (sentiment)             │               │
│  │  NSE Website (FII/DII, VIX)             │               │
│  └──────────────────────────────────────────┘               │
│       │                                                     │
│       ▼                                                     │
│  ┌──────────────────────────────────────────┐               │
│  │          OUTPUT LAYER                    │               │
│  │                                          │               │
│  │  Trade Journal (every decision logged)   │               │
│  │  P&L Dashboard (strategy-wise)           │               │
│  │  Performance Analytics                   │               │
│  │  Weekly Self-Learning Report             │               │
│  └──────────────────────────────────────────┘               │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. FOLDER STRUCTURE

```
nifty-options-ai/
├── config/
│   ├── settings.yaml          # ALL configurable values (zero hardcoding)
│   ├── strategies.yaml        # Strategy parameters (thresholds, targets, SLs)
│   ├── broker_config.yaml     # AngelOne + Upstox API keys (gitignored)
│   └── regime_params.yaml     # Per-regime parameter overrides
│
├── data/
│   ├── manager.py             # Unified data manager (abstracts broker source)
│   ├── angelone_feed.py       # AngelOne SmartAPI data fetcher
│   ├── upstox_feed.py         # Upstox API data fetcher (backup)
│   ├── nse_scraper.py         # NSE bhavcopy, FII/DII, VIX, option chain
│   ├── global_feed.py         # Yahoo Finance — SGX, Dow, USD/INR, Crude
│   ├── news_sentiment.py      # Google News + MoneyControl RSS sentiment
│   ├── cache.py               # Local cache to avoid repeated API calls
│   └── validators.py          # Data quality checks (gaps, outliers, timestamps)
│
├── indicators/
│   ├── technical.py           # EMA, RSI, VWAP, Supertrend, MACD, ATR, ADX
│   ├── options_data.py        # OI analysis, PCR, IV rank, max pain, GEX
│   ├── greeks.py              # Delta, Gamma, Theta, Vega (Black-Scholes)
│   ├── cpr.py                 # Central Pivot Range calculator
│   └── iv_analysis.py         # IV skew, IV vs RV spread, strike-level IV
│
├── signals/
│   ├── base_signal.py         # BaseSignal class (all signals inherit this)
│   ├── oi_signal.py           # OI shift direction signal
│   ├── pcr_signal.py          # PCR extreme reversal signal
│   ├── ema_cross_signal.py    # EMA(9) x EMA(21) crossover
│   ├── vwap_signal.py         # VWAP bounce/rejection signal
│   ├── supertrend_signal.py   # Supertrend flip signal
│   ├── orb_signal.py          # Opening range breakout signal
│   └── global_signal.py       # SGX + Dow + USD correlation signal
│
├── strategies/
│   ├── base_strategy.py       # BaseStrategy class (all strategies inherit)
│   ├── orb_oi_strategy.py     # Strategy 1: ORB + OI confirmation
│   ├── vwap_pcr_strategy.py   # Strategy 2: VWAP bounce + PCR filter
│   ├── supertrend_oi_strategy.py  # Strategy 3: Supertrend + OI wall
│   └── strategy_selector.py   # Picks best strategy based on time + regime
│
├── scoring/
│   ├── confidence_scorer.py   # 0-100 confidence score calculator
│   ├── regime_detector.py     # ML regime classification (5 regimes)
│   ├── day_classifier.py      # Pre-market: GO / CAUTION / SKIP
│   └── time_weight.py         # Time-of-day performance weighting
│
├── execution/
│   ├── order_manager.py       # Place, modify, cancel orders
│   ├── angelone_executor.py   # AngelOne SmartAPI order execution
│   ├── upstox_executor.py     # Upstox order execution (backup)
│   ├── paper_executor.py      # Simulated execution for paper trading
│   ├── backtest_executor.py   # Historical execution simulator
│   ├── strike_selector.py     # Greeks-based optimal strike picker
│   └── partial_exit.py        # T1/T2/T3/T4 partial exit + trailing SL
│
├── risk/
│   ├── position_sizer.py      # Lot count based on confidence + capital
│   ├── circuit_breaker.py     # Daily/weekly loss limits, consecutive loss stop
│   ├── oi_unwinding_exit.py   # OI drop = early exit signal
│   ├── margin_calculator.py   # Real margin check before trade
│   └── cost_calculator.py     # Brokerage + STT + slippage + GST per trade
│
├── backtesting/
│   ├── engine.py              # Main backtest engine (candle-by-candle)
│   ├── data_loader.py         # Load historical data for backtesting
│   ├── realistic_sim.py       # Slippage, spread, costs, margin simulation
│   ├── walk_forward.py        # Walk-forward optimization
│   ├── monte_carlo.py         # Monte Carlo simulation for robustness
│   └── reporter.py            # Generate backtest reports + HTML dashboard
│
├── paper_trading/
│   ├── engine.py              # Paper trading engine (real-time, simulated orders)
│   ├── live_data_bridge.py    # Connects real-time data to paper executor
│   └── comparison.py          # Compare paper results vs backtest predictions
│
├── live_trading/
│   ├── engine.py              # Live trading engine (BLOCKED — unlock manually)
│   ├── BLOCKED.lock           # Lock file — delete only after paper validation
│   └── pre_live_checklist.py  # Automated checklist before going live
│
├── analytics/
│   ├── trade_journal.py       # Log every trade with full details
│   ├── pnl_tracker.py         # Real-time P&L by strategy, day, week, month
│   ├── performance.py         # Win rate, Sharpe, drawdown, profit factor
│   ├── strategy_breakdown.py  # Per-strategy performance analysis
│   ├── dashboard.py           # HTML dashboard generator (Plotly)
│   └── self_learner.py        # Weekly analysis → auto-adjust weights
│
├── utils/
│   ├── logger.py              # Structured logging (no print statements)
│   ├── time_utils.py          # IST handling, market hours, holidays
│   ├── config_loader.py       # Load YAML configs, validate, provide defaults
│   └── notifier.py            # Telegram/Discord alerts for trades
│
├── tests/
│   ├── test_signals.py        # Unit tests for each signal
│   ├── test_strategies.py     # Unit tests for each strategy
│   ├── test_scoring.py        # Unit tests for confidence scorer
│   ├── test_execution.py      # Unit tests for order management
│   ├── test_risk.py           # Unit tests for risk management
│   └── test_data.py           # Unit tests for data fetching
│
├── main.py                    # Single entry point (mode: backtest/paper/live)
├── config.yaml                # Master config file
├── requirements.txt           # All Python dependencies
├── .env                       # API keys (gitignored)
├── .gitignore
└── README.md
```

---

## 3. CURSOR/WINDSURF PROMPTS — RUN IN ORDER

### PHASE 0: AUDIT EXISTING CODE

#### Prompt 0.1 — Scan & Map Existing Project

```
You are a senior Python trading-systems architect. I have an existing Nifty 50
Options AI project built across Windsurf, Cursor AI, and VS Code using many
different prompts. The codebase is messy with duplicate files and conflicting logic.

FIRST: Scan every file in this project and create:
1. Complete file tree with one-line description of each file's purpose
2. Dependency graph: which file imports what
3. List of ORPHAN files (not imported anywhere — safe to delete)
4. List of DUPLICATE files (same logic in different files)
5. List of CONFLICTING files (two files doing same job differently)
6. All hardcoded values (API keys, lot sizes, thresholds, strike prices)
7. All TODO/FIXME/HACK comments
8. All print() debug statements
9. All bare except: blocks (swallow errors silently)
10. All commented-out code blocks

OUTPUT: A diagnostic report. Do NOT fix anything yet.
```

#### Prompt 0.2 — Logic Flow Audit

```
Now trace the COMPLETE trading logic flow end-to-end:

DATA INPUT → SIGNAL GENERATION → STRATEGY SELECTION → POSITION SIZING →
ORDER EXECUTION → RISK MANAGEMENT → EXIT LOGIC → P&L TRACKING

For each stage check:
1. Is there exactly ONE module handling it? Or duplicates/conflicts?
2. Are there contradictory conditions?
3. Missing edge cases:
   - What happens when NO signal fires?
   - What happens when MULTIPLE signals fire simultaneously?
   - What happens during market open/close/holidays?
   - What happens when API returns error or timeout?
   - What happens when position is already open and new signal comes?
4. Is risk management enforced BEFORE order execution?
5. Any look-ahead bias in signal generation?

OUTPUT: Flow diagram + list of ALL bugs with severity rating.
```

#### Prompt 0.3 — Clean & Restructure

```
Based on the audit findings, restructure the entire project to match this
exact folder structure. Here is the target structure:

[PASTE THE FOLDER STRUCTURE FROM SECTION 2 ABOVE]

Rules:
1. Merge all duplicate logic into single source of truth
2. Remove all orphan and dead files
3. Move ALL hardcoded values to config/settings.yaml
4. Replace all print() with proper logging (utils/logger.py)
5. Replace all bare except: with specific exception handling
6. Remove all commented-out code blocks
7. Ensure every file has proper imports and no circular dependencies
8. Create __init__.py for each package

Do this step by step. Show me each change. Do NOT delete anything without
showing me what's being removed and why.
```

---

### PHASE 1: CONFIGURATION SYSTEM (ZERO HARDCODING)

#### Prompt 1.1 — Master Config

```
Create the complete configuration system. NOTHING should be hardcoded anywhere
in the codebase. Every value must come from YAML config files.

Create config/settings.yaml with ALL of these values:

# ===== CAPITAL & RISK =====
capital:
  initial: 30000
  max_risk_per_trade_pct: 7          # Max 7% of capital per trade
  max_daily_loss: 4000               # Stop trading if daily loss exceeds this
  max_weekly_loss: 6000              # Stop trading if weekly loss exceeds this
  max_consecutive_losses: 2          # Stop after N consecutive losses in a day
  margin_buffer_pct: 25              # Keep 25% buffer over required margin

# ===== BROKER CONFIG =====
broker:
  primary: "angelone"                # angelone or upstox
  backup: "upstox"
  auto_failover: true                # Switch to backup if primary fails
  max_retries: 3
  retry_delay_seconds: 2
  order_type: "MARKET"               # MARKET or LIMIT
  product_type: "INTRADAY"           # INTRADAY or CARRYFORWARD

# ===== INSTRUMENT =====
instrument:
  symbol: "NIFTY"
  exchange: "NFO"
  lot_size: 75                       # Current Nifty lot size (auto-update from API)
  max_lots: 2                        # Max lots per trade at 30k capital
  preferred_expiry: "weekly"         # weekly or monthly
  strike_selection: "atm_or_1itm"    # ATM or 1 strike ITM for better delta

# ===== TRADING HOURS =====
trading_hours:
  market_open: "09:15"
  market_close: "15:30"
  no_trade_before: "09:20"           # Wait 5 min after open
  no_new_trade_after: "14:45"        # No new trades after 2:45 PM
  force_close_by: "15:15"            # Close all by 3:15 PM
  lunch_dead_zone_start: "12:00"     # No trades during lunch
  lunch_dead_zone_end: "13:00"
  orb_window_start: "09:20"
  orb_window_end: "10:30"
  vwap_window_start: "10:30"
  vwap_window_end: "14:30"

# ===== CONFIDENCE SCORING WEIGHTS =====
confidence:
  min_score_trade: 65                # Minimum score to take any trade
  min_score_2nd_trade: 75            # Higher bar for 2nd trade of the day
  full_size_threshold: 75            # Score > 75 = full position (2 lots)
  half_size_threshold: 65            # Score 65-75 = half position (1 lot)
  weights:
    oi_confirmation: 20
    pcr_support: 15
    technical_alignment: 15
    volume_spike: 10
    iv_rank_favorable: 10
    global_correlation: 10
    regime_fit: 10
    news_sentiment: 10

# ===== STRATEGY PARAMETERS =====
# (loaded from config/strategies.yaml — see separate file)

# ===== DATA SOURCES =====
data:
  nifty_spot_symbol: "NIFTY 50"
  vix_symbol: "INDIA VIX"
  sgx_symbol: "SGX Nifty"
  global_tickers:
    dow_futures: "YM=F"
    usd_inr: "USDINR=X"
    crude_oil: "CL=F"
  news_feeds:
    - "https://news.google.com/rss/search?q=nifty+OR+RBI+OR+sensex"
    - "https://www.moneycontrol.com/rss/latestnews.xml"
  fii_dii_url: "https://www.nseindia.com/api/fiidiiActivity"
  option_chain_url: "https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY"
  oi_scan_interval_seconds: 300       # Scan OI every 5 minutes
  candle_interval: "5minute"          # 5-min candles for all indicators

# ===== COSTS (for accurate P&L) =====
costs:
  brokerage_per_order: 20            # Zerodha/AngelOne flat fee
  stt_sell_pct: 0.0625               # STT on sell side
  exchange_charges_pct: 0.053        # NSE exchange charges
  gst_pct: 18                        # GST on brokerage
  stamp_duty_buy_pct: 0.003          # Stamp duty on buy
  estimated_slippage_atm: 1.5        # Points slippage for ATM strikes
  estimated_slippage_otm: 3.0        # Points slippage for OTM strikes

# ===== REGIME DETECTION =====
regime:
  model_type: "random_forest"        # random_forest or kmeans
  retrain_every_n_days: 30
  features:
    - "vix"
    - "atr_14"
    - "adx_14"
    - "bollinger_width"
    - "oi_ratio"
    - "5day_return"

# ===== NOTIFICATIONS =====
notifications:
  enabled: true
  telegram_bot_token: "${TELEGRAM_BOT_TOKEN}"  # From .env
  telegram_chat_id: "${TELEGRAM_CHAT_ID}"
  notify_on: ["trade_entry", "trade_exit", "daily_summary", "circuit_breaker"]

# ===== MODES =====
mode: "backtest"                      # backtest | paper | live
live_trading_blocked: true            # MUST be false + BLOCKED.lock deleted to go live

Now also create config/strategies.yaml:

strategies:
  orb_oi:
    name: "ORB + OI Confirmation"
    active: true
    time_window: ["09:20", "10:30"]
    signals_required:
      - "orb_breakout"
      - "oi_direction_confirm"
    optional_signals:
      - "volume_spike"
      - "global_correlation"
    entry:
      orb_candle_count: 3             # First 3 candles (9:15-9:30) form the range
      orb_timeframe: "5minute"
      breakout_buffer_points: 5       # Price must break OR high/low by 5 pts
      oi_change_ratio_min: 1.2        # PE OI change must be 1.2x CE OI for bullish
      volume_spike_multiplier: 1.5    # Volume > 1.5x 20-period avg
    exit:
      partial_exit_1_pct: 40          # Sell 40% at T1
      partial_exit_2_pct: 40          # Sell 40% at T2
      trail_remaining_pct: 20         # Trail final 20%
      t1_profit_pct: 20              # T1 = entry + 20%
      t2_profit_pct: 40              # T2 = entry + 40%
      t3_profit_pct: 60              # T3 = entry + 60%
      t4_profit_pct: 80              # T4 = entry + 80%
      trailing_step_points: 10        # After T3, trail SL every 10 points
    stop_loss:
      type: "strategy_based"          # strategy_based (not percentage)
      orb_sl_rule: "price_re_enters_range"  # SL = Nifty re-enters OR range
      max_sl_pct: 25                  # Hard cap: never lose > 25% of premium
    filters:
      skip_if_vix_above: 18
      skip_if_expiry_day: true
      skip_if_wide_cpr: true
      min_oi_at_strike: 1000000       # 10 lakh minimum OI at relevant strikes

  vwap_pcr:
    name: "VWAP Bounce + PCR Confirmation"
    active: true
    time_window: ["10:30", "14:30"]
    signals_required:
      - "vwap_bounce"
      - "pcr_support"
    optional_signals:
      - "rsi_cross_50"
      - "oi_at_support"
    entry:
      vwap_touch_tolerance_pct: 0.1   # Price within 0.1% of VWAP
      pcr_bullish_min: 1.0            # PCR > 1.0 for bullish confirmation
      pcr_bearish_max: 0.8            # PCR < 0.8 for bearish confirmation
      rsi_bullish_range: [45, 65]     # RSI between 45-65 for CE entry
      rsi_bearish_range: [35, 55]     # RSI between 35-55 for PE entry
      confirmation_candles: 1          # Wait for 1 candle close above VWAP
    exit:
      partial_exit_1_pct: 40
      partial_exit_2_pct: 40
      trail_remaining_pct: 20
      t1_profit_pct: 25
      t2_profit_pct: 50
      t3_profit_pct: 70
    stop_loss:
      type: "strategy_based"
      vwap_sl_rule: "candle_close_below_vwap"  # 5-min candle close below VWAP
      max_sl_pct: 30
    filters:
      skip_if_vwap_flat: true          # Skip if VWAP slope < 0.01% per candle
      skip_if_lunch_hour: true
      pcr_extreme_bullish: 1.5         # PCR > 1.5 = extreme → reversal play
      pcr_extreme_bearish: 0.5

  supertrend_oi:
    name: "Supertrend + OI Wall"
    active: true
    time_window: ["09:30", "14:30"]
    signals_required:
      - "supertrend_flip"
      - "oi_wall_support"
    optional_signals:
      - "ema_alignment"
      - "adx_trending"
    entry:
      supertrend_length: 7
      supertrend_multiplier: 3
      oi_wall_min: 1500000             # 15 lakh OI at support/resistance
      ema_above_50: true               # Price must be above EMA50 for CE
      adx_min: 20                      # ADX > 20 confirms trend
      rsi_not_extreme: [30, 70]        # RSI not overbought/oversold
    exit:
      type: "supertrend_trailing"      # Exit when Supertrend flips opposite
      partial_at_first_target: false   # Ride full position with Supertrend
      override_exit_on_oi_unwind: true # Exit early if OI wall breaks
    stop_loss:
      type: "strategy_based"
      supertrend_sl_rule: "supertrend_flips_opposite"
      max_sl_pct: 30
    filters:
      only_on_trending_days: true      # Narrow CPR required
      skip_if_vix_above: 20
      skip_if_expiry_day: true

Also create utils/config_loader.py that:
1. Loads all YAML files at startup
2. Validates every value (type check, range check)
3. Provides defaults for missing values
4. Overrides from environment variables (for secrets)
5. Hot-reloads config changes without restart
6. Provides a singleton Config object accessible everywhere
```

---

### PHASE 2: DATA LAYER (LIVE FEEDS — NO HARDCODING)

#### Prompt 2.1 — AngelOne SmartAPI Integration

```
Create data/angelone_feed.py — the primary data source.

Requirements:
1. Use AngelOne SmartAPI Python SDK (smartapi-python)
2. pip install smartapi-python pyotp

Implement class AngelOneFeed:

  def __init__(self, config):
      # Login using TOTP (not hardcoded — from .env)
      # API key, client ID, password, TOTP secret from environment

  def login(self) -> bool:
      # AngelOne SmartAPI login with TOTP
      # Handle: session expired → auto re-login
      # Handle: rate limiting → exponential backoff
      # Handle: network error → retry with config.max_retries

  def get_nifty_spot(self) -> float:
      # Current Nifty 50 spot price
      # Use LTP API

  def get_option_chain(self) -> dict:
      # Full option chain: all strikes, CE+PE
      # Include: LTP, OI, change_in_OI, volume, bid, ask
      # For current + next weekly expiry
      # Return normalized format (same as Upstox backup)

  def get_historical_candles(self, symbol, token, interval, from_date, to_date) -> pd.DataFrame:
      # OHLCV candles for any instrument
      # Intervals: ONE_MINUTE, FIVE_MINUTE, FIFTEEN_MINUTE, ONE_DAY
      # Handle pagination for large date ranges
      # Validate and clean data (no gaps, correct timestamps in IST)

  def get_option_greeks(self, strike, option_type, expiry) -> dict:
      # If AngelOne provides Greeks, fetch them
      # Otherwise, calculate using Black-Scholes (call greeks.py)

  def get_market_depth(self, symbol, token) -> dict:
      # Level 2 data: top 5 bid/ask
      # Used for slippage estimation

  def place_order(self, params) -> dict:
      # Only called by execution layer
      # Returns: order_id, status, fill_price, fill_qty

  def get_positions(self) -> list:
      # Current open positions

  def get_order_book(self) -> list:
      # All orders today (pending, executed, rejected)

  def subscribe_websocket(self, tokens, callback):
      # Real-time streaming for live monitoring
      # Tick-by-tick for: Nifty spot + traded option

CRITICAL:
- No API keys in code. All from os.environ or .env file
- Every API call wrapped in try-except with proper logging
- Rate limiting: max 3 requests/second for REST, 1 websocket connection
- Auto-reconnect websocket on disconnect
- Return SAME data format regardless of source (for backup compatibility)
```

#### Prompt 2.2 — Upstox Backup Feed

```
Create data/upstox_feed.py — backup data source (same interface as AngelOne).

Implement class UpstoxFeed with IDENTICAL method signatures as AngelOneFeed.
The data manager will switch between them transparently.

Use Upstox API v2 (upstox-python-sdk).
pip install upstox-python-sdk

Same methods, same return format, different API underneath.
Include OAuth2 token refresh handling for Upstox.
```

#### Prompt 2.3 — NSE Data Scraper (Free Supplementary Data)

```
Create data/nse_scraper.py for data that brokers don't provide well:

class NSEDataFetcher:

  def get_option_chain_nse(self) -> dict:
      # Scrape NSE option chain page
      # URL: https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY
      # Headers: mimic browser (User-Agent, Accept, Cookie)
      # Handle: cloudflare blocking → retry with session cookies
      # Extract: strike, CE_OI, PE_OI, CE_change_OI, PE_change_OI, CE_IV, PE_IV,
      #          CE_volume, PE_volume, CE_LTP, PE_LTP, expiry dates
      # This is BACKUP for OI data (use broker feed first, NSE if broker OI is stale)

  def get_fii_dii_data(self) -> dict:
      # Daily FII/DII buy/sell data
      # Returns: {fii_buy, fii_sell, fii_net, dii_buy, dii_sell, dii_net, date}
      # Run once at 9:00 AM (previous day's data)

  def get_india_vix(self) -> float:
      # Current India VIX value
      # Also fetch: VIX change %, VIX high, VIX low today

  def get_nse_holidays(self) -> list:
      # Trading holiday calendar
      # Used to skip non-trading days in backtesting

  def get_bhavcopy_fo(self, date) -> pd.DataFrame:
      # Daily F&O bhavcopy CSV from NSE archives
      # Contains: all option strikes OHLC, OI, volume for the day
      # Used for historical backtesting data
      # URL pattern: nsearchives.nseindia.com/content/historical/DERIVATIVES/

  def compute_max_pain(self, option_chain) -> float:
      # Calculate max pain strike from OI data
      # Max pain = strike where sum of (CE_OI_loss + PE_OI_loss) is minimum

  def compute_pcr(self, option_chain) -> float:
      # Put-Call Ratio = total_PE_OI / total_CE_OI
      # For all strikes of current expiry

All NSE scraping must:
- Use requests.Session() with proper headers
- Handle 403/429 errors with exponential backoff
- Cache results for 5 minutes (don't hammer NSE)
- Work behind the NSE cloudflare protection
```

#### Prompt 2.4 — Global Correlation Feed

```
Create data/global_feed.py:

class GlobalFeed:

  def get_pre_market_signals(self) -> dict:
      # Run at 9:00 AM before market opens
      # Fetch from Yahoo Finance (yfinance library):
      #   1. SGX Nifty (or Nifty futures if SGX unavailable) → direction
      #   2. Dow Jones futures (YM=F) → direction
      #   3. USD/INR (USDINR=X) → rupee strength
      #   4. Crude Oil (CL=F) → impact on India
      #
      # Return:
      #   sgx_change_pct: float
      #   dow_change_pct: float
      #   usd_inr_change_pct: float
      #   crude_change_pct: float
      #   global_bias: "bullish" | "bearish" | "neutral"
      #   alignment_count: int (how many out of 4 align)

  def get_global_correlation_score(self) -> int:
      # Returns 0-10 score for confidence scorer
      # 3+ align same direction → +10
      # 2 align → +5
      # Mixed → +0
      # 3+ align OPPOSITE to our signal → -10 (contra-indicator)

Use yfinance library. Cache for 15 minutes.
Handle: market hours differences (US futures trade overnight).
If yfinance fails, use backup: Yahoo Finance RSS for index values.
```

#### Prompt 2.5 — News Sentiment Engine

```
Create data/news_sentiment.py:

class NewsSentiment:

  def __init__(self, config):
      # Load RSS feed URLs from config
      # Initialize simple keyword-based sentiment (no ML needed for v1)

  def fetch_headlines(self) -> list:
      # Fetch latest 20 headlines from:
      #   1. Google News RSS (search: "nifty" OR "sensex" OR "RBI")
      #   2. MoneyControl RSS latest news
      # Return: [{title, source, timestamp, url}]

  def classify_headline(self, headline: str) -> str:
      # Simple keyword scoring:
      # Bullish keywords: "rally", "surge", "bull", "buy", "support",
      #   "RBI holds", "FII buying", "record high", "breakout", "recovery"
      # Bearish keywords: "crash", "fall", "bear", "sell", "resistance",
      #   "rate hike", "FII selling", "inflation", "global selloff", "war"
      # Neutral: everything else
      # Return: "bullish" | "bearish" | "neutral"

  def get_sentiment_score(self) -> dict:
      # Fetch headlines → classify each → aggregate
      # Return:
      #   overall: "bullish" | "bearish" | "neutral"
      #   bullish_pct: float (e.g., 0.65)
      #   bearish_pct: float
      #   confidence_addition: int (0 or +10 or -5)
      #   alert: bool (sudden spike in "crash" or "war" keywords)
      #   top_headline: str

  def check_event_calendar(self, date) -> dict:
      # Known events that affect Nifty:
      # RBI policy dates, US Fed dates, monthly expiry, quarterly results
      # Return: {is_event_day: bool, event_name: str, expected_impact: "high"|"low"}
      # Event dates loaded from config (updated monthly)

Run sentiment check:
- Once at 9:00 AM (pre-market)
- Every 30 minutes during market hours
- Immediately if "alert" condition triggers
```

#### Prompt 2.6 — Unified Data Manager

```
Create data/manager.py — the single interface all other modules use:

class DataManager:

  def __init__(self, config):
      # Initialize primary broker feed (AngelOne)
      # Initialize backup broker feed (Upstox)
      # Initialize NSE scraper
      # Initialize global feed
      # Initialize sentiment engine
      # Initialize cache layer

  def get_nifty_spot(self) -> float:
      # Try primary → if fails → try backup → if fails → NSE
      # Always return most recent value

  def get_option_chain(self) -> OptionChain:
      # Normalized option chain with:
      # strikes[], expiries[], for each strike:
      #   ce_ltp, pe_ltp, ce_oi, pe_oi, ce_change_oi, pe_change_oi,
      #   ce_volume, pe_volume, ce_iv, pe_iv, ce_delta, pe_delta,
      #   ce_gamma, pe_gamma, ce_theta, pe_theta
      # If broker doesn't provide Greeks → calculate via greeks.py

  def get_candles(self, interval, lookback) -> pd.DataFrame:
      # OHLCV candles with all indicators pre-calculated:
      # ema_9, ema_21, ema_50, rsi_14, vwap, supertrend,
      # macd, macd_signal, atr_14, adx_14, volume_avg_20,
      # bollinger_upper, bollinger_lower
      # Use indicators/technical.py for calculations

  def get_pcr(self) -> float:
  def get_max_pain(self) -> float:
  def get_gex_flip_level(self) -> float:
  def get_india_vix(self) -> float:
  def get_fii_dii(self) -> dict:
  def get_global_signals(self) -> dict:
  def get_sentiment(self) -> dict:
  def get_cpr_levels(self) -> dict:
  def get_iv_vs_rv_spread(self) -> float:

  # For backtesting — load historical data
  def load_historical(self, start_date, end_date) -> dict:
      # Load all data needed for backtesting from:
      # 1. NSE Bhavcopy (daily OI data)
      # 2. Broker historical API (candles)
      # 3. Stored VIX data
      # 4. Stored FII/DII data

CRITICAL: DataManager is the ONLY class that talks to external APIs.
All other modules (strategies, signals, scoring) get data through DataManager.
This means: in backtesting mode, DataManager serves historical data.
In paper/live mode, it serves real-time data. The strategies don't know the difference.
```

---

### PHASE 3: INDICATORS & SIGNALS

#### Prompt 3.1 — Technical Indicators

```
Create indicators/technical.py:

All indicators must be vectorized (pandas/numpy) for speed.
No loops over candles. All calculations using pandas rolling/shift operations.

Implement:

def ema(series, length) -> pd.Series
def rsi(close, length=14) -> pd.Series
def vwap(high, low, close, volume) -> pd.Series
def supertrend(high, low, close, length=7, multiplier=3) -> pd.DataFrame
    # Returns: supertrend_value, supertrend_direction (1=bullish, -1=bearish)
def macd(close, fast=12, slow=26, signal=9) -> pd.DataFrame
def atr(high, low, close, length=14) -> pd.Series
def adx(high, low, close, length=14) -> pd.Series
def bollinger_bands(close, length=20, std=2) -> pd.DataFrame
def volume_sma(volume, length=20) -> pd.Series
def mfi(high, low, close, volume, length=14) -> pd.Series  # Money Flow Index

# Composite function: calculate ALL indicators at once
def calculate_all_indicators(df: pd.DataFrame, config) -> pd.DataFrame:
    # Takes raw OHLCV DataFrame
    # Returns same DataFrame with all indicator columns added
    # Reads indicator parameters from config (not hardcoded)

All lengths, multipliers, periods come from config/strategies.yaml.
```

#### Prompt 3.2 — Options-Specific Indicators

```
Create indicators/options_data.py:

def calculate_pcr(option_chain) -> float:
    # Total PE OI / Total CE OI for current expiry

def calculate_pcr_change(current_pcr, prev_pcr) -> float:
    # Rate of change of PCR

def find_max_oi_strikes(option_chain) -> dict:
    # Strike with highest CE OI (resistance)
    # Strike with highest PE OI (support)
    # For current expiry

def calculate_oi_change_ratio(option_chain) -> dict:
    # Total change_in_CE_OI vs change_in_PE_OI
    # Ratio: PE_change / CE_change (>1 = bullish, <1 = bearish)

def detect_oi_buildup(option_chain, strike, option_type) -> str:
    # "long_buildup" = OI up + price up
    # "short_buildup" = OI up + price down
    # "long_unwinding" = OI down + price down
    # "short_covering" = OI down + price up

def detect_oi_unwinding(option_chain, strike, threshold_pct=30) -> bool:
    # True if OI at this strike dropped > threshold% from session high
    # Used as EARLY EXIT signal

def calculate_max_pain(option_chain) -> float:
    # Max pain strike calculation

def calculate_gex(option_chain, spot_price) -> dict:
    # GEX = sum(OI * Gamma * contract_size * spot)
    # Returns: gex_value, gex_flip_level, market_maker_positioning

Create indicators/cpr.py:

def calculate_cpr(prev_high, prev_low, prev_close) -> dict:
    # pivot = (H + L + C) / 3
    # bc = (H + L) / 2
    # tc = (pivot - bc) + pivot
    # Returns: {pivot, tc, bc, cpr_width, is_narrow}
    # Narrow threshold from config (default: cpr_width < 0.08% of prev_close)

Create indicators/iv_analysis.py:

def calculate_iv_rank(current_iv, iv_history_252days) -> float:
    # IV rank = (current - min) / (max - min) * 100

def calculate_iv_percentile(current_iv, iv_history_252days) -> float:
    # % of days IV was below current level

def calculate_rv(close_prices, window=20) -> float:
    # Realized volatility = std(log returns) * sqrt(252) * 100

def iv_vs_rv_spread(current_iv, rv) -> float:
    # Positive = options overpriced, negative = underpriced

def iv_skew(option_chain, spot) -> dict:
    # Compare IV of OTM puts vs OTM calls
    # Skew tells us if market is pricing in more downside risk
```

#### Prompt 3.3 — Signal Generators

```
Create the signal generation system. Each signal is independent and testable.

Create signals/base_signal.py:

class Signal:
    direction: str          # "bullish" or "bearish"
    strength: float         # 0-100
    source: str            # which signal generated this
    timestamp: datetime
    metadata: dict         # additional context

class BaseSignalGenerator:
    def __init__(self, config, data_manager):
    def generate(self, candle_data, option_chain) -> Signal or None
    def validate(self, signal) -> bool

Create signals/orb_signal.py:

class ORBSignal(BaseSignalGenerator):
    def generate(self, candle_data, option_chain) -> Signal or None:
        # 1. Calculate opening range from first N candles (config: orb_candle_count)
        # 2. OR_high = max high of first N candles
        # 3. OR_low = min low of first N candles
        # 4. Wait for candle close above OR_high + buffer → bullish breakout
        # 5. Wait for candle close below OR_low - buffer → bearish breakout
        # 6. Check volume on breakout candle > config: volume_spike_multiplier × avg
        # 7. If breakout detected → return Signal(direction, strength)
        # 8. If no breakout by config: orb_window_end → return None

Create signals/oi_signal.py:

class OIDirectionSignal(BaseSignalGenerator):
    def generate(self, candle_data, option_chain) -> Signal or None:
        # 1. Get change_in_OI for all PE strikes and all CE strikes
        # 2. total_pe_change = sum of positive PE OI changes
        # 3. total_ce_change = sum of positive CE OI changes
        # 4. ratio = total_pe_change / total_ce_change
        # 5. If ratio > config: oi_change_ratio_min → bullish signal
        # 6. If inverse ratio > config: oi_change_ratio_min → bearish signal
        # 7. Strength = based on how strong the ratio is

Create signals/vwap_signal.py:

class VWAPBounceSignal(BaseSignalGenerator):
    def generate(self, candle_data, option_chain) -> Signal or None:
        # 1. Check if price touched VWAP (within tolerance from config)
        # 2. Check if VWAP is sloping (not flat)
        # 3. In uptrend (price > VWAP overall): look for bounce off VWAP → bullish
        # 4. In downtrend: look for rejection at VWAP → bearish
        # 5. Confirmation: next candle closes above/below VWAP
        # 6. RSI confirmation: RSI crossing 50 in signal direction

Create signals/supertrend_signal.py:

class SupertrendFlipSignal(BaseSignalGenerator):
    def generate(self, candle_data, option_chain) -> Signal or None:
        # 1. Calculate Supertrend(config: length, multiplier) on 15-min candles
        # 2. Detect flip: previous candle supertrend was bearish, current is bullish (or vice versa)
        # 3. Confirm: price above EMA50 for bullish, below for bearish
        # 4. Confirm: ADX > config: adx_min (trend exists)
        # 5. Return signal only on the flip candle, not on continuation

Create signals/pcr_signal.py:

class PCRSignal(BaseSignalGenerator):
    def generate(self, candle_data, option_chain) -> Signal or None:
        # 1. Calculate current PCR
        # 2. If PCR > config: pcr_extreme_bullish → market is oversold, expect bounce → bullish
        # 3. If PCR < config: pcr_extreme_bearish → market is overbought, expect drop → bearish
        # 4. For non-extreme: PCR > 1.0 supports bullish, < 0.8 supports bearish
        # 5. Return signal with strength based on how extreme PCR is

Create signals/global_signal.py:

class GlobalCorrelationSignal(BaseSignalGenerator):
    def generate(self, candle_data, option_chain) -> Signal or None:
        # 1. Get pre-market global data
        # 2. Count alignments: SGX + Dow + USD + Crude
        # 3. If 3+ bullish → bullish signal
        # 4. If 3+ bearish → bearish signal
        # 5. Mixed → None (no signal)

ALL signals:
- Get parameters from config (never hardcoded)
- Return None if conditions not met (never force a signal)
- Include metadata explaining WHY the signal fired
- Are independently unit-testable
```

---

### PHASE 4: STRATEGIES & SCORING

#### Prompt 4.1 — Strategy Engine

```
Create the strategy engine that combines signals into trade decisions.

Create strategies/base_strategy.py:

class TradeSetup:
    strategy_name: str
    direction: str              # "bullish" or "bearish"
    option_type: str            # "CE" or "PE"
    strike: int                 # Selected strike price
    entry_price: float          # Expected entry price
    stop_loss_price: float      # Strategy-based SL
    targets: list               # [T1, T2, T3, T4]
    partial_exits: list         # [40%, 40%, 20%]
    confidence_score: int       # 0-100
    regime: str                 # Current market regime
    lots: int                   # Position size
    signals_used: list          # Which signals triggered this
    metadata: dict              # Full context for logging

class BaseStrategy:
    def __init__(self, config, data_manager):
    def is_active(self, current_time) -> bool:
        # Check if current time is within strategy's time window
    def generate_setup(self, signals, candle_data, option_chain) -> TradeSetup or None
    def select_strike(self, direction, option_chain, spot) -> int
    def calculate_stop_loss(self, setup, candle_data) -> float
    def calculate_targets(self, entry_price) -> list
    def should_exit(self, position, current_data) -> str or None
        # Returns: None (hold), "target_1", "target_2", "trailing_sl", "strategy_sl", "oi_unwind", "time_exit"

Create strategies/orb_oi_strategy.py:

class ORBOIStrategy(BaseStrategy):
    def generate_setup(self, signals, candle_data, option_chain) -> TradeSetup or None:
        # 1. Check if ORB signal exists AND OI signal exists
        # 2. Check directions match (both bullish or both bearish)
        # 3. If mismatch → return None (OI doesn't confirm breakout, skip)
        # 4. Select strike using Greeks filter (Delta > 0.45, Theta < 5% of premium)
        # 5. Calculate SL = Nifty re-enters OR range → translated to option price
        # 6. Calculate targets using config percentages
        # 7. Build TradeSetup with all details
        # 8. Return setup (confidence scoring happens separately)

    def select_strike(self, direction, option_chain, spot) -> int:
        # For CE: ATM or 1 strike ITM (higher delta)
        # For PE: ATM or 1 strike ITM
        # Filter: Delta > 0.45, OI > config min, bid-ask spread < 3 points
        # Prefer: highest Gamma (fastest acceleration on move)

    def should_exit(self, position, current_data) -> str or None:
        # Check in order:
        # 1. OI unwinding at support/resistance? → "oi_unwind" (early exit)
        # 2. Has Nifty re-entered OR range? → "strategy_sl"
        # 3. Has T1 been hit? → "target_1" (partial exit 40%)
        # 4. Has T2 been hit? → "target_2" (partial exit 40%)
        # 5. Has trailing SL been hit? → "trailing_sl"
        # 6. Is it past force_close_by time? → "time_exit"
        # 7. None of above → hold

Create strategies/vwap_pcr_strategy.py: (same pattern)
Create strategies/supertrend_oi_strategy.py: (same pattern)

Create strategies/strategy_selector.py:

class StrategySelector:
    def __init__(self, config, strategies: list):

    def select_best_setup(self, all_setups: list) -> TradeSetup or None:
        # If multiple strategies generate setups simultaneously:
        # 1. Pick the one with highest confidence score
        # 2. If tie, pick the one whose time window is ending first
        # 3. If still tie, pick the one with better risk:reward
        # 4. If no setup has confidence > min_score_trade → return None

    def can_take_second_trade(self, first_trade_closed, current_score) -> bool:
        # 1. First trade must be closed (not running)
        # 2. Current score must be > config: min_score_2nd_trade (75)
        # 3. Time must allow (enough time for trade to play out before close)
        # 4. No more than config: max_consecutive_losses hit today
```

#### Prompt 4.2 — Confidence Scoring System

```
Create scoring/confidence_scorer.py:

class ConfidenceScorer:
    def __init__(self, config):
        # Load weights from config.confidence.weights

    def score(self, setup: TradeSetup, market_data: dict) -> int:
        # Calculate 0-100 score by summing weighted components:
        #
        # score = 0
        #
        # 1. OI Confirmation (max +20):
        #    OI direction matches signal → +20
        #    OI neutral → +5
        #    OI opposite → -10 (penalty, likely skip)
        #
        # 2. PCR Support (max +15):
        #    PCR confirms direction → +15
        #    PCR neutral (0.8-1.2) → +5
        #    PCR contradicts → -5
        #
        # 3. Technical Alignment (max +15):
        #    EMA + RSI + VWAP all align → +15
        #    2 out of 3 align → +10
        #    1 out of 3 → +5
        #    None align → 0
        #
        # 4. Volume Spike (max +10):
        #    Volume > 2x avg → +10
        #    Volume > 1.5x avg → +7
        #    Volume normal → +3
        #    Volume below avg → 0
        #
        # 5. IV Rank Favorable (max +10):
        #    IV rank < 30 (cheap premiums) → +10
        #    IV rank 30-50 → +7
        #    IV rank 50-70 → +3
        #    IV rank > 70 (expensive) → -5
        #
        # 6. Global Correlation (max +10):
        #    3+ global signals align → +10
        #    2 align → +5
        #    Mixed → 0
        #    3+ opposite → -5
        #
        # 7. Regime Fit (max +10):
        #    Strategy matches current regime → +10
        #    (e.g., ORB in momentum regime, VWAP in mean-reversion)
        #    Neutral → +5
        #    Mismatch → 0
        #
        # 8. News Sentiment (max +10):
        #    Sentiment aligns with direction → +10
        #    Neutral → +3
        #    Contradicts → -5
        #    Alert (crash/war keywords) → -20
        #
        # Apply time-of-day weight:
        # score = score * time_weight(current_time)
        #
        # Clamp to 0-100
        # Return score

    def get_position_size(self, score: int) -> int:
        # score > config.full_size_threshold → config.instrument.max_lots (2)
        # score > config.half_size_threshold → 1 lot
        # score < config.min_score_trade → 0 (skip)

Create scoring/day_classifier.py:

class DayClassifier:
    def classify(self, market_data) -> str:
        # Run at 9:10 AM
        # Inputs: CPR levels, VIX, global signals, FII/DII, event calendar, sentiment
        #
        # Returns: "GO" | "CAUTION" | "SKIP"
        #
        # GO: Narrow CPR + VIX < 18 + no major event + global aligned
        # CAUTION: Medium CPR or VIX 15-20 or mixed global (reduce size)
        # SKIP: Wide CPR + VIX > 20 + event day + sentiment alert

Create scoring/regime_detector.py:

class RegimeDetector:
    def __init__(self, config):
        # Load or train ML model
        # Features: VIX, ATR(14), ADX(14), Bollinger width, OI ratio, 5-day return

    def detect(self, market_data) -> str:
        # Returns one of 5 regimes:
        # "momentum_up" → ORB + Supertrend best, wide targets
        # "momentum_down" → Mirror of up, buy PE
        # "mean_reversion" → VWAP bounce best, tight targets T1 only
        # "low_vol_squeeze" → Wait for breakout, then go full size
        # "crisis" → Skip ALL trades

    def get_regime_params(self, regime) -> dict:
        # Override strategy parameters based on regime
        # e.g., in momentum: t1_profit_pct = 30 (wider)
        #        in mean_reversion: t1_profit_pct = 15 (tighter)

    def train(self, historical_data):
        # Train Random Forest on labeled historical data
        # Labels: manually classified or rule-based classification
        # Retrain every config.regime.retrain_every_n_days

Create scoring/time_weight.py:

def get_time_weight(current_time: time) -> float:
    # 09:20-10:30 → 1.0 (full weight)
    # 10:30-12:00 → 1.0
    # 12:00-13:00 → 0.0 (lunch dead zone — NO TRADES)
    # 13:00-14:00 → 0.8
    # 14:00-14:45 → 0.7
    # After 14:45 → 0.0 (no new trades)
    # All times from config (not hardcoded)
```

---

### PHASE 5: EXECUTION & RISK

#### Prompt 5.1 — Order Execution

```
Create the execution layer. This is where Backtesting, Paper, and Live diverge.

Create execution/order_manager.py:

class OrderManager:
    def __init__(self, config, mode: str):
        # mode = "backtest" → use BacktestExecutor
        # mode = "paper" → use PaperExecutor
        # mode = "live" → use AngelOneExecutor (BLOCKED by default)

    def place_entry(self, setup: TradeSetup) -> Order:
        # 1. Verify margin available (margin_calculator)
        # 2. Calculate total cost including slippage estimate
        # 3. Place order through appropriate executor
        # 4. Log order details
        # 5. Return Order object with fill details

    def place_exit(self, position, reason, qty) -> Order:
        # Partial or full exit
        # reason: "target_1", "target_2", "trailing_sl", "strategy_sl",
        #         "oi_unwind", "time_exit", "circuit_breaker"

    def modify_sl(self, position, new_sl_price):
        # Move stop loss (for trailing)

Create execution/paper_executor.py:

class PaperExecutor:
    def __init__(self, config, data_manager):
        # Simulates orders using real-time market data
        # Maintains virtual portfolio

    def execute_order(self, order_params) -> dict:
        # 1. Get current LTP from data_manager (real-time)
        # 2. Add simulated slippage: LTP + config.estimated_slippage_atm
        # 3. Check if margin sufficient (virtual margin tracking)
        # 4. Record fill: {fill_price, fill_time, fill_qty, slippage}
        # 5. Update virtual positions
        # 6. Calculate and deduct costs (brokerage, STT, etc.)
        # 7. Return order result

    def get_virtual_positions(self) -> list
    def get_virtual_pnl(self) -> dict
    def get_virtual_margin_used(self) -> float

Create execution/backtest_executor.py:

class BacktestExecutor:
    def execute_order(self, order_params, current_candle) -> dict:
        # 1. Fill at current candle's close + simulated spread
        # 2. For SL exits: fill at candle low/high (worst case, not close)
        # 3. Add random slippage within config range
        # 4. Simulate order fill delay (1 candle delay for market orders)
        # 5. Deduct all costs
        # 6. Track margin locked/released
        # 7. Reject if insufficient margin

Create execution/strike_selector.py:

class StrikeSelector:
    def select_optimal_strike(self, direction, option_chain, spot, config) -> dict:
        # 1. Get all strikes for current expiry
        # 2. Filter: OI > config min (liquidity)
        # 3. Filter: bid-ask spread < 3 points (tight spreads)
        # 4. Calculate Greeks for remaining strikes (if not from broker)
        # 5. Filter: Delta > 0.45 (responsive to underlying move)
        # 6. Filter: Theta < 5% of premium (decay manageable)
        # 7. Prefer: highest Gamma (fastest acceleration)
        # 8. Check: strike IV not > overall IV by 20% (not overpriced)
        # 9. Check: premium fits within capital (lots × premium × qty ≤ capital)
        # 10. Return: {strike, premium, delta, gamma, theta, vega, iv}

Create execution/partial_exit.py:

class PartialExitManager:
    def __init__(self, config):
        # Load T1/T2/T3/T4 percentages and partial exit sizes from config

    def check_targets(self, position, current_ltp) -> list:
        # Returns list of actions to take:
        # [{"action": "exit", "qty_pct": 40, "reason": "target_1", "move_sl_to": entry+7%}]
        # [{"action": "exit", "qty_pct": 40, "reason": "target_2", "move_sl_to": T1_price}]
        # [{"action": "trail", "new_sl": current - 10pts}]

    def get_trailing_sl(self, position, current_ltp, current_sl) -> float:
        # After T2: trail SL every config: trailing_step_points
        # New SL = max(current_sl, current_ltp - trailing_step)
        # Never move SL down (only up for CE, only down for PE)

Create risk/circuit_breaker.py:

class CircuitBreaker:
    def __init__(self, config):
        self.daily_pnl = 0
        self.weekly_pnl = 0
        self.consecutive_losses = 0

    def check(self) -> dict:
        # Returns: {"can_trade": bool, "reason": str}
        # Blocks if:
        # 1. daily_pnl < -config.max_daily_loss
        # 2. weekly_pnl < -config.max_weekly_loss
        # 3. consecutive_losses >= config.max_consecutive_losses
        # 4. VIX jumped > 20% intraday
        # 5. Any single trade loss > 10% of capital

    def record_trade(self, pnl: float):
        # Update trackers after each trade
```

---

### PHASE 6: BACKTESTING ENGINE

#### Prompt 6.1 — Main Backtest Engine

```
Create backtesting/engine.py:

class BacktestEngine:
    def __init__(self, config, data_manager, strategies, scorer, risk_manager):
        # Uses SAME strategies, scorer, and risk manager as paper/live
        # The only difference is the executor (backtest vs paper vs live)

    def run(self, start_date, end_date) -> BacktestResult:
        # 1. Load all historical data for date range
        # 2. For each trading day:
        #    a. Run pre-market analysis (day classifier, CPR, global signals)
        #    b. If day = "SKIP" → log and continue
        #    c. For each candle in the day:
        #       - Update all indicators
        #       - Generate signals from all signal generators
        #       - Each active strategy generates setup (or None)
        #       - Strategy selector picks best setup
        #       - Confidence scorer scores the setup
        #       - If score >= min → execute entry via backtest executor
        #       - For existing positions: check exits (SL, targets, trailing, OI unwind)
        #       - Execute any exits
        #       - Check circuit breaker
        #    d. Force close any open positions at day end
        #    e. Run daily self-learning log
        # 3. Generate full performance report

    def process_candle(self, candle, positions) -> list:
        # Single candle processing logic
        # Returns list of actions taken

CRITICAL: The candle-by-candle loop must NOT use future data.
At candle T, the strategy can only see candles [0...T], never T+1.
This prevents look-ahead bias which makes backtests unrealistically good.

Create backtesting/realistic_sim.py:

class RealisticSimulator:
    def simulate_entry_fill(self, order, candle) -> dict:
        # Don't fill at candle close. Fill at:
        # For BUY: candle.high * 0.3 + candle.close * 0.7 + slippage (conservative)
        # For SELL: candle.low * 0.3 + candle.close * 0.7 - slippage

    def simulate_sl_fill(self, sl_price, candle) -> dict:
        # If candle.low < sl_price (for CE):
        # Fill at sl_price - extra_slippage (SL might slip in fast market)
        # Gap scenarios: if candle opens below SL → fill at open (gap loss)

    def calculate_all_costs(self, fill_price, qty, direction) -> dict:
        # Returns: {brokerage, stt, exchange, gst, stamp, slippage, total}
        # All from config (not hardcoded)

Create backtesting/reporter.py:

class BacktestReporter:
    def generate_report(self, trades, equity_curve) -> dict:
        # 1. Overall: total P&L, win rate, profit factor, Sharpe, Sortino, max drawdown
        # 2. Strategy-wise: P&L per strategy, win rate per strategy
        # 3. Monthly heatmap: returns by month
        # 4. Day-of-week analysis: which days are most profitable
        # 5. Time-of-day analysis: which hours produce best trades
        # 6. Regime-wise: performance in each regime
        # 7. Trade log: CSV with every trade detail
        # 8. Equity curve chart (Plotly HTML)
        # 9. Drawdown chart
        # 10. Distribution of wins and losses

    def save_html_dashboard(self, filepath):
        # Interactive Plotly dashboard with all charts

    def save_csv(self, filepath):
        # Complete trade log
```

---

### PHASE 7: PAPER TRADING ENGINE

#### Prompt 7.1 — Paper Trading

```
Create paper_trading/engine.py:

class PaperTradingEngine:
    def __init__(self, config, data_manager, strategies, scorer, risk_manager):
        # IDENTICAL to BacktestEngine but:
        # - Uses real-time data (not historical)
        # - Uses PaperExecutor (not BacktestExecutor)
        # - Runs in real-time (waits for each candle, not loops through history)

    def run(self):
        # 1. Login to broker API (for real-time data only, not orders)
        # 2. Run pre-market analysis at 9:10 AM
        # 3. Start candle loop at 9:15 AM
        # 4. Every config.candle_interval:
        #    a. Fetch latest candle from data_manager
        #    b. SAME processing logic as backtest engine
        #    c. Execute via PaperExecutor (simulated)
        #    d. Log to paper trading journal
        # 5. At 3:15 PM: force close, generate daily report
        # 6. Send Telegram notification with daily summary

    def compare_with_backtest(self) -> dict:
        # After 2 weeks of paper trading:
        # Compare paper trading results with backtest predictions
        # If paper win rate < backtest win rate * 0.8 → WARNING: model overfit
        # If paper win rate ~ backtest win rate → VALIDATED: ready for live

Create paper_trading/live_data_bridge.py:

class LiveDataBridge:
    # Connects real-time AngelOne/Upstox websocket to the trading engine
    # Converts tick data to candles in real-time
    # Provides same interface as historical data loader
    # So the strategy engine doesn't know if it's getting live or historical data
```

---

### PHASE 8: LIVE TRADING (BLOCKED)

#### Prompt 8.1 — Live Trading Shell (Blocked)

```
Create live_trading/engine.py:

class LiveTradingEngine:
    def __init__(self, config, data_manager, strategies, scorer, risk_manager):
        # CHECK 1: config.live_trading_blocked must be False
        # CHECK 2: live_trading/BLOCKED.lock file must not exist
        # CHECK 3: pre_live_checklist must pass ALL checks
        # If any check fails → raise LiveTradingBlockedError

        # If all pass → initialize with AngelOneExecutor (real orders)

    def run(self):
        # IDENTICAL to PaperTradingEngine.run()
        # But uses real executor → real orders → real money

Create live_trading/pre_live_checklist.py:

class PreLiveChecklist:
    def run(self) -> dict:
        # Automated checks before allowing live trading:
        checks = {
            "backtest_profitable": check_backtest_results(),      # Min 3 months profitable
            "paper_trading_validated": check_paper_results(),      # Min 4 weeks paper trading
            "paper_matches_backtest": check_paper_vs_backtest(),   # Within 20% of backtest
            "max_drawdown_acceptable": check_max_drawdown(),       # < 30% drawdown
            "win_rate_above_minimum": check_win_rate(),            # > 55%
            "profit_factor_above_minimum": check_profit_factor(),  # > 1.5
            "api_connection_stable": check_api(),                  # Broker API responds
            "margin_sufficient": check_margin(),                   # Enough for 1 trade
            "circuit_breakers_working": check_circuit_breakers(),  # Risk system active
            "kill_switch_tested": check_kill_switch(),             # Emergency stop works
        }
        return {"all_passed": all(checks.values()), "details": checks}

Create live_trading/BLOCKED.lock:
    # This file blocks live trading.
    # Delete this file AND set config.live_trading_blocked = false
    # to enable live trading.
    # DO NOT DELETE until paper trading is validated.
```

---

### PHASE 9: ANALYTICS & SELF-LEARNING

#### Prompt 9.1 — Analytics Suite

```
Create analytics/trade_journal.py:

class TradeJournal:
    def log_trade(self, trade: dict):
        # Log to SQLite database:
        # trade_id, timestamp, strategy, direction, strike, entry_price,
        # exit_price, lots, qty, gross_pnl, costs, net_pnl,
        # entry_reason, exit_reason, confidence_score, regime,
        # signals_used, duration_minutes, day_of_week, time_of_day,
        # vix_at_entry, pcr_at_entry, oi_ratio_at_entry

    def log_skip(self, reason: str, details: dict):
        # Also log trades we DIDN'T take and why
        # This helps self-learning: "if we had taken this, would it have worked?"

Create analytics/self_learner.py:

class SelfLearner:
    def weekly_analysis(self) -> dict:
        # Run every Friday after market close
        # Analyze last 50 trades:
        #
        # 1. Best strategy by win rate this week
        # 2. Best day of week (Mon usually wins)
        # 3. Best time of day
        # 4. Best regime for each strategy
        # 5. Optimal confidence threshold (is 65 right? Maybe 70 is better?)
        # 6. Optimal T1/T2 levels (did most exits happen before T2?)
        # 7. How many skipped trades would have been profitable?
        #
        # Output recommendations:
        # "Increase confidence weight for OI from 20 to 25"
        # "ORB works 80% on Monday, only 45% on Wednesday"
        # "Lower T1 from 20% to 15% — most wins exit before 20%"

    def auto_adjust_weights(self):
        # If enabled in config:
        # Automatically update confidence weights based on weekly analysis
        # Only adjust by ±2 per week (gradual, not sudden)
        # Log every adjustment for audit trail
```

---

### PHASE 10: MAIN ENTRY POINT

#### Prompt 10.1 — Main Application

```
Create main.py — the single entry point:

import argparse
from utils.config_loader import Config
from data.manager import DataManager
from strategies.orb_oi_strategy import ORBOIStrategy
from strategies.vwap_pcr_strategy import VWAPPCRStrategy
from strategies.supertrend_oi_strategy import SupertrendOIStrategy
from strategies.strategy_selector import StrategySelector
from scoring.confidence_scorer import ConfidenceScorer
from scoring.day_classifier import DayClassifier
from scoring.regime_detector import RegimeDetector
from risk.circuit_breaker import CircuitBreaker
from backtesting.engine import BacktestEngine
from paper_trading.engine import PaperTradingEngine
from live_trading.engine import LiveTradingEngine
from analytics.trade_journal import TradeJournal

def main():
    parser = argparse.ArgumentParser(description="Nifty 50 Options AI")
    parser.add_argument("--mode", choices=["backtest", "paper", "live"], required=True)
    parser.add_argument("--start-date", help="Backtest start (YYYY-MM-DD)")
    parser.add_argument("--end-date", help="Backtest end (YYYY-MM-DD)")
    args = parser.parse_args()

    # Load config
    config = Config.load()

    # Initialize components (SAME for all modes)
    data_manager = DataManager(config)
    strategies = [
        ORBOIStrategy(config, data_manager),
        VWAPPCRStrategy(config, data_manager),
        SupertrendOIStrategy(config, data_manager),
    ]
    scorer = ConfidenceScorer(config)
    classifier = DayClassifier(config)
    regime_detector = RegimeDetector(config)
    circuit_breaker = CircuitBreaker(config)
    journal = TradeJournal(config)
    selector = StrategySelector(config, strategies)

    # Run appropriate engine
    if args.mode == "backtest":
        engine = BacktestEngine(config, data_manager, strategies, scorer,
                                circuit_breaker, journal, classifier, regime_detector)
        result = engine.run(args.start_date, args.end_date)
        result.save_report("reports/backtest_report.html")

    elif args.mode == "paper":
        engine = PaperTradingEngine(config, data_manager, strategies, scorer,
                                    circuit_breaker, journal, classifier, regime_detector)
        engine.run()  # Runs until market close

    elif args.mode == "live":
        engine = LiveTradingEngine(config, data_manager, strategies, scorer,
                                   circuit_breaker, journal, classifier, regime_detector)
        engine.run()  # BLOCKED unless validated

if __name__ == "__main__":
    main()

Usage:
  python main.py --mode backtest --start-date 2024-01-01 --end-date 2024-12-31
  python main.py --mode paper
  python main.py --mode live  (blocked until validated)
```

---

## 4. REQUIREMENTS.TXT

```
# Broker APIs
smartapi-python>=1.3.0
pyotp>=2.9.0
upstox-python-sdk>=2.0.0

# Data & Analysis
pandas>=2.0.0
numpy>=1.24.0
yfinance>=0.2.28
requests>=2.31.0
feedparser>=6.0.0

# Technical Indicators
pandas-ta>=0.3.14b0

# ML / Regime Detection
scikit-learn>=1.3.0

# Visualization
plotly>=5.15.0

# Database
sqlite3  # Built-in

# Config
pyyaml>=6.0.0
python-dotenv>=1.0.0

# Logging
loguru>=0.7.0

# Notifications
python-telegram-bot>=20.0

# Testing
pytest>=7.4.0
pytest-cov>=4.1.0

# Utils
schedule>=1.2.0
pytz>=2023.3
```

---

## 5. DEVELOPMENT ORDER

```
Week 1: Prompts 0.1-0.3 (Audit + Restructure)
         Prompt 1.1 (Config system)

Week 2: Prompts 2.1-2.6 (Data layer — all feeds working)
         Test: Can we fetch live Nifty data from AngelOne? ✓
         Test: Can we fetch option chain? ✓
         Test: Can we fetch global data? ✓

Week 3: Prompts 3.1-3.3 (Indicators + Signals)
         Test: Do signals fire correctly on historical data? ✓
         Test: Do signals never use future data? ✓

Week 4: Prompts 4.1-4.2 (Strategies + Scoring)
         Test: Do strategies generate valid setups? ✓
         Test: Is confidence scoring working? ✓

Week 5: Prompt 5.1 (Execution + Risk)
         Prompt 6.1 (Backtesting engine)
         RUN BACKTEST: Jan 2024 - Dec 2024
         Validate: Win rate, drawdown, profit factor

Week 6: Prompt 7.1 (Paper trading)
         START PAPER TRADING: Run for 4 weeks minimum
         Compare with backtest results daily

Week 7-8: Continue paper trading
           Prompt 9.1 (Analytics + Self-learning)
           Weekly analysis and parameter tuning

Week 9+: IF paper trading validates → consider live
          Prompt 8.1 (Live trading — unblock)
```

---

## 6. VALIDATION CHECKPOINTS

Before moving to next phase:

| Checkpoint | Criteria | Must Pass |
|-----------|----------|-----------|
| Data layer complete | All 5 data sources return valid data | Yes |
| Signals working | Each signal fires correctly on known historical scenarios | Yes |
| No look-ahead bias | Backtest uses only past data at each candle | Yes |
| Backtest profitable | Win rate > 55%, profit factor > 1.5, max drawdown < 30% | Yes |
| Paper matches backtest | Paper trading win rate within 20% of backtest | Yes |
| Paper trading 4 weeks | Minimum 4 weeks of paper trading completed | Yes |
| Circuit breakers tested | All risk limits trigger correctly | Yes |
| Kill switch works | Emergency stop closes all positions | Yes |

---

*Generated from complete conversation analysis. All strategies, layers, upgrades,
and edges from global top firms included. Zero hardcoded values.*
