# JARVIS OMEGA v2 — FINAL CLEANUP + FIX (One-Shot)

> **Give this entire file to Windsurf. It handles everything.**

---

## STRICT RULES

```
❌ DO NOT create any new .py files
❌ DO NOT create test scripts, helpers, runners, analyzers, backup copies
❌ DO NOT move files — only delete or modify in-place
✅ DELETE junk files listed in PHASE 1
✅ MODIFY only files listed in PHASE 2
✅ UPDATE CHANGELOG.txt at the end
✅ Run the backtest at the end
```

---

## PHASE 1: DELETE JUNK FILES

These files were created by AI assistants during debugging. They are NOT part of the core
trading system. Delete them safely. The core system does NOT import any of these.

Before deleting each file, run:
  `grep -rn "import <module_name>" --include="*.py" .`
to confirm nothing imports it. If something does import it, DO NOT delete — skip it.

### Root directory .py files to DELETE:

```
DELETE: data_audit_script.py          (21KB — one-time audit script, results already in output/)
DELETE: download_vix_data.py          (4KB — one-time download, VIX already downloaded)
DELETE: generate_final_report.py      (3KB — temp report generator)
DELETE: parquet_analyzer.py           (9KB — temp parquet analyzer)
DELETE: read_parquet_files.py         (2KB — temp parquet reader)
DELETE: verify_options_data.py        (4KB — temp options verifier)
DELETE: analyze_real_backtest.py      (10KB — temp analysis script)
DELETE: run_realistic_backtest.py     (12KB — uses fake np.random data, deprecated)
DELETE: realistic_backtest_engine.py  (27KB — uses fake np.random data, deprecated)
DELETE: download_historical_data.py   (8KB — one-time downloader, data already exists)
DELETE: run_parquet_analysis.ps1      (1KB — temp PowerShell script)
DELETE: requirements_compatible.txt   (1KB — duplicate of requirements_new.txt)
DELETE: requirements_new_py313.txt    (1KB — duplicate for specific Python version)
```

Verify BEFORE deleting — run this check for each:
```bash
grep -rn "from realistic_backtest_engine\|import realistic_backtest_engine" --include="*.py" . | grep -v __pycache__
grep -rn "from run_realistic_backtest\|import run_realistic_backtest" --include="*.py" . | grep -v __pycache__
grep -rn "from data_audit_script\|import data_audit_script" --include="*.py" . | grep -v __pycache__
grep -rn "from download_vix_data\|import download_vix_data" --include="*.py" . | grep -v __pycache__
grep -rn "from generate_final_report\|import generate_final_report" --include="*.py" . | grep -v __pycache__
grep -rn "from parquet_analyzer\|import parquet_analyzer" --include="*.py" . | grep -v __pycache__
grep -rn "from read_parquet_files\|import read_parquet_files" --include="*.py" . | grep -v __pycache__
grep -rn "from verify_options_data\|import verify_options_data" --include="*.py" . | grep -v __pycache__
grep -rn "from analyze_real_backtest\|import analyze_real_backtest" --include="*.py" . | grep -v __pycache__
grep -rn "from download_historical_data\|import download_historical_data" --include="*.py" . | grep -v __pycache__
```

If ANY grep returns a result → DO NOT delete that file. Skip it and note why.

### Root directory non-py files to DELETE:

```
DELETE: AUDIT_REPORT.md               (6KB — generated report, info is in output/)
DELETE: JARVIS_OMEGA_COMPLETE_FIX_GUIDE.md  (19KB — this fix guide replaces it)
```

### Backtesting junk to DELETE:

```
DELETE: backtesting/backtest_engine_corrupted.py  (31KB — corrupted backup, useless)
DELETE: backtesting/backtest_engine_helper.py     (9KB — helper created during debugging)
```

Same verification:
```bash
grep -rn "from backtesting.backtest_engine_corrupted\|import backtest_engine_corrupted" --include="*.py" . | grep -v __pycache__
grep -rn "from backtesting.backtest_engine_helper\|import backtest_engine_helper" --include="*.py" . | grep -v __pycache__
```

