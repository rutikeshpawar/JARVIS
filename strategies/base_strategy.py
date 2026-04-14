"""
Base strategy classes for JARVIS Nifty 50 Options AI.

All strategies inherit from BaseStrategy for consistency.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, time
from typing import Optional, Dict, Any, List
from abc import ABC, abstractmethod

from utils.logger import get_logger
from utils.time_utils import market_time

logger = get_logger(__name__)


@dataclass
class TradeSetup:
    """Trade setup data structure."""
    strategy_name: str
    direction: str              # "bullish" or "bearish"
    option_type: str            # "CE" or "PE"
    strike: int                 # Selected strike price
    entry_price: float          # Expected entry price
    stop_loss_price: float      # Strategy-based SL
    targets: List[float]        # [T1, T2, T3, T4]
    partial_exits: List[float]  # [40%, 40%, 20%]
    confidence_score: int       # 0-100
    regime: str                 # Current market regime
    lots: int                   # Position size
    signals_used: List[str]     # Which signals triggered this
    metadata: Dict[str, Any]    # Full context for logging
    
    def __post_init__(self) -> None:
        """Validate trade setup data."""
        if self.direction not in ["bullish", "bearish"]:
            raise ValueError("Direction must be 'bullish' or 'bearish'")
        
        if self.option_type not in ["CE", "PE"]:
            raise ValueError("Option type must be 'CE' or 'PE'")
        
        if not (0 <= self.confidence_score <= 100):
            raise ValueError("Confidence score must be between 0 and 100")
        
        if self.lots <= 0:
            raise ValueError("Lots must be positive")
        
        if self.metadata is None:
            self.metadata = {}


class BaseStrategy(ABC):
    """Base class for all trading strategies."""
    
    def __init__(self, config: Dict[str, Any], data_manager) -> None:
        self.config = config
        self.data_manager = data_manager
        self.logger = get_logger(self.__class__.__name__)
        
        # Load strategy parameters
        self.strategy_params = self._load_strategy_params()
        
        # Strategy state
        self.last_setup_time: Optional[datetime] = None
        self.active_setups: List[TradeSetup] = []
    
    def _load_strategy_params(self) -> Dict[str, Any]:
        """Load parameters for this strategy from config."""
        strategies_config = self.config.get('strategies.strategies', {})
        
        # Find this strategy's configuration
        strategy_name = self.__class__.__name__.lower().replace('strategy', '').replace('oi', '_oi')
        
        for name, config in strategies_config.items():
            if strategy_name in name.lower():
                return config
        
        return {}
    
    @abstractmethod
    def generate_setup(self, signals: Dict[str, Any], candle_data: Dict[str, Any], 
                      option_chain: Dict[str, Any]) -> Optional[TradeSetup]:
        """
        Generate trade setup from signals and market data.
        
        Args:
            signals: Dictionary of all active signals
            candle_data: Current candle data with indicators
            option_chain: Current option chain data
        
        Returns:
            TradeSetup or None if no setup
        """
        pass
    
    def is_active(self, current_time: datetime) -> bool:
        """
        Check if strategy is active in current time window.
        
        Args:
            current_time: Current timestamp
        
        Returns:
            True if strategy is active
        """
        try:
            # Check if strategy is enabled
            if not self.strategy_params.get('active', False):
                return False
            
            # Check time window
            time_window = self.strategy_params.get('time_window', [])
            if len(time_window) != 2:
                return True  # No time restriction
            
            window_start = market_time.parse_time(time_window[0])
            window_end = market_time.parse_time(time_window[1])
            
            current_time_only = current_time.time()
            
            return window_start <= current_time_only <= window_end
            
        except Exception as e:
            self.logger.error(f"Failed to check strategy activity: {e}")
            return False
    
    def select_strike(self, direction: str, option_chain: Dict[str, Any], spot: float) -> int:
        """
        Select optimal strike price for the trade.
        
        Args:
            direction: Trade direction ("bullish" or "bearish")
            option_chain: Option chain data
            spot: Current spot price
        
        Returns:
            Selected strike price
        """
        try:
            # Get strike selection preferences from config
            instrument_config = self.config.get('settings.instrument', {})
            strike_selection = instrument_config.get('strike_selection', 'atm_or_1itm')
            
            strikes_data = option_chain.get('strikes', {})
            if not strikes_data:
                return int(round(spot / 50) * 50)  # Default to nearest 50
            
            # Calculate ATM strike
            atm_strike = min(strikes_data.keys(), key=lambda s: abs(s - spot))
            
            if strike_selection == 'atm':
                return atm_strike
            
            elif strike_selection == 'atm_or_1itm':
                if direction == 'bullish':
                    # For CE (bullish), ITM means strike < spot
                    itm_strikes = [s for s in strikes_data if s < spot]
                    if itm_strikes:
                        return max(itm_strikes)  # Highest ITM strike
                else:  # bearish
                    # For PE (bearish), ITM means strike > spot
                    itm_strikes = [s for s in strikes_data if s > spot]
                    if itm_strikes:
                        return min(itm_strikes)  # Lowest ITM strike
                
                return atm_strike  # Fallback to ATM
            
            else:
                return atm_strike  # Default to ATM
                
        except Exception as e:
            self.logger.error(f"Failed to select strike: {e}")
            return int(round(spot / 50) * 50)
    
    def calculate_stop_loss(self, setup: TradeSetup, candle_data: Dict[str, Any]) -> float:
        """
        Calculate stop loss price for the trade.
        
        Args:
            setup: Trade setup
            candle_data: Current candle data
        
        Returns:
            Stop loss price
        """
        try:
            stop_loss_config = self.strategy_params.get('stop_loss', {})
            sl_type = stop_loss_config.get('type', 'percentage')
            max_sl_pct = stop_loss_config.get('max_sl_pct', 25)
            
            if sl_type == 'strategy_based':
                return self._calculate_strategy_sl(setup, candle_data)
            else:
                # Percentage-based SL
                entry_price = setup.entry_price
                sl_amount = entry_price * (max_sl_pct / 100)
                
                if setup.direction == 'bullish':
                    return entry_price - sl_amount
                else:
                    return entry_price + sl_amount
                    
        except Exception as e:
            self.logger.error(f"Failed to calculate stop loss: {e}")
            return setup.entry_price * 0.9  # Default 10% SL
    
    @abstractmethod
    def _calculate_strategy_sl(self, setup: TradeSetup, candle_data: Dict[str, Any]) -> float:
        """Calculate strategy-specific stop loss."""
        pass
    
    def calculate_targets(self, entry_price: float, direction: str) -> List[float]:
        """
        Calculate target prices for the trade.
        
        Args:
            entry_price: Entry price
            direction: Trade direction
        
        Returns:
            List of target prices [T1, T2, T3, T4]
        """
        try:
            exit_config = self.strategy_params.get('exit', {})
            
            # Get target percentages
            t1_pct = exit_config.get('t1_profit_pct', 20)
            t2_pct = exit_config.get('t2_profit_pct', 40)
            t3_pct = exit_config.get('t3_profit_pct', 60)
            t4_pct = exit_config.get('t4_profit_pct', 80)
            
            # Calculate targets
            if direction == 'bullish':
                t1 = entry_price * (1 + t1_pct / 100)
                t2 = entry_price * (1 + t2_pct / 100)
                t3 = entry_price * (1 + t3_pct / 100)
                t4 = entry_price * (1 + t4_pct / 100)
            else:
                t1 = entry_price * (1 - t1_pct / 100)
                t2 = entry_price * (1 - t2_pct / 100)
                t3 = entry_price * (1 - t3_pct / 100)
                t4 = entry_price * (1 - t4_pct / 100)
            
            return [t1, t2, t3, t4]
            
        except Exception as e:
            self.logger.error(f"Failed to calculate targets: {e}")
            # Default targets
            if direction == 'bullish':
                return [entry_price * 1.2, entry_price * 1.4, entry_price * 1.6, entry_price * 1.8]
            else:
                return [entry_price * 0.8, entry_price * 0.6, entry_price * 0.4, entry_price * 0.2]
    
    def should_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> Optional[str]:
        """
        Check if position should be exited.
        
        Args:
            position: Current position data
            current_data: Current market data
        
        Returns:
            Exit reason or None if should hold
        """
        try:
            # Check various exit conditions in order of priority
            
            # 1. OI unwinding
            if self._check_oi_unwinding_exit(position, current_data):
                return "oi_unwind"
            
            # 2. Strategy stop loss
            if self._check_strategy_sl_exit(position, current_data):
                return "strategy_sl"
            
            # 3. Target levels
            if self._check_target_exit(position, current_data):
                return "target_hit"
            
            # 4. Time exit
            if self._check_time_exit(position, current_data):
                return "time_exit"
            
            # 5. Circuit breaker
            if self._check_circuit_breaker_exit(position, current_data):
                return "circuit_breaker"
            
            return None  # Hold position
            
        except Exception as e:
            self.logger.error(f"Failed to check exit conditions: {e}")
            return None
    
    def _check_oi_unwinding_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> bool:
        """Check for OI unwinding exit condition."""
        # This would be implemented based on strategy-specific OI logic
        return False
    
    def _check_strategy_sl_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> bool:
        """Check for strategy stop loss exit."""
        try:
            current_price = current_data.get('close', 0)
            sl_price = position.get('stop_loss_price', 0)
            
            if sl_price == 0:
                return False
            
            if position.get('direction') == 'bullish':
                return current_price <= sl_price
            else:
                return current_price >= sl_price
                
        except Exception as e:
            self.logger.error(f"Failed to check SL exit: {e}")
            return False
    
    def _check_target_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> bool:
        """Check for target exit."""
        try:
            current_price = current_data.get('close', 0)
            targets = position.get('targets', [])
            
            for i, target in enumerate(targets):
                if position.get('direction') == 'bullish':
                    if current_price >= target:
                        return True
                else:
                    if current_price <= target:
                        return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to check target exit: {e}")
            return False
    
    def _check_time_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> bool:
        """Check for time-based exit."""
        try:
            from utils.time_utils import market_time
            
            current_time = datetime.now()
            
            # Force close by time
            force_close_by = market_time.parse_time(
                self.config.get('settings.trading_hours', {}).get('force_close_by', '15:15')
            )
            
            return current_time.time() >= force_close_by
            
        except Exception as e:
            self.logger.error(f"Failed to check time exit: {e}")
            return False
    
    def _check_circuit_breaker_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> bool:
        """Check for circuit breaker exit."""
        # This would check with risk management system
        return False
    
    def validate_setup(self, setup: TradeSetup) -> bool:
        """
        Validate trade setup for consistency.
        
        Args:
            setup: Trade setup to validate
        
        Returns:
            True if setup is valid
        """
        try:
            # Basic validation already done in TradeSetup.__post_init__
            
            # Strategy-specific validation
            return self._validate_setup_specific(setup)
            
        except Exception as e:
            self.logger.error(f"Setup validation failed: {e}")
            return False
    
    @abstractmethod
    def _validate_setup_specific(self, setup: TradeSetup) -> bool:
        """Strategy-specific validation."""
        pass
    
    def get_strategy_status(self) -> Dict[str, Any]:
        """Get current strategy status."""
        return {
            'strategy_name': self.__class__.__name__,
            'is_active': self.strategy_params.get('active', False),
            'last_setup_time': self.last_setup_time,
            'active_setups_count': len(self.active_setups),
            'time_window': self.strategy_params.get('time_window', []),
            'required_signals': self.strategy_params.get('signals_required', []),
            'optional_signals': self.strategy_params.get('optional_signals', [])
        }
    
    def reset_strategy_state(self) -> None:
        """Reset strategy state (for testing/backtesting)."""
        self.last_setup_time = None
        self.active_setups = []
