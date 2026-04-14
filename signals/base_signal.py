"""
Base signal generation classes for JARVIS Nifty 50 Options AI.

All signals inherit from BaseSignalGenerator for consistency.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, Any
from abc import ABC, abstractmethod

from utils.logger import get_logger
from utils.time_utils import market_time

logger = get_logger(__name__)


@dataclass
class Signal:
    """Signal data structure."""
    direction: str          # "bullish" or "bearish"
    strength: float         # 0-100
    source: str            # which signal generated this
    timestamp: datetime
    metadata: Dict[str, Any]  # additional context
    
    def __post_init__(self) -> None:
        """Validate signal data."""
        if self.direction not in ["bullish", "bearish"]:
            raise ValueError("Direction must be 'bullish' or 'bearish'")
        
        if not (0 <= self.strength <= 100):
            raise ValueError("Strength must be between 0 and 100")
        
        if not self.source:
            raise ValueError("Source cannot be empty")
        
        if self.metadata is None:
            self.metadata = {}


class BaseSignalGenerator(ABC):
    """Base class for all signal generators."""
    
    def __init__(self, config: Dict[str, Any], data_manager) -> None:
        self.config = config
        self.data_manager = data_manager
        self.logger = get_logger(self.__class__.__name__)
        
        # Load strategy-specific parameters
        self.strategy_params = self._load_strategy_params()
    
    def _load_strategy_params(self) -> Dict[str, Any]:
        """Load parameters for this signal from config."""
        raw = self.config.get('strategies', {})
        # Handle both nested and flat structure
        if 'strategies' in raw:
            strategies_config = raw['strategies']
        else:
            strategies_config = raw
        
        # Find which strategy uses this signal
        for strategy_name, strategy_config in strategies_config.items():
            if self._is_used_by_strategy(strategy_name, strategy_config):
                return strategy_config
        
        return {}
    
    @abstractmethod
    def _is_used_by_strategy(self, strategy_name: str, strategy_config: Dict[str, Any]) -> bool:
        """Check if this signal is used by the given strategy."""
        required_signals = strategy_config.get('signals_required', [])
        signal_class_name = self.__class__.__name__.lower()
        return any(sig.replace('_', '') in signal_class_name 
                   for sig in required_signals)
    
    @abstractmethod
    def generate(self, candle_data: Dict[str, Any], option_chain: Dict[str, Any]) -> Optional[Signal]:
        """
        Generate signal based on current market data.
        
        Args:
            candle_data: Current candle data with indicators
            option_chain: Current option chain data
        
        Returns:
            Signal object or None if no signal
        """
        pass
    
    def validate(self, signal: Signal) -> bool:
        """
        Validate generated signal for consistency.
        
        Args:
            signal: Signal to validate
        
        Returns:
            True if signal is valid
        """
        try:
            # Basic validation already done in Signal.__post_init__
            
            # Additional validation specific to signal type
            return self._validate_signal_specific(signal)
            
        except Exception as e:
            self.logger.error(f"Signal validation failed: {e}")
            return False
    
    @abstractmethod
    def _validate_signal_specific(self, signal: Signal) -> bool:
        """Signal-specific validation."""
        pass
    
    def get_signal_metadata(self, candle_data: Dict[str, Any], option_chain: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get metadata for signal context.
        
        Args:
            candle_data: Current candle data
            option_chain: Current option chain data
        
        Returns:
            Metadata dictionary
        """
        # VIX
        vix_val = (
            candle_data.get('vix') or
            candle_data.get('india_vix') or
            (self.data_manager.get_india_vix() 
             if self.data_manager else None) or
            15.0  # safe default
        )
        
        # PCR
        pcr_val = (
            candle_data.get('pcr') or
            option_chain.get('pcr') if option_chain else None or
            (self.data_manager.get_pcr()
             if self.data_manager else None) or
            1.0  # neutral default
        )
        
        metadata = {
            'timestamp': datetime.now(),
            'spot': option_chain.get('spot', 0),
            'vix': vix_val,
            'pcr': pcr_val,
            'volume': candle_data.get('volume', 0),
            'price_change': candle_data.get('price_change', 0),
        }
        
        return metadata
    
    def calculate_signal_strength(self, factors: Dict[str, float]) -> float:
        """
        Calculate signal strength from multiple factors.
        
        Args:
            factors: Dictionary of factor names and values (0-1)
        
        Returns:
            Signal strength (0-100)
        """
        if not factors:
            return 50.0  # Default strength
        
        # Weighted average of factors
        total_weight = 0
        weighted_sum = 0
        
        for factor_name, factor_value in factors.items():
            weight = self._get_factor_weight(factor_name)
            weighted_sum += factor_value * weight
            total_weight += weight
        
        if total_weight == 0:
            return 50.0
        
        strength = (weighted_sum / total_weight) * 100
        
        # Clamp to 0-100 range
        return max(0, min(100, strength))
    
    def _get_factor_weight(self, factor_name: str) -> float:
        """Get weight for a specific factor."""
        # Default weights - can be overridden in subclasses
        default_weights = {
            'price_action': 0.4,
            'volume': 0.2,
            'volatility': 0.2,
            'momentum': 0.2
        }
        
        return default_weights.get(factor_name, 0.1)
    
    def is_signal_active(self, current_time: datetime) -> bool:
        """
        Check if signal should be active at current time.
        
        Args:
            current_time: Current timestamp
        
        Returns:
            True if signal is active
        """
        # Check if within market hours
        from utils.time_utils import market_time
        
        return market_time.is_trading_allowed(current_time)
    
    def get_signal_history(self, limit: int = 10) -> list:
        """
        Get recent signal history (for debugging/analysis).
        
        Args:
            limit: Maximum number of historical signals to return
        
        Returns:
            List of recent signals
        """
        # This would be implemented with a proper storage mechanism
        # For now, return empty list
        return []
    
    def reset_signal_state(self) -> None:
        """Reset signal generator state (for testing/backtesting)."""
        # Override in subclasses if needed
        pass
    
    def _validate_session(self, timestamp: datetime, strategy_name: str) -> bool:
        # Hardcoded windows - source of truth
        # These match config/strategies.yaml time_window values
        windows = {
            'orb_breakout':    ('09:30', '10:30'),
            'vwap_bounce':     ('10:30', '13:30'),
            'supertrend_flip': ('09:45', '14:00'),
            'oi_direction':    ('09:20', '14:30'),
            'pcr_support':     ('09:20', '14:30'),
        }
        from datetime import time
        IST_OFFSET = 5.5 * 3600
        if hasattr(timestamp, 'hour'):
            t = timestamp
        else:
            return True
        
        # Market hours check
        market_open = time(9, 15)
        market_close = time(15, 30)
        current = time(t.hour, t.minute)
        if not (market_open <= current <= market_close):
            return False
        
        # Strategy window check
        window = windows.get(strategy_name)
        if not window:
            return True  # Unknown strategy = allow
        
        start = time(int(window[0].split(':')[0]), 
                     int(window[0].split(':')[1]))
        end = time(int(window[1].split(':')[0]), 
                   int(window[1].split(':')[1]))
        return start <= current <= end