### Empty directories to DELETE:

```
DELETE: data/signal_generators/    (empty folder)
DELETE: data/chain/                (empty folder)
DELETE: models/                    (empty folder)
```

### __pycache__ cleanup:

```bash
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null
find . -name "*.pyc" -delete 2>/dev/null
```

### Large log files to TRUNCATE (keep file, clear content):

```bash
echo "" > logs/jarvis_20260410.log
echo "" > logs/jarvis_errors.log
echo "" > logs/jarvis_20260411.log
```

### Old fake output files to DELETE:

These contain results from the fake np.random backtest engine. They are misleading.

```
DELETE: output/backtest_2024-09-01_2024-10-31.json    (1.4MB — fake np.random results)
DELETE: output/backtest_2024_simple.csv                (fake results)
DELETE: output/backtest_2024_simple_summary.json       (fake results)
DELETE: output/backtest_last90d.log                    (fake results)
DELETE: output/backtest_summary.json                   (empty file, 2 bytes)
DELETE: output/backtest_trades.csv                     (fake results)
DELETE: output/evolution_last.json                     (fake evolution data)
DELETE: output/evolution_monthly_report.txt            (fake report)
DELETE: output/evolution_trades.csv                    (fake trades)
DELETE: output/final_real_backtest_results.json        (shows 0 trades from broken engine)
DELETE: output/forward_test_sep_oct_2024.json          (fake forward test)
DELETE: output/jarvis_backtest_full.csv                (fake full backtest)
DELETE: output/master_audit.csv                        (old audit)
DELETE: output/minimal_backtest_results.csv            (fake results)
DELETE: output/minimal_real_backtest_results.json      (fake results)
DELETE: output/parity_test_results.json                (fake parity test)
DELETE: output/performance_analysis_report.txt         (fake performance)
DELETE: output/phase2_truthful_backtest.csv            (still fake despite name)
DELETE: output/phase3_1month_summary.json              (fake phase 3)
DELETE: output/phase3_1month_truthful_backtest.csv     (fake)
DELETE: output/phase3_1month_validation_report.json    (fake)
DELETE: output/phase3_cleanup_plan.json                (old plan)
DELETE: output/phase3_full_backtest_config.json        (old config)
DELETE: output/phase3_realistic_pnl_results.csv        (fake P&L)
DELETE: output/real_backtest_analysis.json              (fake analysis)
DELETE: output/real_backtest_full_report.txt            (fake report)
DELETE: output/realistic_backtest_results.json          (fake results)
DELETE: output/sample_backtest_results.json             (fake sample)
DELETE: output/simple_real_backtest_results.json        (fake)
DELETE: output/verification_log.txt                     (old verification)
DELETE: output/zero_trades_diagnostics.json             (old diagnostic)
DELETE: output/decisions/jarvis_decisions.jsonl          (2MB — old fake decisions)
DELETE: output/decisions/paper_trading_state.json        (old state)
```

KEEP these output files (they contain useful audit data):
```
KEEP: output/README.txt
KEEP: output/data_audit_report.json
KEEP: output/data_inventory_after_cleanup.json
KEEP: output/data_quality_report.json
KEEP: output/data_readiness_report.json
KEEP: output/deleted_fake_files_log.json
KEEP: output/go_live_checklist_results.json
```

### Audit directory cleanup:

```
DELETE: audit/inventory_before_cleanup.txt   (23MB — massive old inventory, no longer needed)
```

---

## PHASE 2: FIX REMAINING BUGS

After Phase 1 cleanup, fix these bugs in existing files.

### FIX A: backtesting/backtest_engine.py — Pandas Scalar Conversion

**Problem:** Signal evaluation crashes because pandas values are compared
without float() conversion, causing "ambiguous truth value" errors.

