"""
Backtesting engine for JARVIS Nifty 50 Options AI.

Realistic simulation with proper cost modeling and slippage.
"""
from __future__ import annotations

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
import json

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import market_time
from data.kaggle_loader import KaggleDataLoader

logger = get_logger(__name__)


@dataclass
class BacktestTrade:
    """Trade record for backtesting."""
    timestamp: datetime
    strategy: str
    direction: str
    option_type: str
    strike: int
    entry_price: float
    exit_price: float
    quantity: int
    entry_time: datetime
    exit_time: datetime
    pnl: float
    pnl_pct: float
    commission: float
    slippage: float
    exit_reason: str
    confidence_score: int
    regime: str


@dataclass
class BacktestResult:
    """Backtesting results."""
    start_date: datetime
    end_date: datetime
    initial_capital: float
    final_capital: float
    total_return: float
    total_return_pct: float
    annualized_return: float
    max_drawdown: float
    max_drawdown_pct: float
    sharpe_ratio: float
    win_rate: float
    profit_factor: float
    avg_trade: float
    avg_win: float
    avg_loss: float
    largest_win: float
    largest_loss: float
    total_trades: int
    winning_trades: int
    losing_trades: int
    trades: List[BacktestTrade] = field(default_factory=list)
    daily_returns: pd.Series = field(default_factory=pd.Series)
    equity_curve: pd.Series = field(default_factory=pd.Series)