class SignalManager:
    """Manages multiple signal generators."""
    
    def __init__(self, config: Dict[str, Any], data_manager) -> None:
        self.config = config
        self.data_manager = data_manager
        self.signal_generators = {}
        self.logger = get_logger(__name__)
    
    def register_signal(self, signal_name: str, signal_generator: BaseSignalGenerator) -> None:
        """Register a signal generator."""
        self.signal_generators[signal_name] = signal_generator
        self.logger.info(f"Registered signal generator: {signal_name}")
    
    def generate_all_signals(self, candle_data: Dict[str, Any], option_chain: Dict[str, Any]) -> Dict[str, Signal]:
        """
        Generate signals from all registered generators.
        
        Args:
            candle_data: Current candle data
            option_chain: Current option chain data
        
        Returns:
            Dictionary of signal_name -> Signal
        """
        signals = {}
        
        for signal_name, generator in self.signal_generators.items():
            try:
                signal = generator.generate(candle_data, option_chain)
                if signal and generator.validate(signal):
                    signals[signal_name] = signal
                    self.logger.debug(f"Generated {signal_name} signal: {signal.direction} ({signal.strength:.1f})")
                elif signal:
                    self.logger.warning(f"Invalid {signal_name} signal rejected")
                    
            except Exception as e:
                self.logger.error(f"Failed to generate {signal_name} signal: {e}")
        
        return signals
    
    def get_signal_summary(self, signals: Dict[str, Signal]) -> Dict[str, Any]:
        """
        Get summary of all signals.
        
        Args:
            signals: Dictionary of signals
        
        Returns:
            Signal summary
        """
        if not signals:
            return {
                'total_signals': 0,
                'bullish_signals': 0,
                'bearish_signals': 0,
                'avg_strength': 0.0,
                'consensus': 'neutral'
            }
        
        bullish_count = sum(1 for s in signals.values() if s.direction == 'bullish')
        bearish_count = sum(1 for s in signals.values() if s.direction == 'bearish')
        avg_strength = sum(s.strength for s in signals.values()) / len(signals)
        
        # Determine consensus
        if bullish_count > bearish_count * 1.5:
            consensus = 'strong_bullish'
        elif bullish_count > bearish_count:
            consensus = 'bullish'
        elif bearish_count > bullish_count * 1.5:
            consensus = 'strong_bearish'
        elif bearish_count > bullish_count:
            consensus = 'bearish'
        else:
            consensus = 'neutral'
        
        return {
            'total_signals': len(signals),
            'bullish_signals': bullish_count,
            'bearish_signals': bearish_count,
            'avg_strength': avg_strength,
            'consensus': consensus,
            'signal_details': {name: {'direction': s.direction, 'strength': s.strength} 
                             for name, s in signals.items()}
        }
    
    def validate_signal_consistency(self, signals: Dict[str, Signal]) -> Dict[str, Any]:
        """
        Validate signal consistency across different generators.
        
        Args:
            signals: Dictionary of signals
        
        Returns:
            Consistency validation results
        """
        if len(signals) < 2:
            return {'is_consistent': True, 'conflicts': []}
        
        conflicts = []
        signal_list = list(signals.values())
        
        # Check for major conflicts (opposite directions with high strength)
        for i, signal1 in enumerate(signal_list):
            for signal2 in signal_list[i+1:]:
                if (signal1.direction != signal2.direction and 
                    signal1.strength > 70 and signal2.strength > 70):
                    conflicts.append({
                        'signal1': signal1.source,
                        'signal2': signal2.source,
                        'type': 'high_strength_conflict'
                    })
        
        is_consistent = len(conflicts) == 0
        
        return {
            'is_consistent': is_consistent,
            'conflicts': conflicts,
            'total_conflicts': len(conflicts)
        }