**Find** the signal evaluation section in run_backtest() method.
**Ensure** every value extracted from a DataFrame or option_chain dict is wrapped
in float() before any comparison.

Specifically, find and fix ALL instances of this pattern:

WRONG:
```python
spot > curr_st
```

RIGHT:
```python
float(spot) > float(curr_st)
```

Apply to EVERY comparison in the signal block. The key variables that need float():
- `spot` (from current_candle['close'])
- `orb_high`, `orb_low` (from first_3['high'].max(), first_3['low'].min())
- `vwap_val` (from visible_candles['vwap'].iloc[-1])
- `curr_st`, `prev_st`, `prev_close` (from visible_candles['supertrend'].iloc[-1] etc.)
- `pcr` (from option_chain.get('pcr'))
- `oi_ratio` (calculated from option chain OI values)

Also wrap each individual signal in its own try-except:

```python
signals = {}

if len(visible_candles) >= 6 and option_chain:
    spot = float(current_candle['close'])

    # ORB Signal
    try:
        if time_minutes <= 10 * 60 + 30 and candle_idx >= 3:
            first_3 = candles_with_indicators.iloc[:3]
            orb_high = float(first_3['high'].max())
            orb_low = float(first_3['low'].min())
            buffer = 5
            if spot > orb_high + buffer:
                signals['orb_breakout'] = {'direction': 'bullish', 'strength': 75, 'source': 'orb_signal', 'metadata': {'orb_high': orb_high, 'orb_low': orb_low}}
            elif spot < orb_low - buffer:
                signals['orb_breakout'] = {'direction': 'bearish', 'strength': 75, 'source': 'orb_signal', 'metadata': {'orb_high': orb_high, 'orb_low': orb_low}}
    except Exception:
        pass

    # OI Direction Signal
    try:
        if option_chain.get('strikes'):
            total_pe_change = sum(float(s.get('pe_change_oi', 0)) for s in option_chain['strikes'].values() if float(s.get('pe_change_oi', 0)) > 0)
            total_ce_change = sum(float(s.get('ce_change_oi', 0)) for s in option_chain['strikes'].values() if float(s.get('ce_change_oi', 0)) > 0)
            if total_ce_change > 0:
                oi_ratio = total_pe_change / total_ce_change
            else:
                oi_ratio = 1.0
            if oi_ratio > 1.2:
                signals['oi_direction_confirm'] = {'direction': 'bullish', 'strength': 70, 'source': 'oi_signal', 'metadata': {'pe_ce_ratio': round(oi_ratio, 2)}}
            elif oi_ratio < 0.83:
                signals['oi_direction_confirm'] = {'direction': 'bearish', 'strength': 70, 'source': 'oi_signal', 'metadata': {'pe_ce_ratio': round(oi_ratio, 2)}}
    except Exception:
        pass

    # VWAP Bounce Signal
    try:
        if 'vwap' in visible_candles.columns and time_minutes >= 10 * 60 + 30:
            vwap_raw = visible_candles['vwap'].iloc[-1]
            if pd.notna(vwap_raw):
                vwap_val = float(vwap_raw)
                if vwap_val > 0:
                    vwap_dist_pct = abs(spot - vwap_val) / vwap_val * 100
                    if vwap_dist_pct <= 0.15:
                        direction = 'bullish' if spot > vwap_val else 'bearish'
                        signals['vwap_bounce'] = {'direction': direction, 'strength': 65, 'source': 'vwap_signal', 'metadata': {'vwap': vwap_val, 'distance_pct': round(vwap_dist_pct, 3)}}
    except Exception:
        pass

    # PCR Signal
    try:
        pcr = float(option_chain.get('pcr', 1.0))
        if pcr > 1.3:
            signals['pcr_support'] = {'direction': 'bullish', 'strength': 65, 'source': 'pcr_signal', 'metadata': {'pcr': round(pcr, 3)}}
        elif pcr < 0.7:
            signals['pcr_support'] = {'direction': 'bearish', 'strength': 65, 'source': 'pcr_signal', 'metadata': {'pcr': round(pcr, 3)}}
    except Exception:
        pass

    # Supertrend Flip Signal
    try:
        if 'supertrend' in visible_candles.columns and len(visible_candles) >= 2:
            curr_st = float(visible_candles['supertrend'].iloc[-1]) if pd.notna(visible_candles['supertrend'].iloc[-1]) else None
            prev_st = float(visible_candles['supertrend'].iloc[-2]) if pd.notna(visible_candles['supertrend'].iloc[-2]) else None
            prev_close = float(visible_candles['close'].iloc[-2]) if pd.notna(visible_candles['close'].iloc[-2]) else None
            if curr_st is not None and prev_st is not None and prev_close is not None:
                if spot > curr_st and prev_close < prev_st:
                    signals['supertrend_flip'] = {'direction': 'bullish', 'strength': 70, 'source': 'supertrend_signal', 'metadata': {'supertrend': curr_st}}
                elif spot < curr_st and prev_close > prev_st:
                    signals['supertrend_flip'] = {'direction': 'bearish', 'strength': 70, 'source': 'supertrend_signal', 'metadata': {'supertrend': curr_st}}
    except Exception:
        pass
```

