"""
PCR (Put-Call Ratio) signal generator for JARVIS Nifty 50 Options AI.

Detects PCR extremes for contrarian trading signals.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Dict, Any

from signals.base_signal import BaseSignalGenerator, Signal
from indicators.options_data import calculate_pcr
from utils.logger import get_logger

logger = get_logger(__name__)


class PCRSignal(BaseSignalGenerator):
    """PCR signal generator."""
    
    def _is_used_by_strategy(self, strategy_name: str, strategy_config: Dict[str, Any]) -> bool:
        """Check if this signal is used by the given strategy."""
        required_signals = strategy_config.get('signals_required', [])
        return 'pcr_support' in required_signals
    
    def _validate_signal_specific(self, signal: Signal) -> bool:
        """Signal-specific validation for PCR signal."""
        try:
            # Check if metadata contains required PCR information
            metadata = signal.metadata
            
            required_fields = ['pcr_value', 'pcr_level', 'pcr_change', 'signal_type']
            for field in required_fields:
                if field not in metadata:
                    self.logger.error(f"Missing required PCR field: {field}")
                    return False
            
            # Validate PCR value is reasonable
            pcr_value = metadata.get('pcr_value', 1.0)
            if pcr_value <= 0 or pcr_value > 5:
                self.logger.warning(f"Unusual PCR value: {pcr_value:.2f}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"PCR signal validation failed: {e}")
            return False
    
    def generate(self, candle_data: Dict[str, Any], option_chain: Dict[str, Any]) -> Optional[Signal]:
        """
        Generate PCR signal.
        
        Args:
            candle_data: Current candle data with indicators
            option_chain: Current option chain data
        
        Returns:
            PCR signal or None
        """
        try:
            current_time = datetime.now()
            
            # Session validation - block signals outside market hours
            if not self._validate_session(current_time, 'pcr_support'):
                return None
            
            # Calculate PCR
            pcr_value = calculate_pcr(option_chain)
            if pcr_value <= 0:
                return None
            
            # Get PCR change (would need historical data)
            pcr_change = self._calculate_pcr_change(pcr_value)
            
            # Determine signal
            signal_data = self._determine_pcr_signal(pcr_value, pcr_change)
            if not signal_data['valid']:
                return None
            
            # Calculate signal strength
            strength = self._calculate_pcr_strength(pcr_value, pcr_change, signal_data, candle_data)
            
            # Create signal
            signal = Signal(
                direction=signal_data['direction'],
                strength=strength,
                source='pcr_support',
                timestamp=current_time,
                metadata={
                    **self.get_signal_metadata(candle_data, option_chain),
                    **signal_data
                }
            )
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Failed to generate PCR signal: {e}")
            return None
    
    def _calculate_pcr_change(self, current_pcr: float) -> float:
        """Calculate PCR change (would need historical data)."""
        try:
            # This would use historical PCR values
            # For now, simulate with small random change
            import random
            
            # Simulate PCR change based on market conditions
            change = random.uniform(-0.2, 0.2)
            
            return change
            
        except Exception as e:
            self.logger.error(f"Failed to calculate PCR change: {e}")
            return 0.0
    
    def _determine_pcr_signal(self, pcr_value: float, pcr_change: float) -> Dict[str, Any]:
        """
        Determine PCR signal based on value and change.
        
        Args:
            pcr_value: Current PCR value
            pcr_change: PCR change
        
        Returns:
            Signal determination data
        """
        try:
            # Get PCR thresholds from config
            entry_params = self.strategy_params.get('entry', {})
            bullish_min = entry_params.get('pcr_bullish_min', 1.0)
            bearish_max = entry_params.get('pcr_bearish_max', 0.8)
            
            # Get extreme thresholds from filters
            filters = self.strategy_params.get('filters', {})
            extreme_bullish = filters.get('pcr_extreme_bullish', 1.5)
            extreme_bearish = filters.get('pcr_extreme_bearish', 0.5)
            
            # Determine signal type and direction
            signal_data = {'valid': False}
            
            # Extreme bullish PCR (market oversold) -> bullish signal
            if pcr_value >= extreme_bullish:
                signal_data = {
                    'valid': True,
                    'direction': 'bullish',
                    'signal_type': 'extreme_bullish',
                    'pcr_level': 'extreme',
                    'reasoning': f'PCR extremely bullish at {pcr_value:.2f} - market oversold'
                }
            
            # Extreme bearish PCR (market overbought) -> bearish signal
            elif pcr_value <= extreme_bearish:
                signal_data = {
                    'valid': True,
                    'direction': 'bearish',
                    'signal_type': 'extreme_bearish',
                    'pcr_level': 'extreme',
                    'reasoning': f'PCR extremely bearish at {pcr_value:.2f} - market overbought'
                }
            
            # Normal bullish PCR -> bullish support
            elif pcr_value >= bullish_min:
                signal_data = {
                    'valid': True,
                    'direction': 'bullish',
                    'signal_type': 'bullish_support',
                    'pcr_level': 'normal',
                    'reasoning': f'PCR bullish at {pcr_value:.2f} - put support'
                }
            
            # Normal bearish PCR -> bearish support
            elif pcr_value <= bearish_max:
                signal_data = {
                    'valid': True,
                    'direction': 'bearish',
                    'signal_type': 'bearish_support',
                    'pcr_level': 'normal',
                    'reasoning': f'PCR bearish at {pcr_value:.2f} - call pressure'
                }
            
            # Add PCR value and change to signal data
            signal_data.update({
                'pcr_value': pcr_value,
                'pcr_change': pcr_change
            })
            
            return signal_data
            
        except Exception as e:
            self.logger.error(f"Failed to determine PCR signal: {e}")
            return {'valid': False}
    
    def _calculate_pcr_strength(self, pcr_value: float, pcr_change: float, 
                              signal_data: Dict[str, Any], candle_data: Dict[str, Any]) -> float:
        """
        Calculate PCR signal strength.
        
        Args:
            pcr_value: Current PCR value
            pcr_change: PCR change
            signal_data: Signal determination data
            candle_data: Current candle data
        
        Returns:
            Signal strength (0-100)
        """
        try:
            factors = {}
            
            # PCR extremity factor
            extremity_factor = self._calculate_extremity_factor(pcr_value, signal_data)
            factors['extremity'] = extremity_factor
            
            # PCR momentum factor
            momentum_factor = self._calculate_pcr_momentum(pcr_change, signal_data)
            factors['momentum'] = momentum_factor
            
            # Volume confirmation factor
            volume_factor = self._calculate_volume_factor(candle_data)
            factors['volume'] = volume_factor
            
            # Price alignment factor
            alignment_factor = self._calculate_price_alignment(signal_data, candle_data)
            factors['alignment'] = alignment_factor
            
            # Volatility factor
            volatility_factor = self._calculate_volatility_factor(candle_data)
            factors['volatility'] = volatility_factor
            
            # Time factor
            time_factor = self._calculate_time_factor()
            factors['time'] = time_factor
            
            return self.calculate_signal_strength(factors)
            
        except Exception as e:
            self.logger.error(f"Failed to calculate PCR strength: {e}")
            return 50.0
    
    def _calculate_extremity_factor(self, pcr_value: float, signal_data: Dict[str, Any]) -> float:
        """Calculate factor based on how extreme PCR is."""
        try:
            signal_type = signal_data.get('signal_type', '')
            
            if signal_type == 'extreme_bullish':
                if pcr_value >= 2.0:
                    return 1.0  # Very extreme bullish
                elif pcr_value >= 1.5:
                    return 0.9  # Extreme bullish
                else:
                    return 0.8  # Moderately extreme
            
            elif signal_type == 'extreme_bearish':
                if pcr_value <= 0.3:
                    return 1.0  # Very extreme bearish
                elif pcr_value <= 0.5:
                    return 0.9  # Extreme bearish
                else:
                    return 0.8  # Moderately extreme
            
            else:  # normal signals
                return 0.6  # Normal strength
                
        except Exception as e:
            self.logger.error(f"Failed to calculate extremity factor: {e}")
            return 0.5
    
    def _calculate_pcr_momentum(self, pcr_change: float, signal_data: Dict[str, Any]) -> float:
        """Calculate factor based on PCR momentum."""
        try:
            direction = signal_data.get('direction', '')
            signal_type = signal_data.get('signal_type', '')
            
            # For contrarian signals, we want PCR to be moving in the direction of the signal
            if direction == 'bullish':
                # Bullish signal: PCR should be increasing (more put buying)
                if pcr_change > 0.1:
                    return 1.0  # Strong bullish momentum
                elif pcr_change > 0.05:
                    return 0.8  # Good bullish momentum
                elif pcr_change > 0:
                    return 0.6  # Weak bullish momentum
                else:
                    return 0.3  # No momentum or wrong direction
            
            else:  # bearish
                # Bearish signal: PCR should be decreasing (less put buying)
                if pcr_change < -0.1:
                    return 1.0  # Strong bearish momentum
                elif pcr_change < -0.05:
                    return 0.8  # Good bearish momentum
                elif pcr_change < 0:
                    return 0.6  # Weak bearish momentum
                else:
                    return 0.3  # No momentum or wrong direction
                
        except Exception as e:
            self.logger.error(f"Failed to calculate PCR momentum: {e}")
            return 0.5
    
    def _calculate_volume_factor(self, candle_data: Dict[str, Any]) -> float:
        """Calculate volume confirmation for PCR signal."""
        try:
            current_volume = candle_data.get('volume', 0)
            volume_avg = candle_data.get('volume_sma_20', current_volume)
            
            if volume_avg == 0:
                return 0.5
            
            volume_ratio = current_volume / volume_avg
            
            if volume_ratio >= 1.5:
                return 1.0  # Strong volume confirmation
            elif volume_ratio >= 1.2:
                return 0.8  # Good volume confirmation
            elif volume_ratio >= 1.0:
                return 0.6  # Moderate volume confirmation
            else:
                return 0.3  # Poor volume confirmation
                
        except Exception as e:
            self.logger.error(f"Failed to calculate volume factor: {e}")
            return 0.5
    
    def _calculate_price_alignment(self, signal_data: Dict[str, Any], candle_data: Dict[str, Any]) -> float:
        """Calculate price alignment with PCR signal."""
        try:
            direction = signal_data.get('direction', '')
            price_change = candle_data.get('price_change', 0)
            
            # PCR is a contrarian indicator, so price should move opposite to signal direction
            if direction == 'bullish':
                # Bullish PCR signal (market oversold) should align with price decline
                if price_change < -0.005:  # > 0.5% decline
                    return 1.0  # Perfect alignment
                elif price_change < -0.002:  # > 0.2% decline
                    return 0.8  # Good alignment
                elif price_change < 0:
                    return 0.6  # Weak alignment
                else:
                    return 0.3  # Poor alignment (price rising)
            
            else:  # bearish
                # Bearish PCR signal (market overbought) should align with price rise
                if price_change > 0.005:  # > 0.5% rise
                    return 1.0  # Perfect alignment
                elif price_change > 0.002:  # > 0.2% rise
                    return 0.8  # Good alignment
                elif price_change > 0:
                    return 0.6  # Weak alignment
                else:
                    return 0.3  # Poor alignment (price falling)
                
        except Exception as e:
            self.logger.error(f"Failed to calculate price alignment: {e}")
            return 0.5
    
    def _calculate_volatility_factor(self, candle_data: Dict[str, Any]) -> float:
        """Calculate volatility factor for PCR signal."""
        try:
            # PCR signals work better in high volatility environments
            atr = candle_data.get('atr_14', 0)
            current_price = candle_data.get('close', 1)
            
            if current_price == 0:
                return 0.5
            
            atr_pct = (atr / current_price) * 100
            
            if atr_pct > 2.0:
                return 1.0  # High volatility - good for contrarian signals
            elif atr_pct > 1.5:
                return 0.8  # Moderate-high volatility
            elif atr_pct > 1.0:
                return 0.6  # Moderate volatility
            elif atr_pct > 0.5:
                return 0.4  # Low volatility
            else:
                return 0.2  # Very low volatility
                
        except Exception as e:
            self.logger.error(f"Failed to calculate volatility factor: {e}")
            return 0.5
    
    def _calculate_time_factor(self) -> float:
        """Calculate time factor for PCR signal."""
        try:
            from utils.time_utils import market_time
            
            current_time = datetime.now().time()
            
            # PCR signals work better during certain time periods
            # Avoid first and last 30 minutes
            no_trade_before = market_time.parse_time(self.config.get('trading_hours', {}).get('no_trade_before', '09:20'))
            no_new_trade_after = market_time.parse_time(self.config.get('trading_hours', {}).get('no_new_trade_after', '14:45'))
            
            if current_time < no_trade_before or current_time > no_new_trade_after:
                return 0.0  # Outside trading window
            
            # Prefer mid-day for PCR signals
            morning_end = time(11, 0)
            afternoon_start = time(14, 0)
            
            if morning_end <= current_time <= afternoon_start:
                return 1.0  # Mid-day preferred
            else:
                return 0.7  # Other times acceptable
                
        except Exception as e:
            self.logger.error(f"Failed to calculate time factor: {e}")
            return 0.7
    
    def _get_factor_weight(self, factor_name: str) -> float:
        """Get weight for PCR-specific factors."""
        pcr_weights = {
            'extremity': 0.35,
            'momentum': 0.25,
            'volume': 0.15,
            'alignment': 0.15,
            'volatility': 0.05,
            'time': 0.05
        }
        
        return pcr_weights.get(factor_name, 0.1)