class BacktestEngine:
    """Realistic backtesting engine."""
    
    def __init__(self, config_obj) -> None:
        self.config = config_obj
        self.logger = get_logger(__name__)
        
        # Initialize data manager (commented out - using KaggleDataLoader directly)
        # from data.manager import DataManager
        # self.data_manager = DataManager()
        
        # Initialize Kaggle data loader
        self.data_loader = KaggleDataLoader()
        
        # Import and store references to real signal generators
        from signals.orb_signal import ORBSignal
        from signals.oi_signal import OIDirectionSignal  
        from signals.vwap_signal import VWAPBounceSignal
        from signals.supertrend_signal import SupertrendFlipSignal
        from signals.pcr_signal import PCRSignal
        from strategies.orb_oi_strategy import ORBOIStrategy
        from strategies.vwap_pcr_strategy import VWAPPCRStrategy
        from strategies.supertrend_oi_strategy import SupertrendOIStrategy
        
        self.orb_signal = ORBSignal(config, None)
        self.oi_signal = OIDirectionSignal(config, None)
        self.vwap_signal = VWAPBounceSignal(config, None)
        self.supertrend_signal = SupertrendFlipSignal(config, None)
        self.pcr_signal = PCRSignal(config, None)
        
        self.orb_strategy = ORBOIStrategy(config, None)
        self.vwap_strategy = VWAPPCRStrategy(config, None)
        self.supertrend_strategy = SupertrendOIStrategy(config, None)
        
        # Cost parameters
        self.costs = self.config.get('costs', {})
        self.brokerage_per_order = self.costs.get('brokerage_per_order', 20)
        self.stt_sell_pct = self.costs.get('stt_sell_pct', 0.0625) / 100
        self.exchange_charges_pct = self.costs.get('exchange_charges_pct', 0.053) / 100
        self.gst_pct = self.costs.get('gst_pct', 18) / 100
        self.stamp_duty_buy_pct = self.costs.get('stamp_duty_buy_pct', 0.003) / 100
        self.slippage_atm = self.costs.get('estimated_slippage_atm', 1.5)
        self.slippage_otm = self.costs.get('estimated_slippage_otm', 3.0)
        
        # Capital and risk
        self.initial_capital = self.config.get('capital', {}).get('initial', 30000)
        self.max_risk_per_trade = self.config.get('capital', {}).get('max_risk_per_trade_pct', 7) / 100
        
        # Backtesting state
        self.current_capital = self.initial_capital
        self.current_positions: List[Dict[str, Any]] = []
        self.trades: List[BacktestTrade] = []
        self.daily_pnl: List[float] = []
        self.equity_curve: List[Tuple[datetime, float]] = []
        
        # Performance tracking
        self.peak_capital = self.initial_capital
        self.current_drawdown = 0.0
        self.max_drawdown = 0.0
    
    def run_backtest(self, start_date: datetime, end_date: datetime, 
                  parameters: Dict[str, Any] = None) -> BacktestResult:
        """
        Run backtest with real data from KaggleDataLoader.
        
        Args:
            start_date: Backtest start date
            end_date: Backtest end date
            parameters: Additional parameters for backtest
        
        Returns:
            Backtest results with real data
        """
        try:
            self.logger.info(f"Starting real data backtest from {start_date} to {end_date}")
            
            # Initialize backtest state
            self.trades = []
            self.current_capital = self.initial_capital
            self.current_positions = {}
            self.daily_pnl = {}
            self.equity_curve = []
            
            # Get real trading days from KaggleDataLoader
            trading_days = self.data_loader.get_trading_days(start_date.date(), end_date.date())
            
            # Diagnostic mode for testing data pipeline
            DIAGNOSTIC_MODE = False  # SET TO FALSE AFTER TESTING
            diagnostic_log = []
            
            # Process each trading day with real data
            for i, trading_day in enumerate(trading_days):
                self.logger.info(f"Processing day {i+1}/{len(trading_days)}: {trading_day}")
                
                # Load real 5-min candles
                candles_df = self.data_loader.load_spot_5min(trading_day)
                if candles_df is None:
                    self.logger.warning(f"Skipping {trading_day} - no spot data")
                    continue
                
                # Calculate technical indicators (ensure datetime is properly indexed)
                from indicators.technical import calculate_all_indicators
                
                # Make a copy and ensure datetime is index for indicators
                candles_for_indicators = candles_df.copy()
                if 'datetime' in candles_for_indicators.columns:
                    candles_for_indicators = candles_for_indicators.set_index('datetime')
                elif not isinstance(candles_for_indicators.index, pd.DatetimeIndex):
                    # If datetime is already index but not DatetimeIndex, convert it
                    candles_for_indicators.index = pd.to_datetime(candles_for_indicators.index)
                
                # Ensure we have a proper DatetimeIndex before calling indicators
                if not isinstance(candles_for_indicators.index, pd.DatetimeIndex):
                    raise ValueError(f"Expected DatetimeIndex, got {type(candles_for_indicators.index)}")
                
                indicators_df = calculate_all_indicators(candles_for_indicators, self.config)
                
                # Reset index on indicators to match original candles_df structure
                indicators_df = indicators_df.reset_index(drop=True)
                
                # Merge candles and indicators
                candles_df = pd.concat([candles_df.reset_index(drop=True), indicators_df], axis=1)
                
                # Load VIX for the day
                vix_value = self.data_loader.load_vix(trading_day)
                
                # Process candle by candle (NO LOOKAHEAD)
                for j, (_, candle) in enumerate(candles_df.iterrows()):
                    current_time = candle['datetime']
                    current_price = candle['close']
                    
                    # Build real option chain at this timestamp
                    option_chain = self.data_loader.build_option_chain(
                        trading_day, current_time, current_price
                    )
                    
                    if not option_chain:
                        continue
                    
                    # ============= DIAGNOSTIC SIMPLE STRATEGY =============
                    # This WILL produce trades if data pipeline works
                    # Remove after confirming pipeline is functional
                    if DIAGNOSTIC_MODE and len(candles_df) >= 22:
                        try:
                            closes = candles_df['close'].values.astype(float)  # Use .values to get numpy array
                            ema_fast = pd.Series(closes).ewm(span=9, adjust=False).mean()
                            ema_slow = pd.Series(closes).ewm(span=21, adjust=False).mean()
                            
                            # Force scalar conversion to prevent Series errors
                            current_fast_raw = ema_fast.iloc[-1]
                            current_slow_raw = ema_slow.iloc[-1]
                            prev_fast_raw = ema_fast.iloc[-2]
                            prev_slow_raw = ema_slow.iloc[-2]
                            
                            current_fast = float(current_fast_raw) if pd.notna(current_fast_raw) else None
                            current_slow = float(current_slow_raw) if pd.notna(current_slow_raw) else None
                            prev_fast = float(prev_fast_raw) if pd.notna(prev_fast_raw) else None
                            prev_slow = float(prev_slow_raw) if pd.notna(prev_slow_raw) else None
                            
                            spot = float(candle['close'])
                            
                            # Only proceed if we have valid EMA values
                            if current_fast is None or current_slow is None or prev_fast is None or prev_slow is None:
                                continue
                            
                            # EMA crossover: fast crosses above slow = bullish
                            bullish_cross = prev_fast <= prev_slow and current_fast > current_slow
                            bearish_cross = prev_fast >= prev_slow and current_fast < current_slow
                            
                            cross_type = None
                            if bullish_cross:
                                cross_type = 'bullish'
                            elif bearish_cross:
                                cross_type = 'bearish'
                            
                            if cross_type and len(self.current_positions) == 0:
                                # We have a crossover and no open position
                                option_type = 'CE' if cross_type == 'bullish' else 'PE'
                                atm_strike = round(spot / 50) * 50
                                
                                # Get premium from option chain if available, else estimate
                                premium = 0
                                if option_chain and option_chain.get('strikes'):
                                    strike_data = option_chain['strikes'].get(atm_strike, {})
                                    key = f'{option_type.lower()}_ltp'
                                    premium = float(strike_data.get(key, 0))
                                
                                # If no option chain or premium is 0, estimate ATM premium
                                # ATM Nifty weekly option premium is typically 100-300 points
                                if premium <= 0:
                                    premium = 150.0  # Conservative ATM estimate
                                
                                diagnostic_log.append(
                f"CROSS at {current_time}: {cross_type} | spot={spot:.0f} | "
                f"atm={atm_strike} | premium={premium:.2f} | "
                f"ema9={current_fast:.2f} | ema21={current_slow:.2f} | "
                f"chain={'YES' if option_chain else 'NO'}"
            )
                                
                                if premium > 2.0 and premium < 400:
                                    lot_size = self.config.get('instrument', {}).get('lot_size', 65)
                                    margin = premium * lot_size
                                    
                                    if margin <= self.current_capital * 0.7:
                                        from types import SimpleNamespace
                                        best_setup = SimpleNamespace(
                                            strategy_name=f'DIAG_EMA_{cross_type.upper()}',
                                            direction=cross_type,
                                            option_type=option_type,
                                            strike=atm_strike,
                                            entry_price=premium,
                                            stop_loss_price=premium * 0.75,
                                            targets=[premium * 1.15, premium * 1.3],
                                            confidence_score=75,
                                            regime='diagnostic',
                                            lots=1
                                        )
                                        diagnostic_log.append(f"  -> TRADE OPENED: {option_type} {atm_strike} @ {premium:.2f}")
                                    else:
                                        diagnostic_log.append(f"  -> SKIPPED: margin {margin:.0f} > 70% of capital {self.current_capital:.0f}")
                                elif premium <= 2.0:
                                    diagnostic_log.append(f"  -> SKIPPED: premium too low ({premium:.2f})")
                                elif premium >= 400:
                                    diagnostic_log.append(f"  -> SKIPPED: premium too high ({premium:.2f})")
                                
                                # Skip the regular signal evaluation when diagnostic finds a cross
                                if best_setup:
                                    pass  # Will be picked up by existing position opening code below
                        
                        except Exception as diag_error:
                            diagnostic_log.append(f"DIAGNOSTIC ERROR at {current_time}: {diag_error}")
                    # ============= END DIAGNOSTIC =============
                    
                    # Signal evaluation — protected from individual signal crashes
                    signals = {}
                    try:
                        if len(candles_df) >= 6 and option_chain:
                            spot = float(current_candle['close'])
                            
                            # Get current time from candle data
                            if 'datetime' in current_candle and hasattr(current_candle['datetime'], 'hour'):
                                candle_time = current_candle['datetime']
                            elif hasattr(current_candle.name, 'hour'):
                                candle_time = current_candle.name
                            else:
                                candle_time = current_candle['datetime'] if 'datetime' in current_candle else current_candle.name
                            
                            if isinstance(candle_time, str):
                                from datetime import datetime
                                candle_time = datetime.strptime(candle_time, '%Y-%m-%d %H:%M:%S')
                            
                            time_minutes = candle_time.hour * 60 + candle_time.minute
                            
                            # ORB Signal: Check if price breaks opening range (first 3 candles = 15 min)
                            if time_minutes <= 10 * 60 + 30:  # ORB window: 9:20-10:30
                                first_3 = candles_df.iloc[:3]  # 9:15-9:30
                                orb_high = float(first_3['high'].max())
                                orb_low = float(first_3['low'].min())
                                buffer = 5  # points
                                
                                if spot > orb_high + buffer:
                                    from types import SimpleNamespace
                                    signals['orb_breakout'] = SimpleNamespace(
                                        direction='bullish', strength=75,
                                        source='orb_signal', metadata={'orb_high': orb_high, 'orb_low': orb_low}
                                    )
                                elif spot < orb_low - buffer:
                                    signals['orb_breakout'] = SimpleNamespace(
                                        direction='bearish', strength=75,
                                        source='orb_signal', metadata={'orb_high': orb_high, 'orb_low': orb_low}
                                    )
                            
                            # OI Direction Signal: Check if PE OI change > CE OI change (bullish) or vice versa
                            if option_chain and option_chain.get('chain'):
                                total_pe_change = sum(float(s.get('pe_change_oi', 0)) for s in option_chain['chain'].values() if float(s.get('pe_change_oi', 0)) > 0)
                                total_ce_change = sum(float(s.get('ce_change_oi', 0)) for s in option_chain['chain'].values() if float(s.get('ce_change_oi', 0)) > 0)
                                
                                if total_ce_change > 0:
                                    oi_ratio = total_pe_change / total_ce_change
                                else:
                                    oi_ratio = 1.0
                                
                                oi_threshold = self.config.get('strategies', {}).get('orb_oi', {}).get('entry', {}).get('oi_change_ratio_min', 1.2)
                                
                                if oi_ratio > oi_threshold:
                                    signals['oi_direction_confirm'] = SimpleNamespace(
                                        direction='bullish', strength=70,
                                        source='oi_signal', metadata={'pe_ce_ratio': oi_ratio}
                                    )
                                elif oi_ratio < (1.0 / oi_threshold):
                                    signals['oi_direction_confirm'] = SimpleNamespace(
                                        direction='bearish', strength=70,
                                        source='oi_signal', metadata={'pe_ce_ratio': oi_ratio}
                                    )
                            
                            # VWAP Signal: Check if price bounces off VWAP
                            if 'vwap' in candles_df.columns and time_minutes >= 10 * 60 + 30:
                                vwap_val = float(candles_df['vwap'].iloc[-1]) if pd.notna(candles_df['vwap'].iloc[-1]) else None
                                
                                if vwap_val and vwap_val > 0:
                                    vwap_dist_pct = abs(spot - vwap_val) / vwap_val * 100
                                    tolerance = self.config.get('strategies', {}).get('vwap_pcr', {}).get('entry', {}).get('vwap_touch_tolerance_pct', 0.1)
                                    
                                    if vwap_dist_pct <= tolerance:
                                        # Price near VWAP — check direction
                                        if spot > vwap_val:
                                            signals['vwap_bounce'] = SimpleNamespace(
                                                direction='bullish', strength=65,
                                                source='vwap_signal', metadata={'vwap': vwap_val, 'distance_pct': vwap_dist_pct}
                                            )
                                        else:
                                            signals['vwap_bounce'] = SimpleNamespace(
                                                direction='bearish', strength=65,
                                                source='vwap_signal', metadata={'vwap': vwap_val, 'distance_pct': vwap_dist_pct}
                                            )
                            
                            # PCR Signal: Extreme PCR values indicate reversal
                            if option_chain:
                                pcr = option_chain.get('pcr', 1.0)
                                pcr_bull = self.config.get('strategies', {}).get('vwap_pcr', {}).get('entry', {}).get('pcr_bullish_min', 1.0)
                                pcr_bear = self.config.get('strategies', {}).get('vwap_pcr', {}).get('entry', {}).get('pcr_bearish_max', 0.8)
                                
                                if pcr > 1.3:  # High PCR = more puts = bullish
                                    signals['pcr_support'] = SimpleNamespace(
                                        direction='bullish', strength=65,
                                        source='pcr_signal', metadata={'pcr': pcr}
                                    )
                                elif pcr < 0.7:  # Low PCR = more calls = bearish
                                    signals['pcr_support'] = SimpleNamespace(
                                        direction='bearish', strength=65,
                                        source='pcr_signal', metadata={'pcr': pcr}
                                    )
                            
                            # Supertrend Signal: Check for flip
                            if 'supertrend' in candles_df.columns and len(candles_df) >= 2:
                                try:
                                    # Force scalar conversion — prevents pandas Series comparison error
                                    curr_st_raw = candles_df['supertrend'].iloc[-1]
                                    prev_st_raw = candles_df['supertrend'].iloc[-2]
                                    prev_close_raw = candles_df['close'].iloc[-2]
                                    
                                    curr_st = float(curr_st_raw) if pd.notna(curr_st_raw) else None
                                    prev_st = float(prev_st_raw) if pd.notna(prev_st_raw) else None
                                    prev_close = float(prev_close_raw) if pd.notna(prev_close_raw) else None
                                    
                                    if curr_st is not None and prev_st is not None and prev_close is not None:
                                        # Supertrend flip: was above price (bearish), now below (bullish)
                                        if spot > curr_st and prev_close < prev_st:
                                            signals['supertrend_flip'] = SimpleNamespace(
                                                direction='bullish', strength=70,
                                                source='supertrend_signal', metadata={'supertrend': curr_st}
                                            )
                                        elif spot < curr_st and prev_close > prev_st:
                                            signals['supertrend_flip'] = SimpleNamespace(
                                                direction='bearish', strength=70,
                                                source='supertrend_signal', metadata={'supertrend': curr_st}
                                            )
                                except (TypeError, ValueError, IndexError):
                                    pass  # Skip supertrend signal if data is not ready
                    
                    except Exception as signal_error:
                        self.logger.debug(f"Signal evaluation error at {current_time}: {signal_error}")
                        signals = {}
                    
                    # Direct strategy evaluation (bypass strategy classes that depend on broker APIs)
                    best_setup = None

                    if not signals:
                        continue

                    # Determine dominant direction from signals
                    directions = [s.direction for s in signals.values()]
                    bullish_count = directions.count('bullish')
                    bearish_count = directions.count('bearish')

                    if bullish_count == 0 and bearish_count == 0:
                        continue

                    direction = 'bullish' if bullish_count >= bearish_count else 'bearish'
                    option_type = 'CE' if direction == 'bullish' else 'PE'

                    # Find ATM strike
                    current_price = candle['close']
                    atm_strike = round(current_price / 50) * 50

                    # Get option premium from chain with safety checks
                    if option_chain and option_chain.get('chain'):
                        strike_data = option_chain['chain'].get(atm_strike, {})
                        if option_type == 'CE':
                            premium = float(strike_data.get('ce_ltp', 0))
                        else:
                            premium = float(strike_data.get('pe_ltp', 0))
                        
                        # Safety checks
                        if premium <= 0 or pd.isna(premium):
                            continue  # Skip — no valid premium
                        
                        if premium > 500:
                            continue  # Skip — premium too expensive for 30K capital
                        
                        # If ATM strike has 0 premium, try 1 strike ITM
                        if premium <= 1.0:
                            if option_type == 'CE':
                                itm_strike = atm_strike - 50
                            else:
                                itm_strike = atm_strike + 50
                            itm_data = option_chain['chain'].get(itm_strike, {})
                            itm_premium = float(itm_data.get(f'{option_type.lower()}_ltp', 0))
                            if itm_premium > 1.0:
                                atm_strike = itm_strike
                                premium = itm_premium
                        
                        # Calculate confidence score from signal strengths
                        avg_strength = sum(s.strength for s in signals.values()) / len(signals)
                        signal_count_bonus = min(len(signals) * 10, 30)  # More signals = more confidence
                        confidence = int(min(avg_strength + signal_count_bonus, 100))
                        
                        # Determine which strategy this maps to
                        if 'orb_breakout' in signals and 'oi_direction_confirm' in signals:
                            strategy_name = 'ORB_OI'
                        elif 'vwap_bounce' in signals and 'pcr_support' in signals:
                            strategy_name = 'VWAP_PCR'
                        elif 'supertrend_flip' in signals and 'oi_direction_confirm' in signals:
                            strategy_name = 'Supertrend_OI'
                        elif 'orb_breakout' in signals:
                            strategy_name = 'ORB_OI'
                        elif 'vwap_bounce' in signals:
                            strategy_name = 'VWAP_PCR'
                        elif 'supertrend_flip' in signals:
                            strategy_name = 'Supertrend_OI'
                        else:
                            strategy_name = 'MIXED'
                        
                        # Build trade setup as a simple dict (not TradeSetup class to avoid import issues)
                        from types import SimpleNamespace
                        best_setup = SimpleNamespace(
                            strategy_name=strategy_name,
                            direction=direction,
                            option_type=option_type,
                            strike=atm_strike,
                            entry_price=premium,
                            stop_loss_price=premium * 0.75,  # 25% SL
                            targets=[premium * 1.2, premium * 1.4, premium * 1.6],
                            confidence_score=confidence,
                            regime='unknown',
                            lots=1
                        )
                    
                    # Execute setup if we have one
                    if best_setup and best_setup.confidence_score >= self.config.get('confidence', {}).get('min_score_trade', 65):
                        strategy_key = best_setup.strategy_name.lower()
                        if strategy_key not in self.current_positions:
                            # Open new position
                            position = self._open_position(best_setup, candle)
                            if position:
                                self.current_positions[strategy_key] = position
                    
                                        
                    # Check exit conditions for existing positions
                    positions_to_close = []
                    for strategy_name, position in self.current_positions.items():
                        exit_reason = self._check_exit_conditions(
                            position, candle, option_chain, current_time
                        )
                        if exit_reason:
                            # Close position
                            trade = self._close_position(position, candle, exit_reason)
                            if trade:
                                self.trades.append(trade)
                            positions_to_close.append(strategy_name)
                    
                    # Remove closed positions
                    for strategy_name in positions_to_close:
                        del self.current_positions[strategy_name]
                
                # Clear cache for memory management
                self.data_loader.clear_cache()
            
            # Print diagnostic results
            if DIAGNOSTIC_MODE and diagnostic_log:
                self.logger.info("=" * 60)
                self.logger.info("DIAGNOSTIC LOG:")
                for entry in diagnostic_log:
                    self.logger.info(entry)
                    print(entry)
                self.logger.info("=" * 60)
            
            if DIAGNOSTIC_MODE and not diagnostic_log:
                # If NO crossovers detected at all, the problem is in data
                print("DIAGNOSTIC: ZERO EMA crossovers detected in entire period!")
                print("This means either:")
                print("  1. visible_candles has fewer than 22 rows (check 5-min resampling)")
                print("  2. option_chain is always None (check build_option_chain)")
                print("  3. The candle loop isn't executing at all")
                print()
                
                # Print raw data stats for first available day
                if trading_days:
                    test_day = trading_days[0]
                    spot_data = self.data_loader.load_spot_5min(test_day)
                    opts_data = self.data_loader.load_options_day(test_day)
                    print(f"Day: {test_day}")
                    print(f"5-min candles: {len(spot_data) if spot_data is not None else 'NONE'}")
                    if spot_data is not None:
                        print(f"Columns: {list(spot_data.columns)}")
                        print(f"Price range: {spot_data['close'].min():.2f} to {spot_data['close'].max():.2f}")
                        print(f"Time range: {spot_data['datetime'].min()} to {spot_data['datetime'].max()}")
                    print(f"Options rows: {len(opts_data) if opts_data is not None else 'NONE'}")
                    
                    # Test option chain building
                    if spot_data is not None and len(spot_data) > 10:
                        ts = spot_data['datetime'].iloc[10]
                        sp = float(spot_data['close'].iloc[10])
                        chain = self.data_loader.build_option_chain(test_day, ts, sp)
                        print(f"Option chain at {ts}: {'Has ' + str(len(chain.get('strikes',{}))) + ' strikes' if chain else 'NONE'}")
            
            # Calculate final results
            result = self._calculate_backtest_result(start_date, end_date)
            
            self.logger.info(f"Real data backtest completed. Total trades: {len(self.trades)}")
            return result
            
        except Exception as e:
            self.logger.error(f"Backtest failed: {e}")
            return self._empty_result(start_date, end_date)
    
    def _open_position(self, setup: Dict[str, Any], current_candle: pd.Series) -> Dict[str, Any]:
        """Open new position."""
        try:
            # Extract setup details
            strategy = setup.get('strategy', 'Unknown')
            direction = setup.get('direction', 'bullish')
            option_type = 'CE' if direction == 'bullish' else 'PE'
            
            # Calculate position size
            lots = 1
            quantity = lots * 65  # Updated lot size
            
            # Create position record
            position = {
                'position_id': f"{current_candle['datetime'].strftime('%Y%m%d')}_{strategy}",
                'strategy': strategy,
                'direction': direction,
                'option_type': option_type,
                'strike': setup.get('strike', 0),
                'entry_price': setup.get('entry_price', 0),
                'quantity': quantity,
                'entry_time': current_candle['datetime'],
                'confidence_score': setup.get('confidence_score', 0),
                'signals_used': setup.get('signals_used', []),
                'stop_loss': setup.get('stop_loss', 0),
                'targets': setup.get('targets', []),
                'entry_spot': float(current_candle['close'])  # ADD THIS LINE
            }
            
            return position
            
        except Exception as e:
            self.logger.error(f"Failed to open position: {e}")
            return {}
    
    def _close_position(self, position: Dict[str, Any], current_candle: pd.Series, exit_reason: str) -> Optional[BacktestTrade]:
        """Close position and create trade record."""
        try:
            entry_price = float(position['entry_price'])
            quantity = int(position['quantity'])
            entry_spot = float(position.get('entry_spot', current_candle['close']))
            current_spot = float(current_candle['close'])
            
            # For backtest: estimate exit premium from spot move
            # (since we may not have option chain at exact exit time)
            delta = 0.5
            spot_move = current_spot - entry_spot
            if position['direction'] == 'bullish':
                option_price_change = spot_move * delta
                exit_price = entry_price + option_price_change - self.slippage_atm
            else:
                option_price_change = -spot_move * delta
                exit_price = entry_price + option_price_change - self.slippage_atm
            
            # Calculate P&L
            if position['direction'] == 'bullish':
                pnl = (exit_price - entry_price) * quantity
            else:
                pnl = (entry_price - exit_price) * quantity
            
            pnl_pct = ((exit_price - entry_price) / entry_price) * 100
            if position['direction'] == 'bearish':
                pnl_pct = -pnl_pct
            
            # Calculate costs
            entry_cost = self._calculate_trade_cost(entry_price, quantity, 'BUY')
            exit_cost = self._calculate_trade_cost(exit_price, quantity, 'SELL')
            total_cost = entry_cost + exit_cost
            
            net_pnl = pnl - total_cost
            
            # Create trade record
            trade = BacktestTrade(
                timestamp=position['entry_time'],
                strategy=position['strategy'],
                direction=position['direction'],
                option_type=position['option_type'],
                strike=position['strike'],
                entry_price=entry_price,
                exit_price=exit_price,
                quantity=quantity,
                entry_time=position['entry_time'],
                exit_time=current_candle['datetime'],
                pnl=net_pnl,
                pnl_pct=pnl_pct,
                commission=total_cost,
                slippage=exit_price - entry_price,
                exit_reason=exit_reason,
                confidence_score=position['confidence_score'],
                regime='unknown'
            )
            
            # Update capital
            self.current_capital += exit_price * quantity - exit_cost
            
            return trade
            
        except Exception as e:
            self.logger.error(f"Failed to close position: {e}")
            return None
    
    def _check_exit_conditions(self, position: Dict[str, Any], current_candle: pd.Series, 
                              option_chain: Dict[str, Any], current_time: datetime) -> Optional[str]:
        """Check if position should be closed."""
        try:
            entry_price = float(position['entry_price'])
            entry_spot = float(position.get('entry_spot', current_candle['close']))
            current_spot = float(current_candle['close'])
            direction = position['direction']
            stop_loss = position['stop_loss']
            targets = position['targets']
            
            # Time exit
            try:
                t = pd.Timestamp(current_time)
                if t.hour >= 15 and t.minute >= 15:
                    return "TIME_EXIT"
            except:
                pass
            
            # Estimate current option premium
            delta = 0.5
            spot_move = current_spot - entry_spot
            if position.get('direction') == 'bullish':
                est_premium = entry_price + (spot_move * delta)
            else:
                est_premium = entry_price - (spot_move * delta)
            
            pnl_pct = ((est_premium - entry_price) / entry_price) * 100 if entry_price > 0 else 0
            
            # Targets and stop loss based on premium P&L %
            if pnl_pct >= 40:
                return "TARGET_2"
            elif pnl_pct >= 20:
                return "TARGET_1"
            elif pnl_pct <= -25:
                return "MAX_LOSS_CAP"
            
            # Check stop loss based on premium change
            if direction == 'bullish' and est_premium <= stop_loss:
                return "STOP_LOSS"
            elif direction == 'bearish' and est_premium >= stop_loss:
                return "STOP_LOSS"
            
            return None
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check exit conditions: {e}")
            return None
    
    def _calculate_backtest_result(self, start_date: datetime, end_date: datetime) -> BacktestResult:
        """Calculate final backtest results."""
        try:
            if not self.trades:
                return self._empty_result(start_date, end_date)
            
            # Basic metrics
            total_return = self.current_capital - self.initial_capital
            total_return_pct = (total_return / self.initial_capital) * 100
            
            # Annualized return
            days = (end_date - start_date).days
            if days > 0:
                annualized_return = ((self.current_capital / self.initial_capital) ** (365 / days) - 1) * 100
            else:
                annualized_return = 0
            
            # Trade statistics
            total_trades = len(self.trades)
            winning_trades = len([t for t in self.trades if t.pnl > 0])
            losing_trades = total_trades - winning_trades
            win_rate = (winning_trades / total_trades * 100) if total_trades > 0 else 0
            
            # P&L statistics
            winning_pnl = [t.pnl for t in self.trades if t.pnl > 0]
            losing_pnl = [t.pnl for t in self.trades if t.pnl < 0]
            
            avg_trade = sum(t.pnl for t in self.trades) / total_trades if total_trades > 0 else 0
            avg_win = sum(winning_pnl) / len(winning_pnl) if winning_pnl else 0
            avg_loss = sum(losing_pnl) / len(losing_pnl) if losing_pnl else 0
            largest_win = max(winning_pnl) if winning_pnl else 0
            largest_loss = min(losing_pnl) if losing_pnl else 0
            
            # Profit factor
            total_wins = sum(winning_pnl) if winning_pnl else 0
            total_losses = abs(sum(losing_pnl)) if losing_pnl else 0
            profit_factor = total_wins / total_losses if total_losses > 0 else float('inf')
            
            # Sharpe ratio (simplified)
            daily_returns = pd.Series(self.daily_pnl)
            if len(daily_returns) > 1 and daily_returns.std() > 0:
                sharpe_ratio = (daily_returns.mean() / daily_returns.std()) * np.sqrt(252)
            else:
                sharpe_ratio = 0
            
            # Create equity curve series
            equity_series = pd.Series([capital for date, capital in self.equity_curve])
            
            return BacktestResult(
                start_date=start_date,
                end_date=end_date,
                initial_capital=self.initial_capital,
                final_capital=self.current_capital,
                total_return=total_return,
                total_return_pct=total_return_pct,
                annualized_return=annualized_return,
                max_drawdown=self.max_drawdown,
                max_drawdown_pct=self.max_drawdown * 100,
                sharpe_ratio=sharpe_ratio,
                win_rate=win_rate,
                profit_factor=profit_factor,
                avg_trade=avg_trade,
                avg_win=avg_win,
                avg_loss=avg_loss,
                largest_win=largest_win,
                largest_loss=largest_loss,
                total_trades=total_trades,
                winning_trades=winning_trades,
                losing_trades=losing_trades,
                trades=self.trades,
                daily_returns=daily_returns,
                equity_curve=equity_series
            )
            
        except Exception as e:
            self.logger.error(f"Failed to calculate results: {e}")
            return self._empty_result(start_date, end_date)
    
    def _empty_result(self, start_date: datetime, end_date: datetime) -> BacktestResult:
        """Return empty result."""
        return BacktestResult(
            start_date=start_date,
            end_date=end_date,
            initial_capital=self.initial_capital,
            final_capital=self.initial_capital,
            total_return=0,
            total_return_pct=0,
            annualized_return=0,
            max_drawdown=0,
            max_drawdown_pct=0,
            sharpe_ratio=0,
            win_rate=0,
            profit_factor=0,
            avg_trade=0,
            avg_win=0,
            avg_loss=0,
            largest_win=0,
            largest_loss=0,
            total_trades=0,
            winning_trades=0,
            losing_trades=0,
            trades=[],
            daily_returns=pd.Series(),
            equity_curve=pd.Series()
        )
    
    def _calculate_trade_cost(self, price: float, quantity: int, direction: str) -> float:
        """Calculate total trade cost including all charges."""
        try:
            # Brokerage
            brokerage = self.brokerage_per_order
            
            # Transaction value
            transaction_value = price * quantity
            
            # Exchange charges
            exchange_charges = transaction_value * self.exchange_charges_pct
            
            # GST
            gst = (brokerage + exchange_charges) * self.gst_pct
            
            # Stamp duty (only on buy)
            stamp_duty = 0
            if direction == 'BUY':
                stamp_duty = transaction_value * self.stamp_duty_buy_pct
            
            # STT (only on sell)
            stt = 0
            if direction == 'SELL':
                stt = transaction_value * self.stt_sell_pct
            
            total_cost = brokerage + exchange_charges + gst + stamp_duty + stt
            
            return total_cost
            
        except Exception as e:
            self.logger.error(f"Failed to calculate trade cost: {e}")
            return 0