### FIX B: backtesting/backtest_engine.py — Exit Logic (Use Delta-Approximated Option P&L)

**Problem:** Exit conditions compare spot price changes but we're trading options.
A 50-point Nifty move = ~25-point option move (delta 0.5 for ATM).

**Find** the `_open_position` method. Add `entry_spot` field:
```python
position = {
    # ... all existing fields ...
    'entry_spot': float(current_candle['close']),  # ADD THIS
}
```

**Find** the `_check_exit_conditions` method. Replace the P&L calculation:
```python
def _check_exit_conditions(self, position, current_candle, option_chain, current_time):
    current_spot = float(current_candle['close'])
    entry_spot = float(position.get('entry_spot', current_spot))
    entry_price = float(position.get('entry_price', 0))
    
    if entry_price <= 0:
        return "INVALID_ENTRY"
    
    # Time exit
    try:
        t = pd.Timestamp(current_time)
        if t.hour >= 15 and t.minute >= 15:
            return "TIME_EXIT"
    except Exception:
        pass
    
    # Approximate option premium using delta
    delta = 0.5
    spot_move = current_spot - entry_spot
    if position.get('direction') == 'bullish':
        est_premium = entry_price + (spot_move * delta)
    else:
        est_premium = entry_price - (spot_move * delta)
    
    pnl_pct = ((est_premium - entry_price) / entry_price) * 100 if entry_price > 0 else 0
    
    if pnl_pct >= 40:
        return "TARGET_2"
    elif pnl_pct >= 20:
        return "TARGET_1"
    elif pnl_pct <= -25:
        return "MAX_LOSS_CAP"
    
    return None
```

**Find** the `_close_position` method. Fix exit price:
```python
def _close_position(self, position, current_candle, exit_reason):
    try:
        entry_price = float(position['entry_price'])
        entry_spot = float(position.get('entry_spot', current_candle['close']))
        current_spot = float(current_candle['close'])
        quantity = int(position['quantity'])
        
        # Approximate option exit price using delta
        delta = 0.5
        spot_move = current_spot - entry_spot
        if position['direction'] == 'bullish':
            exit_price = max(entry_price + (spot_move * delta) - self.slippage_atm, 0.05)
        else:
            exit_price = max(entry_price - (spot_move * delta) - self.slippage_atm, 0.05)
        
        gross_pnl = (exit_price - entry_price) * quantity
        
        # ... keep existing cost calculation (brokerage, STT, etc.) ...
```

### FIX C: config/settings.yaml — Verify Values

Ensure these exact values:
```yaml
instrument:
  lot_size: 65

confidence:
  min_score_trade: 65
```

