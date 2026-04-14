"""
ORB (Opening Range Breakout) signal generator for JARVIS Nifty 50 Options AI.

Detects breakouts from the opening range with volume confirmation.
"""
from __future__ import annotations

from datetime import datetime, time
from typing import Optional, Dict, Any
import pandas as pd

from signals.base_signal import BaseSignalGenerator, Signal
from utils.logger import get_logger
from utils.time_utils import market_time

logger = get_logger(__name__)


class ORBSignal(BaseSignalGenerator):
    """ORB (Opening Range Breakout) signal generator."""
    
    def _is_used_by_strategy(self, strategy_name: str, strategy_config: Dict[str, Any]) -> bool:
        """Check if this signal is used by the given strategy."""
        required_signals = strategy_config.get('signals_required', [])
        return 'orb_breakout' in required_signals
    
    def _validate_signal_specific(self, signal: Signal) -> bool:
        """Signal-specific validation for ORB."""
        try:
            # Check if metadata contains required ORB information
            metadata = signal.metadata
            
            required_fields = ['orb_high', 'orb_low', 'breakout_price', 'orb_range_pct']
            for field in required_fields:
                if field not in metadata:
                    self.logger.error(f"Missing required ORB field: {field}")
                    return False
            
            # Validate ORB range is reasonable
            orb_range_pct = metadata.get('orb_range_pct', 0)
            if orb_range_pct > 2.0:  # More than 2% range is too wide
                self.logger.warning(f"ORB range too wide: {orb_range_pct:.2f}%")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"ORB signal validation failed: {e}")
            return False
    
    def generate(self, candle_data: Dict[str, Any], option_chain: Dict[str, Any]) -> Optional[Signal]:
        """
        Generate ORB breakout signal.
        
        Args:
            candle_data: Current candle data with indicators
            option_chain: Current option chain data
        
        Returns:
            ORB signal or None
        """
        try:
            current_time = candle_data.get('timestamp', datetime.now())
            
            # Session validation - block signals outside market hours
            if not self._validate_session(current_time, 'orb_breakout'):
                return None
            
            # Check if we're in ORB window
            if not self._is_in_orb_window(current_time):
                return None
            
            # Get ORB range
            orb_data = self._calculate_orb_range(candle_data)
            if not orb_data['valid']:
                return None
            
            # Check for breakout
            breakout = self._detect_breakout(candle_data, orb_data)
            if not breakout['detected']:
                return None
            
            # Calculate signal strength
            strength = self._calculate_orb_strength(candle_data, orb_data, breakout)
            
            # Create signal
            signal = Signal(
                direction=breakout['direction'],
                strength=strength,
                source='orb_breakout',
                timestamp=current_time,
                metadata={
                    **self.get_signal_metadata(candle_data, option_chain),
                    **orb_data,
                    **breakout
                }
            )
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Failed to generate ORB signal: {e}")
            return None
    
    def _is_in_orb_window(self, current_time: datetime) -> bool:
        """Check if current time is within ORB window (09:30-10:30 IST)."""
        try:
            # Use hardcoded window matching config/strategies.yaml
            from datetime import time
            orb_start = time(9, 30)
            orb_end = time(10, 30)
            
            # Extract time from candle timestamp
            if hasattr(current_time, 'hour'):
                current_time_only = time(current_time.hour, current_time.minute)
            else:
                return False
            
            return orb_start <= current_time_only <= orb_end
            
        except Exception as e:
            self.logger.error(f"Failed to check ORB window: {e}")
            return False
    
    def _calculate_orb_range(self, candle_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate opening range from first N candles.
        
        Args:
            candle_data: Current candle data
        
        Returns:
            ORB range data
        """
        try:
            # Get strategy parameters
            entry_params = self.strategy_params.get('entry', {})
            orb_candle_count = entry_params.get('orb_candle_count', 3)
            
            # Use real ORB data from backtest engine
            orb_high = candle_data.get('orb_high', 0)
            orb_low = candle_data.get('orb_low', 0)
            
            # Fallback to current price if ORB data missing
            if orb_high == 0 or orb_low == 0:
                current_price = candle_data.get('close', 0)
                current_high = candle_data.get('high', current_price)
                current_low = candle_data.get('low', current_price)
                orb_high = current_high * 1.002
                orb_low = current_low * 0.998
            orb_range = orb_high - orb_low
            orb_range_pct = (orb_range / orb_low) * 100
            
            # Apply range filter (increased for high volatility days)
            max_range_pct = self.config.get('trading_hours', {}).get('orb_max_range_pct', 2.0)
            if orb_range_pct > max_range_pct:
                return {
                    'valid': False,
                    'reason': f'ORB too wide: {orb_range_pct:.2f}% > {max_range_pct}%'
                }
            
            return {
                'valid': True,
                'orb_high': orb_high,
                'orb_low': orb_low,
                'orb_range': orb_range,
                'orb_range_pct': orb_range_pct,
                'orb_candle_count': orb_candle_count
            }
            
        except Exception as e:
            self.logger.error(f"Failed to calculate ORB range: {e}")
            return {'valid': False, 'reason': str(e)}
    
    def _detect_breakout(self, candle_data: Dict[str, Any], orb_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Detect if price has broken out of OR range.
        
        Args:
            candle_data: Current candle data
            orb_data: ORB range data
        
        Returns:
            Breakout detection data
        """
        try:
            if not orb_data['valid']:
                return {'detected': False}
            
            current_price = candle_data.get('close', 0)
            current_high = candle_data.get('high', current_price)
            current_low = candle_data.get('low', current_price)
            current_close = current_price  # Fix undefined variable
            prev_close = candle_data.get('prev_close', 0)
            
            orb_high = orb_data['orb_high']
            orb_low = orb_data['orb_low']
            
            # Add minimum range requirement
            orb_range = orb_high - orb_low
            if orb_range < 30:   # Minimum 30 points range (reduced from 50)
                return {'detected': False, 'reason': f'ORB range too narrow: {orb_range:.0f} < 30'}
            
            # Get breakout buffer
            entry_params = self.strategy_params.get('entry', {})
            breakout_buffer = entry_params.get('breakout_buffer_points', 5)
            
            # Get volume for confirmation
            current_volume = candle_data.get('volume', 0)
            volume_sma = candle_data.get('volume_sma_20', 1)
            volume_spike = current_volume / volume_sma if volume_sma > 0 else 0
            
            # Get previous candle close for 2-candle confirmation
            prev_close = candle_data.get('prev_close', 0)
            
            # Check for bullish breakout with 2-candle confirmation + volume filter
            if current_close > orb_high + breakout_buffer:  # close not high
                # 2-candle confirmation: previous close must also be above ORB high
                if prev_close > orb_high and volume_spike > 1.0:
                    return {
                        'detected': True,
                        'direction': 'bullish',
                        'breakout_price': current_close,
                        'breakout_type': 'bullish',
                        'breakout_strength': (current_close - orb_high) / orb_high * 100,
                        'orb_high': orb_high,
                        'orb_low': orb_low,
                        'volume_confirmation': True,
                        'two_candle_confirmation': True
                    }
                else:
                    return {
                        'detected': False,
                        'reason': f'Failed confirmation: prev_close={prev_close} vs orb_high={orb_high}, volume_spike={volume_spike:.2f}'
                    }
            
            # Check for bearish breakout with 2-candle confirmation + volume filter
            if current_close < orb_low - breakout_buffer:   # close not low
                # 2-candle confirmation: previous close must also be below ORB low
                if prev_close < orb_low and volume_spike > 1.0:
                    return {
                        'detected': True,
                        'direction': 'bearish',
                        'breakout_price': current_close,
                        'breakout_type': 'bearish',
                        'breakout_strength': (orb_low - current_close) / orb_low * 100,
                        'orb_high': orb_high,
                        'orb_low': orb_low,
                        'volume_confirmation': True,
                        'two_candle_confirmation': True
                    }
                else:
                    return {
                        'detected': False,
                        'reason': f'Failed confirmation: prev_close={prev_close} vs orb_low={orb_low}, volume_spike={volume_spike:.2f}'
                    }
            
            return {'detected': False}
            
        except Exception as e:
            self.logger.error(f"Failed to detect breakout: {e}")
            return {'detected': False}
    
    def _calculate_orb_strength(self, candle_data: Dict[str, Any], orb_data: Dict[str, Any], 
                              breakout: Dict[str, Any]) -> float:
        """
        Calculate ORB signal strength.
        
        Args:
            candle_data: Current candle data
            orb_data: ORB range data
            breakout: Breakout data
        
        Returns:
            Signal strength (0-100)
        """
        try:
            factors = {}
            
            # Breakout strength factor
            breakout_strength = breakout.get('breakout_strength', 0)
            factors['breakout_strength'] = min(breakout_strength / 2, 1.0)  # Normalize to 0-1
            
            # Volume confirmation factor
            volume_factor = self._calculate_volume_factor(candle_data)
            factors['volume'] = volume_factor
            
            # Range quality factor (narrow ranges are better)
            orb_range_pct = orb_data.get('orb_range_pct', 1.0)
            range_factor = max(0, 1 - (orb_range_pct / 1.0))  # Narrower range = higher factor
            factors['range_quality'] = range_factor
            
            # Time factor (earlier breakouts are stronger)
            time_factor = self._calculate_time_factor()
            factors['time'] = time_factor
            
            # Price action factor
            price_action_factor = self._calculate_price_action_factor(candle_data)
            factors['price_action'] = price_action_factor
            
            return self.calculate_signal_strength(factors)
            
        except Exception as e:
            self.logger.error(f"Failed to calculate ORB strength: {e}")
            return 50.0
    
    def _calculate_volume_factor(self, candle_data: Dict[str, Any]) -> float:
        """Calculate volume confirmation factor."""
        try:
            current_volume = candle_data.get('volume', 0)
            volume_avg = candle_data.get('volume_sma_20', current_volume)
            
            if volume_avg == 0:
                return 0.5  # Default
            
            volume_ratio = current_volume / volume_avg
            
            # Get multiplier from config
            entry_params = self.strategy_params.get('entry', {})
            volume_multiplier = entry_params.get('volume_spike_multiplier', 1.5)
            
            if volume_ratio >= volume_multiplier:
                return 1.0  # Strong volume confirmation
            elif volume_ratio >= 1.2:
                return 0.8  # Moderate volume confirmation
            elif volume_ratio >= 1.0:
                return 0.6  # Weak volume confirmation
            else:
                return 0.2  # Poor volume
                
        except Exception as e:
            self.logger.error(f"Failed to calculate volume factor: {e}")
            return 0.5
    
    def _calculate_time_factor(self) -> float:
        """Calculate time factor (earlier breakouts are stronger)."""
        try:
            current_time = datetime.now().time()
            
            # Earlier in ORB window = stronger signal
            orb_start = market_time.parse_time(self.config.get('trading_hours', {}).get('orb_window_start', '09:20'))
            orb_end = market_time.parse_time(self.config.get('trading_hours', {}).get('orb_window_end', '10:30'))
            
            # Calculate progress through ORB window
            total_minutes = (orb_end.hour - orb_start.hour) * 60 + (orb_end.minute - orb_start.minute)
            elapsed_minutes = (current_time.hour - orb_start.hour) * 60 + (current_time.minute - orb_start.minute)
            
            if elapsed_minutes <= 0:
                return 1.0
            elif elapsed_minutes >= total_minutes:
                return 0.3
            else:
                progress = elapsed_minutes / total_minutes
                return 1.0 - (progress * 0.7)  # Linear decay from 1.0 to 0.3
                
        except Exception as e:
            self.logger.error(f"Failed to calculate time factor: {e}")
            return 0.7
    
    def _calculate_price_action_factor(self, candle_data: Dict[str, Any]) -> float:
        """Calculate price action factor."""
        try:
            # Check for strong price movement
            price_change = abs(candle_data.get('price_change', 0) * 100)
            
            if price_change > 1.0:
                return 1.0  # Strong price movement
            elif price_change > 0.5:
                return 0.8  # Moderate price movement
            elif price_change > 0.2:
                return 0.6  # Weak price movement
            else:
                return 0.3  # Minimal price movement
                
        except Exception as e:
            self.logger.error(f"Failed to calculate price action factor: {e}")
            return 0.5
    
    def _get_factor_weight(self, factor_name: str) -> float:
        """Get weight for ORB-specific factors."""
        orb_weights = {
            'breakout_strength': 0.35,
            'volume': 0.25,
            'range_quality': 0.20,
            'time': 0.10,
            'price_action': 0.10
        }
        
        return orb_weights.get(factor_name, 0.1)
