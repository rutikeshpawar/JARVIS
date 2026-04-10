"""
Paper trading engine for JARVIS Nifty 50 Options AI.

Simulates live trading without real capital deployment.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
import pandas as pd

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import market_time
from risk.risk_manager import RiskManager

logger = get_logger(__name__)


@dataclass
class PaperTrade:
    """Paper trade record."""
    trade_id: str
    timestamp: datetime
    strategy: str
    direction: str
    option_type: str
    strike: int
    entry_price: float
    quantity: int
    confidence_score: int
    signals_used: List[str]
    regime: str
    status: str  # "OPEN", "CLOSED", "PARTIALLY_CLOSED"
    entry_time: datetime
    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None
    pnl: float = 0.0
    pnl_pct: float = 0.0
    commissions: float = 0.0
    max_unrealized: float = 0.0
    min_unrealized: float = 0.0


@dataclass
class PaperPortfolio:
    """Paper trading portfolio state."""
    cash: float
    initial_cash: float
    total_pnl: float
    open_positions_value: float
    total_value: float
    daily_pnl: float
    max_drawdown: float
    current_drawdown: float
    peak_value: float
    trades_count: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    avg_trade: float
    sharpe_ratio: float
    equity_curve: List[Dict[str, Any]] = field(default_factory=list)


class PaperTradingEngine:
    """Paper trading engine for strategy testing."""
    
    def __init__(self, config_obj, data_manager, risk_manager: RiskManager) -> None:
        self.config = config_obj
        self.data_manager = data_manager
        self.risk_manager = risk_manager
        self.logger = get_logger(__name__)
        
        # Portfolio state
        initial_capital = self.config.get('capital', {}).get('initial', 30000)
        self.portfolio = PaperPortfolio(
            cash=initial_capital,
            initial_cash=initial_capital,
            total_pnl=0.0,
            open_positions_value=0.0,
            total_value=initial_capital,
            daily_pnl=0.0,
            max_drawdown=0.0,
            current_drawdown=0.0,
            peak_value=initial_capital,
            trades_count=0,
            winning_trades=0,
            losing_trades=0,
            win_rate=0.0,
            avg_trade=0.0,
            sharpe_ratio=0.0
        )
        
        # Active trades
        self.active_trades: Dict[str, PaperTrade] = {}
        self.trade_history: List[PaperTrade] = []
        
        # State tracking
        self.is_running = False
        self.start_time: Optional[datetime] = None
        self.last_update_time: Optional[datetime] = None
        self.daily_reset_date = datetime.now().date()
        
        # Performance tracking
        self.daily_returns: List[float] = []
        self.trade_signals: List[Dict[str, Any]] = []
        
        # Configuration
        self.update_interval = self.config.get('paper_trading', {}).get('update_interval_seconds', 30)
        self.save_interval = self.config.get('paper_trading', {}).get('save_interval_minutes', 5)
        self.max_positions = self.config.get('paper_trading', {}).get('max_positions', 3)
        
        # Cost simulation
        self.costs = self.config.get('costs', {})
        self.brokerage_per_order = self.costs.get('brokerage_per_order', 20)
        self.stt_sell_pct = self.costs.get('stt_sell_pct', 0.0625) / 100
        self.exchange_charges_pct = self.costs.get('exchange_charges_pct', 0.053) / 100
        self.gst_pct = self.costs.get('gst_pct', 18) / 100
        self.stamp_duty_buy_pct = self.costs.get('stamp_duty_buy_pct', 0.003) / 100
    
    def start_paper_trading(self) -> bool:
        """Start paper trading session."""
        try:
            if self.is_running:
                self.logger.warning("Paper trading already running")
                return False
            
            # Reset daily state if new day
            self._check_daily_reset()
            
            self.is_running = True
            self.start_time = datetime.now()
            self.last_update_time = datetime.now()
            
            self.logger.info(f"Paper trading started at {self.start_time}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start paper trading: {e}")
            return False
    
    def stop_paper_trading(self) -> bool:
        """Stop paper trading session."""
        try:
            if not self.is_running:
                self.logger.warning("Paper trading not running")
                return False
            
            self.is_running = False
            
            # Close all open positions
            self._close_all_positions("session_end")
            
            # Save final state
            self._save_state()
            
            self.logger.info(f"Paper trading stopped. Final P&L: {self.portfolio.total_pnl:.2f}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to stop paper trading: {e}")
            return False
    
    def update_market_data(self) -> None:
        """Update market data and check positions."""
        try:
            if not self.is_running:
                return
            
            current_time = datetime.now()
            
            # Check if enough time has passed for update
            if self.last_update_time:
                time_since_update = (current_time - self.last_update_time).total_seconds()
                if time_since_update < self.update_interval:
                    return
            
            self.last_update_time = current_time
            
            # Get current market data
            market_data = self._get_current_market_data()
            if not market_data:
                return
            
            # Update active positions
            self._update_positions(market_data)
            
            # Check for new trade opportunities
            self._check_trade_opportunities(market_data)
            
            # Update portfolio metrics
            self._update_portfolio_metrics()
            
            # Check for circuit breakers
            self._check_circuit_breakers()
            
            # Save state periodically
            self._check_save_state()
            
        except Exception as e:
            self.logger.error(f"Failed to update market data: {e}")
    
    def _get_current_market_data(self) -> Optional[Dict[str, Any]]:
        """Get current market data."""
        try:
            # Get spot price
            spot = self.data_manager.get_nifty_spot()
            if spot == 0:
                return None
            
            # Get option chain
            option_chain = self.data_manager.get_option_chain()
            if not option_chain:
                return None
            
            # Get candles with indicators
            candles = self.data_manager.get_candles('FIVE_MINUTE', 20)
            if candles.empty:
                return None
            
            # Get other data
            vix = self.data_manager.get_india_vix()
            pcr = self.data_manager.get_pcr()
            
            # Get regime
            regime = self._get_current_regime()
            
            # Get sentiment
            sentiment = self.data_manager.get_sentiment()
            
            return {
                'spot': spot,
                'option_chain': option_chain,
                'candles': candles,
                'vix': vix,
                'pcr': pcr,
                'regime': regime,
                'sentiment': sentiment,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get market data: {e}")
            return None
    
    def _get_current_regime(self) -> str:
        """Get current market regime."""
        try:
            # This would use the regime detector
            # For now, return a simple regime based on VIX
            vix = self.data_manager.get_india_vix()
            
            if vix > 25:
                return 'crisis'
            elif vix > 20:
                return 'momentum_down'
            elif vix < 12:
                return 'low_vol_squeeze'
            else:
                return 'mean_reversion'
                
        except Exception as e:
            self.logger.error(f"Failed to get regime: {e}")
            return 'unknown'
    
    def _update_positions(self, market_data: Dict[str, Any]) -> None:
        """Update active positions with current market data."""
        try:
            option_chain = market_data['option_chain']
            trades_to_close = []
            
            for trade_id, trade in self.active_trades.items():
                # Get current option price
                strikes_data = option_chain.get('strikes', {})
                if trade.strike not in strikes_data or trade.option_type not in strikes_data[trade.strike]:
                    continue
                
                option_data = strikes_data[trade.strike][trade.option_type]
                current_price = option_data.get('ltp', 0)
                
                if current_price == 0:
                    continue
                
                # Calculate unrealized P&L
                unrealized_pnl = self._calculate_unrealized_pnl(trade, current_price)
                unrealized_pct = ((current_price - trade.entry_price) / trade.entry_price) * 100
                if trade.direction == 'bearish':
                    unrealized_pct = -unrealized_pct
                
                # Update max/min unrealized
                trade.max_unrealized = max(trade.max_unrealized, unrealized_pnl)
                trade.min_unrealized = min(trade.min_unrealized, unrealized_pnl)
                
                # Check exit conditions
                exit_reason = self._check_exit_conditions(trade, market_data, current_price)
                
                if exit_reason:
                    self._close_trade(trade_id, current_price, exit_reason)
                    trades_to_close.append(trade_id)
            
            # Remove closed trades from active list
            for trade_id in trades_to_close:
                del self.active_trades[trade_id]
            
        except Exception as e:
            self.logger.error(f"Failed to update positions: {e}")
    
    def _calculate_unrealized_pnl(self, trade: PaperTrade, current_price: float) -> float:
        """Calculate unrealized P&L for a trade."""
        try:
            if trade.direction == 'bullish':
                return (current_price - trade.entry_price) * trade.quantity
            else:
                return (trade.entry_price - current_price) * trade.quantity
                
        except Exception as e:
            self.logger.error(f"Failed to calculate unrealized P&L: {e}")
            return 0.0
    
    def _check_exit_conditions(self, trade: PaperTrade, market_data: Dict[str, Any], 
                             current_price: float) -> Optional[str]:
        """Check if trade should be closed."""
        try:
            # Get strategy-specific exit conditions
            strategy_name = trade.strategy.lower()
            
            # Calculate unrealized P&L percentage
            unrealized_pct = ((current_price - trade.entry_price) / trade.entry_price) * 100
            if trade.direction == 'bearish':
                unrealized_pct = -unrealized_pct
            
            # Check stop loss (would be calculated from strategy)
            stop_loss_pct = 25  # Default 25% SL
            if unrealized_pct <= -stop_loss_pct:
                return 'stop_loss'
            
            # Check targets (would be calculated from strategy)
            target_pct = 60  # Default 60% target
            if unrealized_pct >= target_pct:
                return 'target_hit'
            
            # Check time exit
            current_time = datetime.now().time()
            force_close_time = market_time.parse_time('15:15')
            if current_time >= force_close_time:
                return 'time_exit'
            
            # Check circuit breaker
            if self.risk_manager.circuit_breaker_active:
                return 'circuit_breaker'
            
            # Strategy-specific exits
            if strategy_name == 'orb_oi':
                return self._check_orb_exit(trade, market_data, current_price)
            elif strategy_name == 'vwap_pcr':
                return self._check_vwap_exit(trade, market_data, current_price)
            elif strategy_name == 'supertrend_oi':
                return self._check_supertrend_exit(trade, market_data, current_price)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check exit conditions: {e}")
            return None
    
    def _check_orb_exit(self, trade: PaperTrade, market_data: Dict[str, Any], 
                       current_price: float) -> Optional[str]:
        """Check ORB strategy specific exit conditions."""
        try:
            # ORB exit: price re-enters OR range
            # This would need the original OR range data
            # For now, implement a simplified version
            
            # If price has moved significantly against position, close
            unrealized_pct = ((current_price - trade.entry_price) / trade.entry_price) * 100
            if trade.direction == 'bearish':
                unrealized_pct = -unrealized_pct
            
            if unrealized_pct < -15:  # 15% adverse move
                return 'orb_re_entry'
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check ORB exit: {e}")
            return None
    
    def _check_vwap_exit(self, trade: PaperTrade, market_data: Dict[str, Any], 
                        current_price: float) -> Optional[str]:
        """Check VWAP strategy specific exit conditions."""
        try:
            # VWAP exit: candle close below/above VWAP
            candles = market_data.get('candles')
            if candles is None or len(candles) < 2:
                return None
            
            latest_candle = candles.iloc[-1]
            vwap = latest_candle.get('vwap', 0)
            
            if vwap == 0:
                return None
            
            if trade.direction == 'bullish' and latest_candle['close'] < vwap:
                return 'vwap_cross'
            elif trade.direction == 'bearish' and latest_candle['close'] > vwap:
                return 'vwap_cross'
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check VWAP exit: {e}")
            return None
    
    def _check_supertrend_exit(self, trade: PaperTrade, market_data: Dict[str, Any], 
                             current_price: float) -> Optional[str]:
        """Check Supertrend strategy specific exit conditions."""
        try:
            # Supertrend exit: Supertrend flips opposite direction
            candles = market_data.get('candles')
            if candles is None or len(candles) < 2:
                return None
            
            latest_candle = candles.iloc[-1]
            supertrend_direction = latest_candle.get('supertrend_direction', 0)
            
            if trade.direction == 'bullish' and supertrend_direction == -1:
                return 'supertrend_flip'
            elif trade.direction == 'bearish' and supertrend_direction == 1:
                return 'supertrend_flip'
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check Supertrend exit: {e}")
            return None
    
    def _close_trade(self, trade_id: str, exit_price: float, exit_reason: str) -> None:
        """Close a paper trade."""
        try:
            if trade_id not in self.active_trades:
                return
            
            trade = self.active_trades[trade_id]
            
            # Calculate realized P&L
            realized_pnl = self._calculate_realized_pnl(trade, exit_price)
            realized_pct = ((exit_price - trade.entry_price) / trade.entry_price) * 100
            if trade.direction == 'bearish':
                realized_pct = -realized_pct
            
            # Calculate commissions
            commissions = self._calculate_trade_commissions(trade.entry_price, exit_price, trade.quantity)
            
            # Update trade
            trade.exit_time = datetime.now()
            trade.exit_price = exit_price
            trade.exit_reason = exit_reason
            trade.pnl = realized_pnl - commissions
            trade.pnl_pct = realized_pct
            trade.commissions = commissions
            trade.status = 'CLOSED'
            
            # Update portfolio
            self.portfolio.total_pnl += trade.pnl
            self.portfolio.cash += exit_price * trade.quantity - commissions
            
            # Update statistics
            self.portfolio.trades_count += 1
            if trade.pnl > 0:
                self.portfolio.winning_trades += 1
            else:
                self.portfolio.losing_trades += 1
            
            # Move to history
            self.trade_history.append(trade)
            
            self.logger.info(f"Paper trade closed: {trade_id} P&L={trade.pnl:.2f} Reason={exit_reason}")
            
        except Exception as e:
            self.logger.error(f"Failed to close trade: {e}")
    
    def _calculate_realized_pnl(self, trade: PaperTrade, exit_price: float) -> float:
        """Calculate realized P&L for closed trade."""
        try:
            if trade.direction == 'bullish':
                return (exit_price - trade.entry_price) * trade.quantity
            else:
                return (trade.entry_price - exit_price) * trade.quantity
                
        except Exception as e:
            self.logger.error(f"Failed to calculate realized P&L: {e}")
            return 0.0
    
    def _calculate_trade_commissions(self, entry_price: float, exit_price: float, quantity: int) -> float:
        """Calculate total commissions for a trade."""
        try:
            # Entry commissions
            entry_value = entry_price * quantity
            entry_brokerage = self.brokerage_per_order
            entry_exchange = entry_value * self.exchange_charges_pct
            entry_gst = (entry_brokerage + entry_exchange) * self.gst_pct
            entry_stamp = entry_value * self.stamp_duty_buy_pct
            entry_total = entry_brokerage + entry_exchange + entry_gst + entry_stamp
            
            # Exit commissions
            exit_value = exit_price * quantity
            exit_brokerage = self.brokerage_per_order
            exit_exchange = exit_value * self.exchange_charges_pct
            exit_gst = (exit_brokerage + exit_exchange) * self.gst_pct
            exit_stt = exit_value * self.stt_sell_pct
            exit_total = exit_brokerage + exit_exchange + exit_gst + exit_stt
            
            return entry_total + exit_total
            
        except Exception as e:
            self.logger.error(f"Failed to calculate commissions: {e}")
            return 0.0
    
    def _check_trade_opportunities(self, market_data: Dict[str, Any]) -> None:
        """Check for new trade opportunities."""
        try:
            # Check if we can take new positions
            if len(self.active_trades) >= self.max_positions:
                return
            
            # Generate signals (simplified for paper trading)
            signals = self._generate_paper_signals(market_data)
            
            # Generate setups
            setups = self._generate_paper_setups(signals, market_data)
            
            # Execute valid trades
            for setup in setups:
                if self._should_take_paper_trade(setup):
                    self._execute_paper_trade(setup, market_data)
            
        except Exception as e:
            self.logger.error(f"Failed to check trade opportunities: {e}")
    
    def _generate_paper_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate trading signals for paper trading."""
        try:
            # This would use the actual signal generators
            # For now, implement simplified signal generation
            signals = {}
            
            # Generate ORB signal
            if self._is_orb_window(market_data['timestamp']):
                direction = 'bullish' if market_data['spot'] > 20000 else 'bearish'
                signals['orb_breakout'] = {
                    'direction': direction,
                    'strength': 75,
                    'metadata': {}
                }
            
            # Generate OI signal
            pcr = market_data.get('pcr', 1.0)
            if pcr > 1.2:
                signals['oi_direction_confirm'] = {
                    'direction': 'bullish',
                    'strength': 70,
                    'metadata': {'pe_ce_ratio': pcr}
                }
            elif pcr < 0.8:
                signals['oi_direction_confirm'] = {
                    'direction': 'bearish',
                    'strength': 70,
                    'metadata': {'pe_ce_ratio': pcr}
                }
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Failed to generate signals: {e}")
            return {}
    
    def _is_orb_window(self, timestamp: datetime) -> bool:
        """Check if current time is in ORB window."""
        try:
            current_time = timestamp.time()
            orb_start = market_time.parse_time('09:20')
            orb_end = market_time.parse_time('10:30')
            
            return orb_start <= current_time <= orb_end
            
        except Exception as e:
            self.logger.error(f"Failed to check ORB window: {e}")
            return False
    
    def _generate_paper_setups(self, signals: Dict[str, Any], market_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate trade setups for paper trading."""
        try:
            setups = []
            
            # ORB + OI setup
            if 'orb_breakout' in signals and 'oi_direction_confirm' in signals:
                orb_signal = signals['orb_breakout']
                oi_signal = signals['oi_direction_confirm']
                
                if orb_signal['direction'] == oi_signal['direction']:
                    setup = {
                        'strategy': 'ORB_OI',
                        'direction': orb_signal['direction'],
                        'confidence_score': int((orb_signal['strength'] + oi_signal['strength']) / 2),
                        'signals_used': ['orb_breakout', 'oi_direction_confirm'],
                        'timestamp': market_data['timestamp']
                    }
                    setups.append(setup)
            
            return setups
            
        except Exception as e:
            self.logger.error(f"Failed to generate setups: {e}")
            return []
    
    def _should_take_paper_trade(self, setup: Dict[str, Any]) -> bool:
        """Check if paper trade should be taken."""
        try:
            # Check confidence score
            if setup['confidence_score'] < 65:
                return False
            
            # Check risk manager validation
            trade_params = {
                'entry_price': 100,  # Would be calculated from setup
                'stop_loss_price': 75,
                'lots': 1
            }
            
            validation = self.risk_manager.validate_trade(trade_params)
            if not validation['valid']:
                return False
            
            # Check available capital
            if self.portfolio.cash < 5000:  # Minimum capital
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to evaluate paper trade: {e}")
            return False
    
    def _execute_paper_trade(self, setup: Dict[str, Any], market_data: Dict[str, Any]) -> None:
        """Execute a paper trade."""
        try:
            # Generate trade ID
            trade_id = f"paper_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            # Select strike and option type
            spot = market_data['spot']
            option_type = 'CE' if setup['direction'] == 'bullish' else 'PE'
            strike = self._select_strike(setup['direction'], market_data['option_chain'], spot)
            
            # Get option price
            option_chain = market_data['option_chain']['strikes']
            if strike not in option_chain or option_type not in option_chain[strike]:
                return
            
            entry_price = option_chain[strike][option_type]['ltp']
            
            # Calculate position size
            lots = 1  # Simplified
            quantity = lots * 75  # Nifty lot size
            
            # Calculate entry cost
            entry_cost = self._calculate_trade_commissions(entry_price, entry_price, quantity)
            
            # Create trade
            trade = PaperTrade(
                trade_id=trade_id,
                timestamp=setup['timestamp'],
                strategy=setup['strategy'],
                direction=setup['direction'],
                option_type=option_type,
                strike=strike,
                entry_price=entry_price,
                quantity=quantity,
                confidence_score=setup['confidence_score'],
                signals_used=setup['signals_used'],
                regime=market_data.get('regime', 'unknown'),
                status='OPEN',
                entry_time=setup['timestamp'],
                commissions=entry_cost
            )
            
            # Add to active trades
            self.active_trades[trade_id] = trade
            
            # Update portfolio
            total_cost = entry_price * quantity + entry_cost
            self.portfolio.cash -= total_cost
            
            self.logger.info(f"Paper trade executed: {trade_id} {setup['strategy']} {setup['direction']} {strike} @ {entry_price}")
            
        except Exception as e:
            self.logger.error(f"Failed to execute paper trade: {e}")
    
    def _select_strike(self, direction: str, option_chain: Dict[str, Any], spot: float) -> int:
        """Select strike price for paper trade."""
        try:
            strikes = list(option_chain['strikes'].keys())
            strikes.sort()
            
            if direction == 'bullish':
                # For CE, select ATM or 1 strike ITM
                atm_strikes = [s for s in strikes if s <= spot]
                if atm_strikes:
                    return max(atm_strikes)
            else:
                # For PE, select ATM or 1 strike ITM
                atm_strikes = [s for s in strikes if s >= spot]
                if atm_strikes:
                    return min(atm_strikes)
            
            # Fallback to nearest strike
            return min(strikes, key=lambda s: abs(s - spot))
            
        except Exception as e:
            self.logger.error(f"Failed to select strike: {e}")
            return int(spot / 50) * 50
    
    def _update_portfolio_metrics(self) -> None:
        """Update portfolio performance metrics."""
        try:
            # Calculate open positions value
            open_positions_value = 0.0
            for trade in self.active_trades.values():
                # This would use current option prices
                # For now, use entry price as placeholder
                open_positions_value += trade.entry_price * trade.quantity
            
            self.portfolio.open_positions_value = open_positions_value
            self.portfolio.total_value = self.portfolio.cash + open_positions_value
            
            # Update drawdown
            if self.portfolio.total_value > self.portfolio.peak_value:
                self.portfolio.peak_value = self.portfolio.total_value
                self.portfolio.current_drawdown = 0.0
            else:
                self.portfolio.current_drawdown = (self.portfolio.peak_value - self.portfolio.total_value) / self.portfolio.peak_value
                self.portfolio.max_drawdown = max(self.portfolio.max_drawdown, self.portfolio.current_drawdown)
            
            # Update statistics
            if self.portfolio.trades_count > 0:
                self.portfolio.win_rate = (self.portfolio.winning_trades / self.portfolio.trades_count) * 100
                self.portfolio.avg_trade = self.portfolio.total_pnl / self.portfolio.trades_count
            
            # Add to equity curve
            self.portfolio.equity_curve.append({
                'timestamp': datetime.now(),
                'total_value': self.portfolio.total_value,
                'cash': self.portfolio.cash,
                'open_positions': open_positions_value,
                'drawdown': self.portfolio.current_drawdown
            })
            
        except Exception as e:
            self.logger.error(f"Failed to update portfolio metrics: {e}")
    
    def _check_circuit_breakers(self) -> None:
        """Check and handle circuit breakers."""
        try:
            # Check daily loss limit
            daily_loss = max(0, -self.portfolio.daily_pnl)
            max_daily_loss = self.config.get('capital', {}).get('max_daily_loss', 4000)
            
            if daily_loss >= max_daily_loss:
                self.logger.critical(f"Daily loss limit reached: {daily_loss}")
                self._close_all_positions("circuit_breaker")
                return
            
            # Check consecutive losses
            consecutive_losses = self.risk_manager.consecutive_losses
            max_consecutive = self.config.get('capital', {}).get('max_consecutive_losses', 2)
            
            if consecutive_losses >= max_consecutive:
                self.logger.critical(f"Max consecutive losses: {consecutive_losses}")
                self._close_all_positions("circuit_breaker")
                return
            
        except Exception as e:
            self.logger.error(f"Failed to check circuit breakers: {e}")
    
    def _close_all_positions(self, reason: str) -> None:
        """Close all active positions."""
        try:
            market_data = self._get_current_market_data()
            if not market_data:
                return
            
            option_chain = market_data['option_chain']['strikes']
            
            for trade_id, trade in list(self.active_trades.items()):
                # Get current price
                if trade.strike in option_chain and trade.option_type in option_chain[trade.strike]:
                    current_price = option_chain[trade.strike][trade.option_type]['ltp']
                    self._close_trade(trade_id, current_price, reason)
            
            self.active_trades.clear()
            
        except Exception as e:
            self.logger.error(f"Failed to close all positions: {e}")
    
    def _check_daily_reset(self) -> None:
        """Check if daily reset is needed."""
        try:
            current_date = datetime.now().date()
            
            if current_date > self.daily_reset_date:
                self._reset_daily_metrics()
                self.daily_reset_date = current_date
                
        except Exception as e:
            self.logger.error(f"Failed to check daily reset: {e}")
    
    def _reset_daily_metrics(self) -> None:
        """Reset daily metrics."""
        try:
            self.portfolio.daily_pnl = 0.0
            
            # Reset risk manager daily metrics
            self.risk_manager.reset_daily_metrics()
            
            self.logger.info("Daily metrics reset")
            
        except Exception as e:
            self.logger.error(f"Failed to reset daily metrics: {e}")
    
    def _check_save_state(self) -> None:
        """Check if state should be saved."""
        try:
            if not self.last_update_time:
                return
            
            minutes_since_save = (datetime.now() - self.last_update_time).total_seconds() / 60
            
            if minutes_since_save >= self.save_interval:
                self._save_state()
            
        except Exception as e:
            self.logger.error(f"Failed to check save state: {e}")
    
    def _save_state(self) -> None:
        """Save paper trading state to file."""
        try:
            state = {
                'portfolio': {
                    'cash': self.portfolio.cash,
                    'total_pnl': self.portfolio.total_pnl,
                    'trades_count': self.portfolio.trades_count,
                    'winning_trades': self.portfolio.winning_trades,
                    'losing_trades': self.portfolio.losing_trades,
                    'max_drawdown': self.portfolio.max_drawdown,
                    'peak_value': self.portfolio.peak_value
                },
                'active_trades': {
                    trade_id: {
                        'strategy': trade.strategy,
                        'direction': trade.direction,
                        'option_type': trade.option_type,
                        'strike': trade.strike,
                        'entry_price': trade.entry_price,
                        'quantity': trade.quantity,
                        'entry_time': trade.entry_time.isoformat(),
                        'confidence_score': trade.confidence_score
                    }
                    for trade_id, trade in self.active_trades.items()
                },
                'last_save': datetime.now().isoformat()
            }
            
            # Save to file
            output_dir = self.config.get('output', {}).get('decisions', 'output/decisions')
            filename = f"{output_dir}/paper_trading_state.json"
            
            with open(filename, 'w') as f:
                json.dump(state, f, indent=2, default=str)
            
            self.logger.debug(f"Paper trading state saved to {filename}")
            
        except Exception as e:
            self.logger.error(f"Failed to save state: {e}")
    
    def get_paper_trading_summary(self) -> Dict[str, Any]:
        """Get comprehensive paper trading summary."""
        try:
            return {
                'is_running': self.is_running,
                'start_time': self.start_time,
                'portfolio': {
                    'cash': self.portfolio.cash,
                    'total_value': self.portfolio.total_value,
                    'total_pnl': self.portfolio.total_pnl,
                    'pnl_pct': (self.portfolio.total_pnl / self.portfolio.initial_cash) * 100,
                    'open_positions': len(self.active_trades),
                    'open_positions_value': self.portfolio.open_positions_value,
                    'max_drawdown_pct': self.portfolio.max_drawdown * 100,
                    'current_drawdown_pct': self.portfolio.current_drawdown * 100
                },
                'performance': {
                    'total_trades': self.portfolio.trades_count,
                    'winning_trades': self.portfolio.winning_trades,
                    'losing_trades': self.portfolio.losing_trades,
                    'win_rate': self.portfolio.win_rate,
                    'avg_trade': self.portfolio.avg_trade,
                    'sharpe_ratio': self.portfolio.sharpe_ratio
                },
                'active_trades': [
                    {
                        'trade_id': trade.trade_id,
                        'strategy': trade.strategy,
                        'direction': trade.direction,
                        'option_type': trade.option_type,
                        'strike': trade.strike,
                        'entry_price': trade.entry_price,
                        'quantity': trade.quantity,
                        'confidence_score': trade.confidence_score,
                        'entry_time': trade.entry_time,
                        'max_unrealized': trade.max_unrealized,
                        'min_unrealized': trade.min_unrealized
                    }
                    for trade in self.active_trades.values()
                ]
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get paper trading summary: {e}")
            return {}