Run: `grep -n "lot_size:\|min_score_trade:" config/settings.yaml`
Both must show 65. If min_score_trade is 30 (from earlier testing), change it back to 65.

### FIX D: START_JARVIS.vbs — Make Real VBScript

Replace the entire content of START_JARVIS.vbs with:

```vbscript
' JARVIS OMEGA v2 Launcher
Set WshShell = CreateObject("WScript.Shell")
WshShell.Popup "JARVIS OMEGA v2 starting...", 2, "JARVIS", 64
batPath = Replace(WScript.ScriptFullName, "START_JARVIS.vbs", "START_JARVIS.bat")
WshShell.Run "cmd /c """ & batPath & """", 1, False
```

### FIX E: backtesting/backtest_engine.py — Holiday Calendar

Find the `_is_holiday` method. Replace with:

```python
def _is_holiday(self, date) -> bool:
    """Check holiday. Note: KaggleDataLoader already filters to real trading days."""
    try:
        from config.nse_calendar import NSE_HOLIDAYS
        return date in NSE_HOLIDAYS or date.weekday() >= 5
    except ImportError:
        return date.weekday() >= 5
```

If nse_calendar.py uses a different variable name, check first:
```bash
grep -n "HOLIDAY\|holiday\|def " config/nse_calendar.py
```
And use whatever variable/function it exports.

---

## PHASE 3: RUN BACKTEST

After Phase 1 (cleanup) and Phase 2 (fixes), run this in terminal:

```bash
python -c "
import sys
sys.path.insert(0, '.')
from datetime import datetime
from backtesting.backtest_engine import BacktestEngine
from utils.config_loader import config
from data.kaggle_loader import KaggleDataLoader
import json

kl = KaggleDataLoader()
all_days = kl.get_trading_days(kl.available_spot_dates[0], kl.available_spot_dates[-1])
test_days = all_days[-22:] if len(all_days) >= 22 else all_days
start = datetime.combine(test_days[0], datetime.min.time())
end = datetime.combine(test_days[-1], datetime.min.time())

print(f'Backtest: {test_days[0]} to {test_days[-1]} ({len(test_days)} days)')

engine = BacktestEngine(config)
result = engine.run_backtest(start, end)

print(f'Trades: {result.total_trades}')
print(f'Wins: {result.winning_trades} | Losses: {result.losing_trades}')
print(f'Win rate: {result.win_rate:.1f}%')
print(f'P&L: Rs {result.total_return:.2f} ({result.total_return_pct:.2f}%)')
print(f'Capital: Rs {result.initial_capital} -> Rs {result.final_capital:.2f}')
print(f'Profit factor: {result.profit_factor:.2f}')

if result.trades:
    print()
    for t in result.trades[:10]:
        print(f'  {t.timestamp} | {t.strategy} | {t.direction} | {t.option_type} | Strike:{t.strike} | Entry:{t.entry_price:.2f} | Exit:{t.exit_price:.2f} | P&L:Rs {t.pnl:.2f} | {t.exit_reason}')
    
    from collections import Counter
    strat_counts = Counter(t.strategy for t in result.trades)
    print()
    for s in strat_counts:
        wins = sum(1 for t in result.trades if t.strategy == s and t.pnl > 0)
        pnl = sum(t.pnl for t in result.trades if t.strategy == s)
        print(f'  {s}: {strat_counts[s]} trades, {wins} wins, P&L: Rs {pnl:.2f}')
    
    with open('output/first_real_backtest_results.json', 'w') as f:
        json.dump({'period': f'{test_days[0]} to {test_days[-1]}', 'total_trades': result.total_trades, 'win_rate': round(result.win_rate,2), 'total_pnl': round(result.total_return,2)}, f, indent=2, default=str)

if result.total_trades == 0:
    print('ZERO TRADES — check logs:')
    import glob
    for lf in sorted(glob.glob('logs/jarvis_*.log'))[-1:]:
        with open(lf) as f:
            for line in f.readlines()[-20:]:
                print(f'  {line.strip()}')
"
```

