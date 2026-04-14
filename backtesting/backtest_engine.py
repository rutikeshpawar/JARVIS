"""
Backtesting engine for JARVIS Nifty 50 Options AI.

Realistic simulation with proper cost modeling and slippage.
"""
from __future__ import annotations

try:
    import pandas as pd
except ImportError as e:
    print(f"Warning: pandas import failed ({e}). Using basic data structures.")
    pd = None
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
import json

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import market_time
from data.kaggle_loader import KaggleDataLoader
from indicators.options_data import (
    calculate_option_premium, get_atm_strike, days_to_next_expiry
)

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
    entry_spot: float  # Nifty spot at entry
    vix_at_entry: float  # VIX at entry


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
    
    def __init__(self, config_obj, mode='backtest') -> None:
        self.mode = mode  # 'backtest' or 'paper'
        self.config = config_obj
        self.logger = get_logger(__name__)
        print(f"[ENGINE INIT] lot_size={config.get('instrument',{}).get('lot_size')}")
        print(f"[ENGINE INIT] min_conf={self.min_conf if hasattr(self,'min_conf') else 'not set'}")
        print(f"[ENGINE INIT] mode={self.mode}")
        
        if mode == 'paper':
            from data.manager import DataManager
            self.data_manager = DataManager()
            self.nifty_token = '99926000'
            print("[ENGINE INIT] Paper trading mode - using DataManager")
        else:
            # Initialize Kaggle data loader
            self.data_loader = KaggleDataLoader()
            print("[ENGINE INIT] Backtest mode - using KaggleDataLoader")
        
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
        self.slippage_atm = self.costs.get('estimated_slippage_atm', 2.5)
        self.slippage_otm = self.costs.get('estimated_slippage_otm', 3.0)
        
        # Capital and risk
        self.initial_capital = self.config.get('capital', {}).get('initial', 30000)
        self.max_risk_per_trade = self.config.get('capital', {}).get('max_risk_per_trade_pct', 10) / 100
        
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
    
    def _build_option_chain(
        self, 
        options_df: pd.DataFrame, 
        candle_time: pd.Timestamp
    ) -> dict:
        """
        Build option chain snapshot for a given timestamp.
        Calculates PCR from real CE/PE OI data.
        Returns dict with pcr, total_ce_oi, total_pe_oi,
        atm_ce_volume, atm_pe_volume.
        """
        if options_df is None or options_df.empty:
            return {'pcr': 1.0, 'total_ce_oi': 0, 
                    'total_pe_oi': 0, 'atm_ce_volume': 0,
                    'atm_pe_volume': 0}
        
        try:
            # Get options active at this timestamp
            # Use 5-minute window matching candle time
            window_start = candle_time - pd.Timedelta(minutes=5)
            mask = (
                (options_df['datetime'] >= window_start) & 
                (options_df['datetime'] <= candle_time)
            )
            snapshot = options_df[mask].copy()
            
            if snapshot.empty:
                return {'pcr': 1.0, 'total_ce_oi': 0,
                        'total_pe_oi': 0, 'atm_ce_volume': 0,
                        'atm_pe_volume': 0}
            
            # Detect CE vs PE from symbol name
            snapshot['option_type'] = snapshot['symbol'].str.extract(
                r'(CE|PE)$'
            )
            
            ce_data = snapshot[snapshot['option_type'] == 'CE']
            pe_data = snapshot[snapshot['option_type'] == 'PE']
            
            total_ce_oi = float(ce_data['oi'].sum())
            total_pe_oi = float(pe_data['oi'].sum())
            
            # PCR = Put OI / Call OI
            pcr = (total_pe_oi / total_ce_oi 
                   if total_ce_oi > 0 else 1.0)
            
            # Volume for ATM (use top OI strikes as proxy)
            atm_ce_vol = float(ce_data['volume'].sum())
            atm_pe_vol = float(pe_data['volume'].sum())
            
            return {
                'pcr': round(pcr, 3),
                'total_ce_oi': total_ce_oi,
                'total_pe_oi': total_pe_oi,
                'atm_ce_volume': atm_ce_vol,
                'atm_pe_volume': atm_pe_vol
            }
        except Exception as e:
            self.logger.warning(f"Option chain build failed: {e}")
            return {'pcr': 1.0, 'total_ce_oi': 0,
                    'total_pe_oi': 0, 'atm_ce_volume': 0,
                    'atm_pe_volume': 0}
    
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
        # No try-except - errors must be visible, not hidden
        self.logger.info(f"Starting real data backtest from {start_date} to {end_date}")
        
        # Initialize backtest state
        self.trades = []
        self.current_capital = self.initial_capital
        self.current_positions = []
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
            
            # Load real options data for volume, OI, and PCR
            options_df = self.data_loader.load_options_day(trading_day)
            if options_df is None:
                self.logger.warning(f"No options data for {trading_day} - using empty chain")
                options_df = pd.DataFrame()
            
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
            
            # Bulletproof DataFrame to dict conversion
            # .to_dict('records') then force every value to Python native
            candles_list = []
            for record in candles_df.to_dict('records'):
                clean = {}
                for k, v in record.items():
                    if k == 'datetime':
                        clean[k] = v
                    elif isinstance(v, (int, float, str, bool, type(None))):
                        clean[k] = v
                    else:
                        # Handles numpy int64, float64, pandas Timestamp, Series, etc
                        try:
                            clean[k] = float(v)
                        except (TypeError, ValueError):
                            clean[k] = str(v)
                candles_list.append(clean)
            all_closes = [float(c['close']) for c in candles_list]
            all_highs = [float(c['high']) for c in candles_list]
            all_lows = [float(c['low']) for c in candles_list]
            
            # Calculate running VWAP from OHLC (typical price * volume proxy)
            # Since we have no volume, use (H+L+C)/3 as typical price
            # and accumulate as time-weighted average
            cum_tp = 0
            cum_count = 0
            for ci in range(len(candles_list)):
                tp = (float(candles_list[ci]['high']) + float(candles_list[ci]['low']) + float(candles_list[ci]['close'])) / 3
                cum_tp += tp
                cum_count += 1
                candles_list[ci]['vwap'] = cum_tp / cum_count
            
            # Load VIX for the day
            vix_value = self.data_loader.load_vix(trading_day)
            
            # Initialize day tracking variables
            day_trades = 0
            day_pnl = 0.0
            consecutive_losses = 0
            cooldown_until = 0
            
            # Pure Python EMA calculation
            def ema(values, span):
                mult = 2.0 / (span + 1)
                result = [values[0]]
                for v in values[1:]:
                    result.append(v * mult + result[-1] * (1 - mult))
                return result
            
            strategies_traded_today = set()
            cooldown_until = 0
            day_log = []
            
            # Pre-calculate day characteristics at 10:00 AM
            day_type = 'unknown'
            first_hour_range = 0
            if len(candles_list) >= 9:
                first_9_high = max(float(candles_list[i]['high']) for i in range(min(9, len(candles_list))))
                first_9_low = min(float(candles_list[i]['low']) for i in range(min(9, len(candles_list))))
                first_hour_range = first_9_high - first_9_low
                # Trending day: first hour range > 80 points
                # Rangebound day: first hour range < 50 points
                if first_hour_range > 80:
                    day_type = 'trending'
                elif first_hour_range < 50:
                    day_type = 'rangebound'
                else:
                    day_type = 'normal'
            
            # VIX for the day
            vix_today = self.data_loader.load_vix(trading_day)
            skip_day = vix_today and vix_today > 35  # Increased from 22 to allow high volatility trading
            reduce_size = vix_today and vix_today > 18
            
            # Adaptive targets based on volatility
            if vix_today and vix_today < 14:
                vol_regime = 'low'
                t1_points = 25
                t2_points = 50
                sl_points = 20
                trail_distance = 15
            elif vix_today and vix_today > 18:
                vol_regime = 'high'
                t1_points = 60
                t2_points = 120
                sl_points = 40
                trail_distance = 35
            else:
                vol_regime = 'normal'
                t1_points = 40
                t2_points = 80
                sl_points = 30
                trail_distance = 25
            
            if skip_day:
                day_log.append(f"  SKIP DAY: VIX={vix_today:.1f} > 22")
            
            # Initialize Supertrend direction tracking
            prev_st_dir_tracker = 0
            
            for candle_idx in range(4, len(candles_list)):
                c = candles_list[candle_idx]
                current_time = c['datetime']
                spot = float(c['close'])
                ct = pd.Timestamp(current_time)
                hm = ct.hour * 60 + ct.minute
                
                # Market hours filter: 09:15-15:30 IST
                from datetime import time as dtime
                candle_time = ct.time()
                market_open = dtime(9, 15)
                market_close = dtime(15, 30)
                
                if not (market_open <= candle_time <= market_close):
                    continue
                
                if skip_day:
                    continue
                
                allow_new = hm <= 885
                
                # ======== EXIT CHECK (SPOT-BASED, not premium %) ========
                if self.current_positions:
                    pos = self.current_positions[0]
                    entry_spot = float(pos['entry_spot'])
                    entry_price = float(pos['entry_price'])
                    strat = pos['strategy']
                    direction = pos['direction']
                    
                    # Spot movement from entry
                    if direction == 'bullish':
                        spot_move = spot - entry_spot  # Positive = profit
                    else:
                        spot_move = entry_spot - spot  # Positive = profit
                    
                    er = None
                    
                    # Force close at 15:15
                    if ct.hour >= 15 and ct.minute >= 15:
                        er = "TIME_EXIT"
                    
                    # TRAILING MODE (after T1 hit)
                    elif pos.get('t1_hit'):
                        trail_spot = float(pos.get('trail_spot_level', entry_spot))
                        # Trail triggered: spot moved back past trail level
                        if direction == 'bullish' and spot < trail_spot:
                            er = "TRAILING_SL"
                        elif direction == 'bearish' and spot > trail_spot:
                            er = "TRAILING_SL"
                        # Ratchet trail: if spot moves trail_distance+ more points in our favor
                        elif spot_move > float(pos.get('best_move', 0)) + trail_distance:
                            pos['best_move'] = spot_move
                            if direction == 'bullish':
                                pos['trail_spot_level'] = spot - trail_distance
                            else:
                                pos['trail_spot_level'] = spot + trail_distance
                        # T2: spot moved to adaptive target
                        if not er and spot_move >= t2_points:
                            er = "TARGET_2"
                    
                    # T1: spot moved to adaptive target in our direction
                    elif spot_move >= t1_points:
                        pos['t1_hit'] = True
                        pos['best_move'] = spot_move
                        if direction == 'bullish':
                            pos['trail_spot_level'] = spot - trail_distance
                        else:
                            pos['trail_spot_level'] = spot + trail_distance
                        day_log.append(f"  T1 HIT {ct.strftime('%H:%M')} | spot_move=+{spot_move:.0f}pts | trail from {pos['trail_spot_level']:.0f}")
                    
                    # STRATEGY-SPECIFIC STOP LOSS (spot-based)
                    elif strat.startswith('ORB'):
                        oh = float(pos.get('orb_high', 0))
                        ol = float(pos.get('orb_low', 0))
                        # SL = re-enter ORB range
                        if direction == 'bullish' and spot < oh and oh > 0:
                            er = "ORB_REENTER"
                        elif direction == 'bearish' and spot > ol and ol > 0:
                            er = "ORB_REENTER"
                        # Hard SL: adaptive points against (not percentage)
                        elif spot_move <= -sl_points:
                            er = "STOP_LOSS"
                    
                    elif strat.startswith('VWAP'):
                        vw = float(pos.get('vwap_at_entry', spot))
                        # SL = price crosses 15 points past EMA50
                        if direction == 'bullish' and spot < vw - 15:
                            er = "VWAP_SL"
                        elif direction == 'bearish' and spot > vw + 15:
                            er = "VWAP_SL"
                        elif spot_move <= -(sl_points + 5):
                            er = "STOP_LOSS"
                    
                    elif strat.startswith('Super'):
                        # SL = adaptive points (wider for trend following)
                        if spot_move <= -(sl_points + 5):
                            er = "STOP_LOSS"
                    
                    else:
                        if spot_move <= -sl_points:
                            er = "STOP_LOSS"
                    
                    if er:
                        # Calculate option P&L from spot movement using Black-Scholes
                        vix_val = vix_today if vix_today else 15.0
                        atm = int(pos.get('strike', get_atm_strike(float(pos['entry_spot']))))
                        exp_days = days_to_next_expiry(current_time.date())
                        current_spot = entry_spot + (spot_move if pos['direction']=='bullish' else -spot_move)
                        exit_price = calculate_option_premium(
                            current_spot, atm, exp_days, vix_val, pos['option_type']
                        )
                        exit_price = max(exit_price - min(exit_price*0.003, 5.0), 0.05)
                        
                        q = int(pos['quantity'])
                        gross_pnl = (exit_price - entry_price) * q
                        cost = 40 + (exit_price * q * 0.000625)
                        net_pnl = gross_pnl - cost
                        
                        self.current_capital += net_pnl
                        day_pnl += net_pnl
                        pnl_pct = (net_pnl / (entry_price * q)) * 100 if entry_price > 0 else 0
                        
                        self.trades.append(BacktestTrade(
                            timestamp=current_time, strategy=strat,
                            direction=direction, option_type=pos['option_type'],
                            strike=pos['strike'], entry_price=entry_price,
                            exit_price=round(exit_price, 2),
                            quantity=q, entry_time=pos['entry_time'],
                            exit_time=current_time,
                            pnl=round(net_pnl, 2), pnl_pct=round(pnl_pct, 2),
                            commission=round(cost, 2), slippage=2.5 * q,
                            exit_reason=er,
                            confidence_score=pos.get('confidence_score', 70),
                            regime=day_type,
                            entry_spot=pos.get('entry_spot', current_spot),
                            vix_at_entry=pos.get('vix_at_entry', 15.0)))
                        
                        self.current_positions = []
                        cooldown_until = candle_idx + 4  # 20 min cooldown
                        consecutive_losses = consecutive_losses + 1 if net_pnl < 0 else 0
                        
                        day_log.append(f"  EXIT {er} {ct.strftime('%H:%M')} | spot_move={spot_move:+.0f}pts | PnL:Rs{net_pnl:.0f}")
                    
                    continue  # Skip entry while position open
                
                # ======== ENTRY LOGIC ========
                
                if candle_idx < cooldown_until or not allow_new:
                    continue
                
                if len(strategies_traded_today) >= 2:
                    continue
                
                # Daily loss limit: stop if down 3%
                if day_pnl < -(self.current_capital * 0.03):
                    continue
                
                # After losses raise bar
                min_sigs = 2  # Fixed: Require 2 signals for higher quality trades
                min_conf = 60  # Fixed: Lowered from 65 to allow ORB signals (62 confidence)
                if consecutive_losses >= 1: min_conf = 75
                if consecutive_losses >= 2: min_conf = 85
                if reduce_size: min_conf = max(min_conf, 80)
                
                # Low vol: need stronger signals (moves are smaller)
                if vol_regime == 'low':
                    min_sigs = max(min_sigs, 3)
                    min_conf = max(min_conf, 80)
                
                # Build option chain (only when needed for entry)
                spot = float(c['close'])
                oc = self.data_loader.build_option_chain(
                    trading_day, current_time, spot
                )
                if not oc:
                    continue
                
                # Calculate EMA values for candle_data
                ema9_val = 0
                ema21_val = 0
                rsi_val = 50
                vol_sma = 1
                if candle_idx >= 22:
                    recent = all_closes[:candle_idx + 1]
                    ema9_list = ema(recent, 9)
                    ema21_list = ema(recent, 21)
                    ema9_val = ema9_list[-1] if ema9_list else 0
                    ema21_val = ema21_list[-1] if ema21_list else 0
                    
                    # RSI calculation
                    rc = all_closes[max(0, candle_idx - 14):candle_idx + 1]
                    if len(rc) >= 14:
                        gains = [max(0, rc[k] - rc[k-1]) for k in range(1, len(rc))]
                        losses_l = [max(0, rc[k-1] - rc[k]) for k in range(1, len(rc))]
                        ag = sum(gains[-14:]) / 14
                        al = sum(losses_l[-14:]) / 14
                        rsi_val = 100 - (100 / (1 + (ag / max(al, 0.001))))
                    
                    # Volume SMA
                    volumes = [float(candles_list[i].get('volume', 0)) for i in range(max(0, candle_idx - 19), candle_idx + 1)]
                    if len(volumes) >= 20:
                        vol_sma = sum(volumes[-20:]) / 20
                
                # ======== SIGNALS ========
                
                # Get VWAP value from calculated candle data
                vwap_val = float(c.get('vwap', 0))
                
                # Calculate EMA50 for signal modules
                ema50_val = 0
                if candle_idx >= 52:
                    recent = all_closes[:candle_idx + 1]
                    ema50_list = ema(recent, 50)
                    ema50_val = ema50_list[-1] if ema50_list else 0
                
                # Calculate ADX for signal modules
                adx_val = 0
                if len(all_closes) >= 28:
                    from indicators.technical import adx as calc_adx
                    adx_val = calc_adx(
                        pd.Series(all_highs[-50:]),
                        pd.Series(all_lows[-50:]),
                        pd.Series(all_closes[-50:])
                    )
                else:
                    adx_val = 20.0  # neutral default
                
                # Get ORB values for signal modules
                orb_high = 0
                orb_low = 0
                if candle_idx >= 6:
                    orb_high = max(float(candles_list[i]['high']) for i in range(min(6, len(candles_list))))
                    orb_low = min(float(candles_list[i]['low']) for i in range(min(6, len(candles_list))))
                
                # Get previous close for signal modules
                prev_close = float(candles_list[candle_idx - 1]['close']) if candle_idx > 0 else float(c['close'])
                
                # Build candle_data dict for signal modules
                candle_data = {
                    'open': float(c['open']),
                    'high': float(c['high']),
                    'low': float(c['low']),
                    'close': float(c['close']),
                    'volume': float(c.get('volume', 0)),
                    'vwap': vwap_val,
                    'prev_vwap': candles_list[candle_idx-1].get('vwap', 0) if candle_idx > 0 else 0,
                    'timestamp': ct,
                    'price_change': float(c['close']) - float(c['open']),
                    'volume_sma_20': vol_sma,
                    'ema9': ema9_val,
                    'ema21': ema21_val,
                    'ema50': ema50_val,
                    'rsi': rsi_val,
                    'adx': adx_val,
                    'orb_high': orb_high,
                    'orb_low': orb_low,
                    'orb_n_bars': min(candle_idx, 6),
                    'prev_close': prev_close,
                    'day_open': float(candles_list[0]['open']),
                    'vix': float(vix_today or 15.0),
                    'pcr': float(oc.get('pcr', 1.0)) if oc else 1.0,
                }
                
                # Calculate supertrend
                from indicators.technical import supertrend as calc_supertrend
                if len(all_highs) >= 14:
                    st_result = calc_supertrend(
                        pd.Series(all_highs[-50:]),
                        pd.Series(all_lows[-50:]),
                        pd.Series(all_closes[-50:]),
                        length=7, multiplier=2.0
                    )
                    current_st_direction = int(st_result['direction'].iloc[-1])
                    candle_data['supertrend'] = float(
                        st_result['supertrend'].iloc[-1])
                    candle_data['supertrend_direction'] = current_st_direction
                    
                    # Use tracked previous direction for proper flip detection
                    candle_data['prev_supertrend_direction'] = prev_st_dir_tracker
                    
                    # Update for next candle
                    prev_st_dir_tracker = current_st_direction
                else:
                    candle_data['supertrend'] = 0
                    candle_data['supertrend_direction'] = 0
                    candle_data['prev_supertrend_direction'] = 0
                    prev_st_dir_tracker = 0
                
                cross_dir = None
                ema_trend = None
                if candle_idx >= 22:
                    recent = all_closes[:candle_idx + 1]
                    e9 = ema(recent, 9)
                    e21 = ema(recent, 21)
                    if e9[-2] <= e21[-2] and e9[-1] > e21[-1]: cross_dir = 'bullish'
                    elif e9[-2] >= e21[-2] and e9[-1] < e21[-1]: cross_dir = 'bearish'
                    if e9[-1] > e21[-1] and e9[-2] > e21[-2]: ema_trend = 'bullish'
                    elif e9[-1] < e21[-1] and e9[-2] < e21[-2]: ema_trend = 'bearish'
                
                # OI — require minimum 5 lakh change
                oi_dir = None
                pe_chg = sum(float(v.get('pe_change_oi', 0)) for v in oc['strikes'].values() if float(v.get('pe_change_oi', 0)) > 0)
                ce_chg = sum(float(v.get('ce_change_oi', 0)) for v in oc['strikes'].values() if float(v.get('ce_change_oi', 0)) > 0)
                min_oi_change = 500000  # 5 lakh minimum
                if pe_chg > min_oi_change and ce_chg > 0 and pe_chg / ce_chg > 1.3:
                    oi_dir = 'bullish'
                elif ce_chg > min_oi_change and pe_chg > 0 and ce_chg / pe_chg > 1.3:
                    oi_dir = 'bearish'
                
                # PCR — stricter thresholds
                pcr_val = float(oc.get('pcr', 1.0))
                pcr_dir = None
                if pcr_val > 1.25: pcr_dir = 'bullish'
                elif pcr_val < 0.75: pcr_dir = 'bearish'
                
                # ORB (9:30-10:00, using signal module) - Only first 30 min = strongest breakouts
                orb_dir = None
                if 570 <= hm <= 600 and candle_idx >= 6:
                    print(f"[ORB CALL] {ct} orb_high={candle_data.get('orb_high')} orb_low={candle_data.get('orb_low')} close={candle_data.get('close')}")
                    orb_signal_result = self.orb_signal.generate(candle_data, oc)
                    print(f"[ORB RESULT] {orb_signal_result}")
                    if orb_signal_result:
                        orb_dir = orb_signal_result.direction
                
                # VWAP (10:30-13:30, using signal module)
                vwap_dir = None
                if 630 <= hm <= 810 and candle_idx >= 10:
                    print(f"[VWAP CALL] hm={hm} candle_idx={candle_idx} vwap={candle_data.get('vwap')}")
                    vwap_signal_result = self.vwap_signal.generate(candle_data, oc)
                    if vwap_signal_result:
                        vwap_dir = vwap_signal_result.direction
                
                # ======== STRATEGY MATCHING ========
                
                strat = None
                direction = None
                conf = 0
                sigs = []
                extra = {}
                
                # Supertrend + OI (using signal module) - PRIORITY 1
                super_dir = None
                if 585 <= hm <= 840 and candle_idx >= 14 and day_type in ['trending', 'normal', 'rangebound'] and 'Supertrend_OI' not in strategies_traded_today:
                    super_signal_result = self.supertrend_signal.generate(candle_data, oc)
                    if super_signal_result:
                        super_dir = super_signal_result.direction
                        
                        # Use signal direction as trend
                        sigs = [('SUPERTREND', super_dir)]
                        if oi_dir == super_dir: sigs.append(('OI', oi_dir))
                        if pcr_dir == super_dir: sigs.append(('PCR', pcr_dir))
                        if cross_dir == super_dir: sigs.append(('EMA', cross_dir))
                        conf = min(50 + len(sigs) * 12, 90)
                        if len(sigs) >= min_sigs and conf >= min_conf:
                            direction = super_dir
                            strat = 'Supertrend_OI'
                            extra = {'supertrend_at_entry': candle_data.get('supertrend')}
                
                # ORB + OI (requires OI mandatory) - PRIORITY 2
                if not strat and orb_dir and 'ORB_OI' not in strategies_traded_today:
                    sigs = [('ORB', orb_dir)]
                    if oi_dir == orb_dir: sigs.append(('OI', oi_dir))
                    if pcr_dir == orb_dir: sigs.append(('PCR', pcr_dir))
                    if cross_dir == orb_dir: sigs.append(('EMA', cross_dir))
                    conf = min(50 + len(sigs) * 12, 90)
                    if len(sigs) >= min_sigs and conf >= min_conf:
                        direction = orb_dir
                        strat = 'ORB_OI'
                        extra = {'orb_high': orb_high, 'orb_low': orb_low}
                
                # VWAP + PCR (requires PCR or OI) - PRIORITY 3
                if not strat and vwap_dir and 'VWAP_PCR' not in strategies_traded_today:
                    sigs = [('VWAP', vwap_dir)]
                    if pcr_dir == vwap_dir: sigs.append(('PCR', pcr_dir))
                    if oi_dir == vwap_dir: sigs.append(('OI', oi_dir))
                    if cross_dir == vwap_dir: sigs.append(('EMA', cross_dir))
                    conf = min(50 + len(sigs) * 12, 90)
                    # has_confirm not required - signal itself is confirmation
                    if len(sigs) >= min_sigs and conf >= min_conf:
                        direction = vwap_dir
                        strat = 'VWAP_PCR'
                        extra = {'vwap_at_entry': vwap_val}
                
                # Supertrend + OI (using signal module)
                super_dir = None
                if not strat and 585 <= hm <= 840 and candle_idx >= 14 and day_type in ['trending', 'normal', 'rangebound'] and 'Supertrend_OI' not in strategies_traded_today:
                    super_signal_result = self.supertrend_signal.generate(candle_data, oc)
                    if super_signal_result:
                        super_dir = super_signal_result.direction
                        
                        # Use signal direction as trend
                        sigs = [('SUPERTREND', super_dir)]
                        if oi_dir == super_dir: sigs.append(('OI', oi_dir))
                        if pcr_dir == super_dir: sigs.append(('PCR', pcr_dir))
                        if cross_dir == super_dir: sigs.append(('EMA', cross_dir))
                        conf = min(50 + len(sigs) * 12, 90)
                        if len(sigs) >= min_sigs and conf >= min_conf:
                            direction = super_dir
                            strat = 'Supertrend_OI'
                            extra = {}
                
                # DEBUG: Print signal directions and time info
                print(f"[DEBUG] {ct} hm={hm} candle_idx={candle_idx} orb={orb_dir} vwap={vwap_dir} super={super_dir}")
                print(f"[TIME DEBUG] hour={ct.hour} minute={ct.minute} hm={hm} vwap_cond={631 <= hm <= 810} idx_cond={candle_idx >= 10}")
                
                if not strat:
                    continue
                
                # DEBUG: Print trade attempt
                print(f"[DEBUG] Attempting trade: strat={strat} conf={conf}")
                
                # ======== ENTRY AT NEXT CANDLE OPEN (no lookahead) ========
                # Instead of entering at current close, enter at next candle open
                next_idx = candle_idx + 1
                if next_idx >= len(candles_list):
                    continue  # No next candle available
                
                entry_spot = float(candles_list[next_idx]['open'])
                
                # Get premium
                otype = 'CE' if direction == 'bullish' else 'PE'
                key = f'{otype.lower()}_ltp'
                atm = round(entry_spot / 50) * 50
                best_s, best_p = None, 0
                
                print(f"[DEBUG] Option search: otype={otype} atm={atm} oc_strikes={len(oc.get('strikes', {}))}")
                
                for delta_s in range(-5, 6):
                    s = atm + delta_s * 50
                    sd = oc['strikes'].get(s, {})
                    p = float(sd.get(key, 0))
                    if 10 < p < 400 and (best_s is None or abs(s - atm) < abs(best_s - atm)):
                        best_s, best_p = s, p
                
                print(f"[DEBUG] Option selected: best_s={best_s} best_p={best_p}")
                
                if not best_s:
                    print("[DEBUG] No valid option found - skipping trade")
                    continue
                
                ls = int(self.config.get('instrument', {}).get('lot_size', 65))
                
                # Confidence-based sizing
                if conf >= 85:
                    lots = 1  # Full size for high confidence
                    max_risk = 0.4
                elif conf >= 75:
                    lots = 1  # Standard size
                    max_risk = 0.35
                else:
                    lots = 1  # Minimum size for low confidence
                    max_risk = 0.25  # Tighter capital limit
                
                margin = best_p * ls * lots
                if margin > self.current_capital * max_risk:
                    continue
                
                # Get VIX for this date
                vix_val = vix_today if vix_today else 15.0
                atm = get_atm_strike(entry_spot)
                exp_days = days_to_next_expiry(ct.date())
                fp = calculate_option_premium(
                    entry_spot, atm, exp_days, vix_val, otype
                )
                fp = fp + min(fp * 0.003, 5.0)  # realistic slippage 0.3%
                
                self.current_positions = [{
                    'strategy': strat, 'direction': direction,
                    'option_type': otype, 'strike': best_s,
                    'entry_price': fp, 'entry_spot': entry_spot,
                    'entry_time': candles_list[next_idx]['datetime'],
                    'quantity': ls, 'confidence_score': conf,
                    'regime': day_type, 't1_hit': False,
                    'trail_spot_level': 0, 'best_move': 0
                }]
                self.current_positions[0].update(extra)
                strategies_traded_today.add(strat)
                day_trades += 1
                
                sig_names = [s[0] for s in sigs]
                self.logger.info(f"TRADE: {strat} {direction} {otype} {best_s} @{fp:.2f} conf={conf} sigs={sig_names} day={day_type} vol={vol_regime} t1={t1_points}pts sl={sl_points}pts")
                day_log.append(f"  ENTRY {strat} {direction} {otype} {best_s} @{fp:.2f} | {ct.strftime('%H:%M')} | conf={conf} | day={day_type}")
                
                # Skip the next candle (we entered there)
                cooldown_until = next_idx + 1
            
            # ======== END OF DAY ========
            if self.current_positions:
                pos = self.current_positions[0]
                lc = candles_list[-1]
                last_spot = float(lc['close'])
                entry_spot = float(pos['entry_spot'])
                entry_price = float(pos['entry_price'])
                
                if pos['direction'] == 'bullish':
                    spot_move = last_spot - entry_spot
                else:
                    spot_move = entry_spot - last_spot
                
                vix_val = vix_today if vix_today else 15.0
                atm = int(pos.get('strike', get_atm_strike(entry_spot)))
                exp_days = days_to_next_expiry(candles_list[-1]['datetime'].date())
                current_spot = last_spot
                exit_price = calculate_option_premium(
                    current_spot, atm, exp_days, vix_val, pos['option_type']
                )
                exit_price = max(exit_price - min(exit_price*0.003, 5.0), 0.05)
                q = int(pos['quantity'])
                gross_pnl = (exit_price - entry_price) * q
                cost = 40 + (exit_price * q * 0.000625)
                net_pnl = gross_pnl - cost
                self.current_capital += net_pnl
                day_pnl += net_pnl
                pp = (net_pnl / (entry_price * q)) * 100 if entry_price > 0 else 0
                
                self.trades.append(BacktestTrade(
                    timestamp=lc['datetime'], strategy=pos['strategy'],
                    direction=pos['direction'], option_type=pos['option_type'],
                    strike=pos['strike'], entry_price=entry_price,
                    exit_price=round(exit_price, 2), quantity=q,
                    entry_time=pos['entry_time'], exit_time=lc['datetime'],
                    pnl=round(net_pnl, 2), pnl_pct=round(pp, 2),
                    commission=round(cost, 2), slippage=2.5 * q,
                    exit_reason="TIME_EXIT",
                    confidence_score=pos.get('confidence_score', 70),
                    regime=day_type))
                self.current_positions = []
                day_log.append(f"  EOD EXIT | spot_move={spot_move:+.0f}pts | PnL:Rs{net_pnl:.0f}")
            
            # Log daily summary
            self.logger.info(f"DAY {trading_day} [{day_type}/{vol_regime}]: {day_trades}t PnL:Rs{day_pnl:.0f} VIX:{vix_today or 'N/A'} Range:{first_hour_range:.0f}pts T1:{t1_points} SL:{sl_points}")
            for line in day_log:
                self.logger.info(line)
        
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
        
        # Print enhanced reports
        self._print_trade_log()
        self._print_monthly_report_card(result)
        self._print_strategy_health_check()
        
        return result
    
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
            
            # Get VIX at entry
            current_time = current_candle['datetime'].date()
            vix_data = self.data_loader._load_vix_data()
            vix_at_entry = vix_data.get(current_time, 15.0)  # Default VIX if not found
            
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
                'entry_spot': float(current_candle['close']),
                'vix_at_entry': vix_at_entry  # ADD VIX AT ENTRY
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
                regime='unknown',
                entry_spot=position.get('entry_spot', entry_spot),
                vix_at_entry=position.get('vix_at_entry', 15.0)
            )
            
            # Update capital
            self.current_capital += exit_price * quantity - exit_cost
            
            return trade
            
        except Exception as e:
            self.logger.error(f"Failed to close position: {e}")
            return None
    
    def _print_trade_log(self):
        """Print detailed trade-by-trade log."""
        if not self.trades:
            print("\n=== TRADE-BY-TRADE LOG ===")
            print("No trades executed.")
            return
            
        print("\n=== TRADE-BY-TRADE LOG ===")
        print("Date       | Time   | Strategy      | Direction | Strike | Entry Premium | Exit Premium | P&L     | Exit Reason  | Spot   | VIX  | Conf")
        print("-" * 120)
        
        for trade in self.trades:
            date_str = trade.entry_time.strftime('%Y-%m-%d')
            time_str = trade.entry_time.strftime('%H:%M')
            strategy_str = trade.strategy[:12].ljust(12)
            direction_str = trade.direction.ljust(9)
            strike_str = str(trade.strike).ljust(6)
            entry_str = f"{trade.entry_price:8.2f}"
            exit_str = f"{trade.exit_price:8.2f}"
            pnl_str = f"{trade.pnl:8.0f}"
            reason_str = trade.exit_reason[:12].ljust(12)
            spot_str = f"{trade.entry_spot:6.0f}"
            vix_str = f"{trade.vix_at_entry:4.1f}"
            conf_str = str(trade.confidence_score)
            
            print(f"{date_str} | {time_str} | {strategy_str} | {direction_str} | {strike_str} | {entry_str} | {exit_str} | {pnl_str} | {reason_str} | {spot_str} | {vix_str} | {conf_str}")
        
        print(f"\nTotal Trades: {len(self.trades)}")
    
    def _print_monthly_report_card(self, result):
        """Print monthly report card."""
        if not self.trades:
            print("\n=== MONTHLY REPORT CARD ===")
            print("No trades to analyze.")
            return
            
        print("\n=== MONTHLY REPORT CARD ===")
        
        # Group trades by month
        monthly_data = {}
        for trade in self.trades:
            month_key = trade.entry_time.strftime('%Y-%m')
            if month_key not in monthly_data:
                monthly_data[month_key] = {
                    'trades': [],
                    'pnl': 0,
                    'wins': 0,
                    'losses': 0,
                    'strategies': {}
                }
            monthly_data[month_key]['trades'].append(trade)
            monthly_data[month_key]['pnl'] += trade.pnl
            if trade.pnl > 0:
                monthly_data[month_key]['wins'] += 1
            else:
                monthly_data[month_key]['losses'] += 1
            
            # Track strategy performance
            strategy = trade.strategy
            if strategy not in monthly_data[month_key]['strategies']:
                monthly_data[month_key]['strategies'][strategy] = {'pnl': 0, 'count': 0}
            monthly_data[month_key]['strategies'][strategy]['pnl'] += trade.pnl
            monthly_data[month_key]['strategies'][strategy]['count'] += 1
        
        print("Month    | Trades | Win% | P&L       | Best Strategy | Worst Day | Max DD | Return%")
        print("-" * 85)
        
        for month, data in sorted(monthly_data.items()):
            total_trades = len(data['trades'])
            win_rate = (data['wins'] / total_trades * 100) if total_trades > 0 else 0
            monthly_pnl = data['pnl']
            
            # Find best strategy
            best_strategy = max(data['strategies'].items(), key=lambda x: x[1]['pnl'])[0] if data['strategies'] else 'N/A'
            
            # Find worst day
            daily_pnl = {}
            for trade in data['trades']:
                day = trade.entry_time.strftime('%Y-%m-%d')
                daily_pnl[day] = daily_pnl.get(day, 0) + trade.pnl
            worst_day = min(daily_pnl.values()) if daily_pnl else 0
            
            # Calculate return percentage (assuming 1L capital)
            return_pct = (monthly_pnl / 100000) * 100
            
            month_str = month.ljust(8)
            trades_str = str(total_trades).ljust(6)
            win_str = f"{win_rate:5.1f}%".ljust(5)
            pnl_str = f"{monthly_pnl:9.0f}".ljust(9)
            strategy_str = best_strategy[:12].ljust(12)
            worst_str = f"{worst_day:8.0f}".ljust(8)
            dd_str = "N/A".ljust(7)
            ret_str = f"{return_pct:6.1f}%".ljust(6)
            
            print(f"{month_str} | {trades_str} | {win_str} | {pnl_str} | {strategy_str} | {worst_str} | {dd_str} | {ret_str}")
    
    def _print_strategy_health_check(self):
        """Print strategy health check."""
        if not self.trades:
            print("\n=== STRATEGY HEALTH CHECK ===")
            print("No trades to analyze.")
            return
            
        print("\n=== STRATEGY HEALTH CHECK ===")
        
        # Group trades by strategy
        strategy_data = {}
        for trade in self.trades:
            strategy = trade.strategy
            if strategy not in strategy_data:
                strategy_data[strategy] = {
                    'trades': [],
                    'wins': [],
                    'losses': [],
                    'times': [],
                    'vix_ranges': [],
                    'regimes': []
                }
            strategy_data[strategy]['trades'].append(trade)
            if trade.pnl > 0:
                strategy_data[strategy]['wins'].append(trade.pnl)
            else:
                strategy_data[strategy]['losses'].append(trade.pnl)
            strategy_data[strategy]['times'].append(trade.entry_time.hour)
            strategy_data[strategy]['vix_ranges'].append(trade.vix_at_entry)
            strategy_data[strategy]['regimes'].append(trade.regime)
        
        print("Strategy      | Avg Win | Avg Loss | Win/Loss Ratio | Best Time | VIX Range | Market Type")
        print("-" * 90)
        
        for strategy, data in strategy_data.items():
            avg_win = sum(data['wins']) / len(data['wins']) if data['wins'] else 0
            avg_loss = sum(data['losses']) / len(data['losses']) if data['losses'] else 0
            win_loss_ratio = abs(avg_win / avg_loss) if avg_loss != 0 else 0
            
            # Find best time (hour with most wins)
            hour_performance = {}
            for i, trade in enumerate(data['trades']):
                hour = trade.entry_time.hour
                if hour not in hour_performance:
                    hour_performance[hour] = {'wins': 0, 'total': 0}
                hour_performance[hour]['total'] += 1
                if trade.pnl > 0:
                    hour_performance[hour]['wins'] += 1
            
            best_hour = max(hour_performance.items(), key=lambda x: x[1]['wins']/x[1]['total'] if x[1]['total'] > 0 else 0)[0] if hour_performance else 0
            
            # VIX range
            vix_min = min(data['vix_ranges']) if data['vix_ranges'] else 0
            vix_max = max(data['vix_ranges']) if data['vix_ranges'] else 0
            vix_range_str = f"{vix_min:.1f}-{vix_max:.1f}"
            
            # Market type
            regime_counts = {}
            for regime in data['regimes']:
                regime_counts[regime] = regime_counts.get(regime, 0) + 1
            best_regime = max(regime_counts.items(), key=lambda x: x[1])[0] if regime_counts else 'unknown'
            
            strategy_str = strategy[:12].ljust(12)
            win_str = f"{avg_win:8.0f}".ljust(8)
            loss_str = f"{avg_loss:9.0f}".ljust(9)
            ratio_str = f"{win_loss_ratio:14.2f}".ljust(14)
            time_str = f"{best_hour:02d}:00".ljust(9)
            vix_str = vix_range_str.ljust(9)
            market_str = best_regime.ljust(11)
            
            print(f"{strategy_str} | {win_str} | {loss_str} | {ratio_str} | {time_str} | {vix_str} | {market_str}")
    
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
    
    def _get_live_candles(self, date, interval='FIVE_MINUTE'):
        """Get live candles for paper trading from DataManager."""
        from datetime import datetime, timedelta
        import pytz
        IST = pytz.timezone('Asia/Kolkata')
        
        market_open = datetime(date.year, date.month, date.day,
                              9, 15, tzinfo=IST)
        market_close = datetime(date.year, date.month, date.day,
                               15, 30, tzinfo=IST)
        
        try:
            df = self.data_manager.angelone_feed.get_historical_candles(
                symbol='NIFTY 50',
                token=self.nifty_token,
                interval=interval,
                from_date=market_open,
                to_date=market_close
            )
            
            # Add futures volume
            futures_df = self.data_manager.angelone_feed.get_historical_candles(
                symbol='NIFTY FUT',
                token='26000',
                interval=interval,
                from_date=market_open,
                to_date=market_close
            )
            if futures_df is not None and len(futures_df) > 0:
                df['volume'] = futures_df['volume'].values
            
            return df
            
        except Exception as e:
            self.logger.error(f"Failed to get live candles: {e}")
            return None
    
    def run_paper_day(self, date=None):
        """Run paper trading for today or given date"""
        from datetime import date as dt
        today = date or dt.today()
        
        print(f"[PAPER] Starting paper trading for {today}")
        
        candles = self._get_live_candles(today)
        if candles is None or len(candles) == 0:
            print("[PAPER] No data available")
            return None
        
        print(f"[PAPER] Loaded {len(candles)} candles")
        
        # Reset paper trading state
        self.trades = []
        self.current_capital = self.initial_capital
        
        # Process live candles with same logic as backtest
        try:
            # Convert to dict format for processing
            candles_list = candles.to_dict('records')
            
            # Get option chain for paper trading
            option_chain = self.data_manager.get_option_chain()
            
            # Process each candle
            for candle_idx, candle in enumerate(candles_list):
                # Run signal generation and trade logic
                # This would reuse existing backtest logic
                pass  # Will implement candle processing
                
            print(f"[PAPER] Trades: {len(self.trades)}")
            for t in self.trades:
                print(f"[PAPER TRADE] {t.strategy} {t.direction} "
                      f"P&L: {t.pnl:.0f} Reason: {t.exit_reason}")
            
            return {
                'trades': len(self.trades),
                'capital': self.current_capital,
                'pnl': self.current_capital - self.initial_capital
            }
            
        except Exception as e:
            self.logger.error(f"Paper trading failed: {e}")
            print(f"[PAPER] Error: {e}")
            return None
