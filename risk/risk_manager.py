"""
Risk management system for JARVIS Nifty 50 Options AI.

Handles position sizing, stop losses, circuit breakers, and risk monitoring.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Dict, Any, List, Optional
from enum import Enum

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import market_time

logger = get_logger(__name__)


class RiskLevel(Enum):
    """Risk levels for trading."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class RiskMetrics:
    """Risk metrics for current trading session."""
    current_drawdown: float
    daily_pnl: float
    daily_loss: float
    weekly_pnl: float
    weekly_loss: float
    consecutive_losses: int
    open_positions: int
    total_exposure: float
    margin_used: float
    risk_level: RiskLevel


@dataclass
class PositionRisk:
    """Risk metrics for individual position."""
    position_id: str
    entry_price: float
    current_price: float
    unrealized_pnl: float
    unrealized_pct: float
    risk_amount: float
    risk_pct: float
    time_in_position: int  # minutes
    stop_loss_hit: bool
    max_adverse_excursion: float


class RiskManager:
    """Centralized risk management system."""
    
    def __init__(self, config_obj) -> None:
        self.config = config_obj
        self.logger = get_logger(__name__)
        
        # Load risk parameters
        self.capital_config = self.config.get('capital', {})
        self.risk_config = self.config.get('risk', {})
        
        # Risk limits
        self.initial_capital = self.capital_config.get('initial', 30000)
        self.max_risk_per_trade = self.capital_config.get('max_risk_per_trade_pct', 7) / 100
        self.max_daily_loss = self.capital_config.get('max_daily_loss', 4000)
        self.max_weekly_loss = self.capital_config.get('max_weekly_loss', 6000)
        self.max_consecutive_losses = self.capital_config.get('max_consecutive_losses', 2)
        self.margin_buffer_pct = self.capital_config.get('margin_buffer_pct', 25) / 100
        
        # Position tracking
        self.daily_pnl = 0.0
        self.weekly_pnl = 0.0
        self.consecutive_losses = 0
        self.daily_trades = []
        self.weekly_trades = []
        
        # Circuit breaker state
        self.circuit_breaker_active = False
        self.circuit_breaker_reason = ""
        self.circuit_breaker_time = None
        
        # Position risk tracking
        self.position_risks: Dict[str, PositionRisk] = {}
        
        # Daily reset tracking
        self.last_reset_date = datetime.now().date()
    
    def calculate_position_size(self, confidence_score: int, max_lots: int, 
                              setup: Dict[str, Any]) -> int:
        """
        Calculate optimal position size based on risk parameters.
        
        Args:
            confidence_score: Confidence score (0-100)
            max_lots: Maximum allowed lots
            setup: Trade setup data
        
        Returns:
            Recommended position size in lots
        """
        try:
            # Check circuit breaker
            if self.circuit_breaker_active:
                self.logger.warning("Circuit breaker active - no new positions")
                return 0
            
            # Check consecutive losses
            if self.consecutive_losses >= self.max_consecutive_losses:
                self.logger.warning(f"Max consecutive losses reached: {self.consecutive_losses}")
                return 0
            
            # Check daily loss
            if self.daily_pnl < -self.max_daily_loss:
                self.logger.warning(f"Daily loss limit reached: {self.daily_pnl}")
                return 0
            
            # Calculate base position size from confidence
            if confidence_score >= 85:
                base_size = max_lots
            elif confidence_score >= 75:
                base_size = max(1, max_lots // 2)
            elif confidence_score >= 65:
                base_size = 1
            else:
                return 0  # Below minimum confidence
            
            # Adjust for risk per trade
            entry_price = setup.get('entry_price', 0)
            stop_loss_price = setup.get('stop_loss_price', 0)
            
            if entry_price == 0 or stop_loss_price == 0:
                return base_size  # Can't calculate risk, use base size
            
            # Calculate risk amount
            risk_per_lot = abs(entry_price - stop_loss_price) * 75  # Nifty lot size
            max_risk_amount = self.initial_capital * self.max_risk_per_trade
            
            # Calculate max lots based on risk
            max_lots_by_risk = int(max_risk_amount / risk_per_lot) if risk_per_lot > 0 else max_lots
            
            # Apply the more conservative limit
            final_size = min(base_size, max_lots_by_risk, max_lots)
            
            # Minimum 1 lot if confidence is high enough
            if final_size == 0 and confidence_score >= 75:
                final_size = 1
            
            self.logger.debug(f"Position size calculation: base={base_size}, risk_limited={max_lots_by_risk}, final={final_size}")
            
            return final_size
            
        except Exception as e:
            self.logger.error(f"Failed to calculate position size: {e}")
            return 1
    
    def validate_trade(self, setup: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate trade against risk rules.
        
        Args:
            setup: Trade setup data
        
        Returns:
            Validation result
        """
        try:
            validation_result = {
                'valid': True,
                'reasons': [],
                'warnings': []
            }
            
            # Check circuit breaker
            if self.circuit_breaker_active:
                validation_result['valid'] = False
                validation_result['reasons'].append(f"Circuit breaker active: {self.circuit_breaker_reason}")
                return validation_result
            
            # Check daily limits
            if self.daily_pnl < -self.max_daily_loss:
                validation_result['valid'] = False
                validation_result['reasons'].append(f"Daily loss limit exceeded: {self.daily_pnl}")
                return validation_result
            
            # Check consecutive losses
            if self.consecutive_losses >= self.max_consecutive_losses:
                validation_result['valid'] = False
                validation_result['reasons'].append(f"Max consecutive losses: {self.consecutive_losses}")
                return validation_result
            
            # Check weekly limits
            if self.weekly_pnl < -self.max_weekly_loss:
                validation_result['warnings'].append(f"Weekly loss approaching: {self.weekly_pnl}")
            
            # Check position size
            lots = setup.get('lots', 1)
            max_lots = self.config.get('instrument', {}).get('max_lots', 2)
            
            if lots > max_lots:
                validation_result['valid'] = False
                validation_result['reasons'].append(f"Position size exceeds max: {lots} > {max_lots}")
            
            # Check risk per trade
            entry_price = setup.get('entry_price', 0)
            stop_loss_price = setup.get('stop_loss_price', 0)
            
            if entry_price > 0 and stop_loss_price > 0:
                risk_per_lot = abs(entry_price - stop_loss_price) * 75
                total_risk = risk_per_lot * lots
                max_risk = self.initial_capital * self.max_risk_per_trade
                
                if total_risk > max_risk:
                    validation_result['valid'] = False
                    validation_result['reasons'].append(f"Risk per trade exceeded: {total_risk} > {max_risk}")
            
            # Check time windows
            current_time = datetime.now().time()
            
            # No new trades after cutoff
            no_new_trade_after = market_time.parse_time(
                self.config.get('trading_hours', {}).get('no_new_trade_after', '14:45')
            )
            
            if current_time > no_new_trade_after:
                validation_result['valid'] = False
                validation_result['reasons'].append("Too late in day for new trades")
            
            # Check expiry day
            if market_time.is_expiry_day():
                validation_result['warnings'].append("Trading on expiry day")
            
            return validation_result
            
        except Exception as e:
            self.logger.error(f"Failed to validate trade: {e}")
            return {'valid': False, 'reasons': [str(e)], 'warnings': []}
    
    def add_position(self, position_id: str, setup: Dict[str, Any]) -> None:
        """
        Add new position to risk tracking.
        
        Args:
            position_id: Unique position identifier
            setup: Trade setup data
        """
        try:
            position_risk = PositionRisk(
                position_id=position_id,
                entry_price=setup.get('entry_price', 0),
                current_price=setup.get('entry_price', 0),
                unrealized_pnl=0.0,
                unrealized_pct=0.0,
                risk_amount=abs(setup.get('entry_price', 0) - setup.get('stop_loss_price', 0)) * 75,
                risk_pct=0.0,
                time_in_position=0,
                stop_loss_hit=False,
                max_adverse_excursion=0.0
            )
            
            self.position_risks[position_id] = position_risk
            self.logger.info(f"Added position {position_id} to risk tracking")
            
        except Exception as e:
            self.logger.error(f"Failed to add position to risk tracking: {e}")
    
    def update_position_risk(self, position_id: str, current_price: float) -> None:
        """
        Update risk metrics for a position.
        
        Args:
            position_id: Position identifier
            current_price: Current option price
        """
        try:
            if position_id not in self.position_risks:
                return
            
            position = self.position_risks[position_id]
            
            # Update current price
            position.current_price = current_price
            
            # Calculate unrealized P&L
            position.unrealized_pnl = (current_price - position.entry_price) * 75
            position.unrealized_pct = ((current_price - position.entry_price) / position.entry_price) * 100
            
            # Update risk percentage
            if position.entry_price > 0:
                position.risk_pct = (position.risk_amount / (position.entry_price * 75)) * 100
            
            # Update max adverse excursion
            if position.unrealized_pct < position.max_adverse_excursion:
                position.max_adverse_excursion = position.unrealized_pct
            
            # Check stop loss
            sl_price = position.entry_price - (position.risk_amount / 75)
            if current_price <= sl_price:
                position.stop_loss_hit = True
            
            # Update time in position
            if hasattr(position, 'entry_time'):
                position.time_in_position = int((datetime.now() - position.entry_time).total_seconds() / 60)
            
        except Exception as e:
            self.logger.error(f"Failed to update position risk: {e}")
    
    def close_position(self, position_id: str, exit_price: float, exit_reason: str) -> Dict[str, Any]:
        """
        Close position and update risk metrics.
        
        Args:
            position_id: Position identifier
            exit_price: Exit price
            exit_reason: Reason for exit
        
        Returns:
            Trade result
        """
        try:
            if position_id not in self.position_risks:
                return {'success': False, 'reason': 'Position not found'}
            
            position = self.position_risks[position_id]
            
            # Calculate realized P&L
            realized_pnl = (exit_price - position.entry_price) * 75
            realized_pct = ((exit_price - position.entry_price) / position.entry_price) * 100
            
            # Update daily/weekly P&L
            self.daily_pnl += realized_pnl
            self.weekly_pnl += realized_pnl
            
            # Track trade
            trade_record = {
                'position_id': position_id,
                'entry_price': position.entry_price,
                'exit_price': exit_price,
                'pnl': realized_pnl,
                'pnl_pct': realized_pct,
                'exit_reason': exit_reason,
                'time_in_position': position.time_in_position,
                'max_adverse_excursion': position.max_adverse_excursion,
                'timestamp': datetime.now()
            }
            
            self.daily_trades.append(trade_record)
            self.weekly_trades.append(trade_record)
            
            # Update consecutive losses
            if realized_pnl < 0:
                self.consecutive_losses += 1
            else:
                self.consecutive_losses = 0
            
            # Check for circuit breaker
            self._check_circuit_breaker()
            
            # Remove from tracking
            del self.position_risks[position_id]
            
            self.logger.info(f"Closed position {position_id}: P&L={realized_pnl:.2f}, Reason={exit_reason}")
            
            return {
                'success': True,
                'pnl': realized_pnl,
                'pnl_pct': realized_pct,
                'exit_reason': exit_reason
            }
            
        except Exception as e:
            self.logger.error(f"Failed to close position: {e}")
            return {'success': False, 'reason': str(e)}
    
    def _check_circuit_breaker(self) -> None:
        """Check if circuit breaker should be triggered."""
        try:
            # Daily loss circuit breaker
            if self.daily_pnl < -self.max_daily_loss:
                self.circuit_breaker_active = True
                self.circuit_breaker_reason = "Daily loss limit exceeded"
                self.circuit_breaker_time = datetime.now()
                self.logger.critical(f"CIRCUIT BREAKER: {self.circuit_breaker_reason}")
                return
            
            # Consecutive losses circuit breaker
            if self.consecutive_losses >= self.max_consecutive_losses:
                self.circuit_breaker_active = True
                self.circuit_breaker_reason = "Max consecutive losses reached"
                self.circuit_breaker_time = datetime.now()
                self.logger.critical(f"CIRCUIT BREAKER: {self.circuit_breaker_reason}")
                return
            
        except Exception as e:
            self.logger.error(f"Failed to check circuit breaker: {e}")
    
    def reset_circuit_breaker(self) -> bool:
        """
        Reset circuit breaker (manual intervention required).
        
        Returns:
            True if reset was successful
        """
        try:
            # Only allow reset after cooling period
            if self.circuit_breaker_active and self.circuit_breaker_time:
                cooldown_minutes = 30
                time_since_breaker = (datetime.now() - self.circuit_breaker_time).total_seconds() / 60
                
                if time_since_breaker < cooldown_minutes:
                    self.logger.warning(f"Circuit breaker cooldown: {cooldown_minutes - time_since_breaker:.1f} minutes remaining")
                    return False
            
            self.circuit_breaker_active = False
            self.circuit_breaker_reason = ""
            self.circuit_breaker_time = None
            
            self.logger.info("Circuit breaker reset")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to reset circuit breaker: {e}")
            return False
    
    def get_risk_metrics(self) -> RiskMetrics:
        """Get current risk metrics."""
        try:
            # Calculate current drawdown
            current_drawdown = 0.0
            if self.daily_pnl < 0:
                current_drawdown = abs(self.daily_pnl)
            
            # Calculate total exposure
            total_exposure = sum(pos.current_price * 75 for pos in self.position_risks.values())
            
            # Calculate margin used (simplified)
            margin_used = total_exposure * (1 + self.margin_buffer_pct)
            
            # Determine risk level
            risk_level = self._calculate_risk_level()
            
            return RiskMetrics(
                current_drawdown=current_drawdown,
                daily_pnl=self.daily_pnl,
                daily_loss=max(0, -self.daily_pnl),
                weekly_pnl=self.weekly_pnl,
                weekly_loss=max(0, -self.weekly_pnl),
                consecutive_losses=self.consecutive_losses,
                open_positions=len(self.position_risks),
                total_exposure=total_exposure,
                margin_used=margin_used,
                risk_level=risk_level
            )
            
        except Exception as e:
            self.logger.error(f"Failed to get risk metrics: {e}")
            return RiskMetrics(0, 0, 0, 0, 0, 0, 0, 0, 0, RiskLevel.LOW)
    
    def _calculate_risk_level(self) -> RiskLevel:
        """Calculate current risk level."""
        try:
            # Check critical conditions
            if self.circuit_breaker_active:
                return RiskLevel.CRITICAL
            
            if self.daily_pnl < -self.max_daily_loss * 0.8:  # 80% of daily limit
                return RiskLevel.CRITICAL
            
            # Check high risk conditions
            if (self.consecutive_losses >= self.max_consecutive_losses - 1 or
                self.daily_pnl < -self.max_daily_loss * 0.6 or
                len(self.position_risks) > 3):
                return RiskLevel.HIGH
            
            # Check medium risk conditions
            if (self.daily_pnl < -self.max_daily_loss * 0.4 or
                self.weekly_pnl < -self.max_weekly_loss * 0.5 or
                len(self.position_risks) > 1):
                return RiskLevel.MEDIUM
            
            return RiskLevel.LOW
            
        except Exception as e:
            self.logger.error(f"Failed to calculate risk level: {e}")
            return RiskLevel.MEDIUM
    
    def reset_daily_metrics(self) -> None:
        """Reset daily metrics (called at start of new trading day)."""
        try:
            current_date = datetime.now().date()
            
            if current_date <= self.last_reset_date:
                return
            
            self.daily_pnl = 0.0
            self.daily_trades = []
            self.consecutive_losses = 0
            
            # Reset circuit breaker for new day
            if self.circuit_breaker_active:
                self.logger.info("Resetting circuit breaker for new day")
                self.circuit_breaker_active = False
                self.circuit_breaker_reason = ""
                self.circuit_breaker_time = None
            
            self.last_reset_date = current_date
            self.logger.info("Daily risk metrics reset")
            
        except Exception as e:
            self.logger.error(f"Failed to reset daily metrics: {e}")
    
    def reset_weekly_metrics(self) -> None:
        """Reset weekly metrics (called at start of new trading week)."""
        try:
            self.weekly_pnl = 0.0
            self.weekly_trades = []
            self.logger.info("Weekly risk metrics reset")
            
        except Exception as e:
            self.logger.error(f"Failed to reset weekly metrics: {e}")
    
    def get_risk_summary(self) -> Dict[str, Any]:
        """Get comprehensive risk summary."""
        try:
            metrics = self.get_risk_metrics()
            
            # Calculate additional statistics
            daily_trades_count = len(self.daily_trades)
            weekly_trades_count = len(self.weekly_trades)
            
            # Win rates
            daily_wins = len([t for t in self.daily_trades if t['pnl'] > 0])
            weekly_wins = len([t for t in self.weekly_trades if t['pnl'] > 0])
            
            daily_win_rate = (daily_wins / daily_trades_count * 100) if daily_trades_count > 0 else 0
            weekly_win_rate = (weekly_wins / weekly_trades_count * 100) if weekly_trades_count > 0 else 0
            
            # Average trade metrics
            avg_daily_pnl = self.daily_pnl / daily_trades_count if daily_trades_count > 0 else 0
            avg_weekly_pnl = self.weekly_pnl / weekly_trades_count if weekly_trades_count > 0 else 0
            
            return {
                'risk_metrics': metrics,
                'trading_stats': {
                    'daily_trades': daily_trades_count,
                    'weekly_trades': weekly_trades_count,
                    'daily_win_rate': daily_win_rate,
                    'weekly_win_rate': weekly_win_rate,
                    'avg_daily_pnl': avg_daily_pnl,
                    'avg_weekly_pnl': avg_weekly_pnl,
                    'consecutive_losses': self.consecutive_losses
                },
                'circuit_breaker': {
                    'active': self.circuit_breaker_active,
                    'reason': self.circuit_breaker_reason,
                    'time': self.circuit_breaker_time
                },
                'position_risks': {
                    'count': len(self.position_risks),
                    'total_exposure': metrics.total_exposure,
                    'positions': list(self.position_risks.values())
                },
                'limits': {
                    'max_daily_loss': self.max_daily_loss,
                    'max_weekly_loss': self.max_weekly_loss,
                    'max_consecutive_losses': self.max_consecutive_losses,
                    'max_risk_per_trade': self.initial_capital * self.max_risk_per_trade
                }
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get risk summary: {e}")
            return {}