---

## PHASE 4: UPDATE CHANGELOG.txt

Append:

```
[2026-04-11] FINAL CLEANUP + FIX
DELETED (junk files):
  - 13 root .py scripts (audit, analyzer, downloader, verifier scripts)
  - 2 backtesting backup/helper files
  - 30+ old fake output files from np.random backtest
  - 23MB audit inventory file
  - 3 empty directories (models/, data/chain/, data/signal_generators/)
  - All __pycache__ directories
  - Truncated large log files
FIXED:
  - Pandas scalar conversion in all signal evaluations (float() wrapping)
  - Individual try-except per signal (one crash doesn't kill others)
  - Exit logic uses delta-approximated option premium
  - entry_spot tracked in position for proper P&L
  - config verified: lot_size=65, min_score_trade=65
  - START_JARVIS.vbs converted to real VBScript
  - Holiday calendar uses nse_calendar.py
RESULT: [update with actual trade count and P&L]
```

---

## EXPECTED FILE STRUCTURE AFTER CLEANUP

```
jarvis-omega-v2/
├── config/
│   ├── __init__.py
│   ├── broker_config.yaml
│   ├── broker_config_template.yaml
│   ├── nse_calendar.py
│   ├── regime_params.yaml
│   ├── settings.yaml
│   ├── strategies.yaml
│   └── strategy_times.py
├── data/
│   ├── angelone_feed.py
│   ├── global_feed.py
│   ├── instrument_master.json
│   ├── kaggle_loader.py
│   ├── manager.py
│   ├── news_sentiment.py
│   ├── nse_scraper.py
│   ├── upstox_feed.py
│   ├── pipeline_summary.json
│   ├── nifty_data/          (1203 days spot + options + futures + VIX)
│   ├── options/             (parquet files)
│   ├── spot/                (parquet files)
│   └── vix/                 (parquet files)
├── indicators/
│   ├── cpr.py
│   ├── iv_analysis.py
│   ├── options_data.py
│   └── technical.py
├── signals/
│   ├── base_signal.py
│   ├── global_signal.py
│   ├── oi_signal.py
│   ├── orb_signal.py
│   ├── pcr_signal.py
│   ├── supertrend_signal.py
│   └── vwap_signal.py
├── strategies/
│   ├── base_strategy.py
│   ├── orb_oi_strategy.py
│   ├── supertrend_oi_strategy.py
│   └── vwap_pcr_strategy.py
├── scoring/
│   ├── confidence_scorer.py
│   └── regime_detector.py
├── execution/
│   └── execution_engine.py
├── risk/
│   ├── risk_manager.py
│   └── trail_manager.py
├── backtesting/
│   └── backtest_engine.py
├── paper_trading/
│   └── paper_engine.py
├── live_trading/
│   └── live_detector.py
├── analytics/
│   ├── performance_analytics.py
│   └── self_learning.py
├── features/
│   └── nifty_50_features.py
├── utils/
│   ├── config_loader.py
│   ├── data_validator.py
│   ├── logger.py
│   ├── notifier.py
│   └── time_utils.py
├── tests/                   (empty — to be populated later)
├── output/                  (clean — only audit reports)
├── logs/                    (clean — truncated)
├── main_new.py
├── data_pipeline.py
├── data_pipeline_config.py
├── requirements_new.txt
├── .env
├── .env.example
├── START_JARVIS.bat
├── START_JARVIS.vbs
├── CLEAR_CACHE.ps1
├── CHANGELOG.txt
├── LICENSE
├── README.md
├── PROJECT_DOCUMENTATION.md
├── FUTURE_UPDATES.md
└── Nifty50_AI_Complete_Blueprint.md
```

Verify final structure:
```bash
find . -name "*.py" -not -path "./.git/*" -not -path "./__pycache__/*" -not -path "./.venv/*" | sort
```

Expected: ~30 .py files (not 50+).
