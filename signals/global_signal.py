"""
Global correlation signal generator for JARVIS Nifty 50 Options AI.

Analyzes global market correlations for trading bias.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Dict, Any

from signals.base_signal import BaseSignalGenerator, Signal
from utils.logger import get_logger

logger = get_logger(__name__)


class GlobalCorrelationSignal(BaseSignalGenerator):
    """Global correlation signal generator."""
    
    def _is_used_by_strategy(self, strategy_name: str, strategy_config: Dict[str, Any]) -> bool:
        """Check if this signal is used by the given strategy."""
        optional_signals = strategy_config.get('optional_signals', [])
        return 'global_correlation' in optional_signals
    
    def _validate_signal_specific(self, signal: Signal) -> bool:
        """Signal-specific validation for global correlation."""
        try:
            # Check if metadata contains required global information
            metadata = signal.metadata
            
            required_fields = ['global_bias', 'alignment_count', 'bullish_count', 'bearish_count']
            for field in required_fields:
                if field not in metadata:
                    self.logger.error(f"Missing required global field: {field}")
                    return False
            
            # Validate alignment count
            alignment_count = metadata.get('alignment_count', 0)
            if not (0 <= alignment_count <= 4):
                self.logger.warning(f"Invalid alignment count: {alignment_count}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Global signal validation failed: {e}")
            return False
    
    def generate(self, candle_data: Dict[str, Any], option_chain: Dict[str, Any]) -> Optional[Signal]:
        """
        Generate global correlation signal.
        
        Args:
            candle_data: Current candle data with indicators
            option_chain: Current option chain data
        
        Returns:
            Global correlation signal or None
        """
        try:
            current_time = datetime.now()
            
            # Get global signals from data manager
            global_signals = self.data_manager.get_global_signals()
            if not global_signals:
                return None
            
            # Validate global signals
            if not self._validate_global_signals(global_signals):
                return None
            
            # Determine signal
            signal_data = self._determine_global_signal(global_signals)
            if not signal_data['valid']:
                return None
            
            # Calculate signal strength
            strength = self._calculate_global_strength(global_signals, signal_data, candle_data)
            
            # Create signal
            signal = Signal(
                direction=signal_data['direction'],
                strength=strength,
                source='global_correlation',
                timestamp=current_time,
                metadata={
                    **self.get_signal_metadata(candle_data, option_chain),
                    **global_signals,
                    **signal_data
                }
            )
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Failed to generate global signal: {e}")
            return None
    
    def _validate_global_signals(self, global_signals: Dict[str, Any]) -> bool:
        """Validate global signals data."""
        try:
            required_fields = ['global_bias', 'alignment_count', 'bullish_count', 'bearish_count']
            
            for field in required_fields:
                if field not in global_signals:
                    self.logger.error(f"Missing global signal field: {field}")
                    return False
            
            # Check for reasonable values
            alignment_count = global_signals.get('alignment_count', 0)
            if not (0 <= alignment_count <= 4):
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to validate global signals: {e}")
            return False
    
    def _determine_global_signal(self, global_signals: Dict[str, Any]) -> Dict[str, Any]:
        """
        Determine global signal based on correlation analysis.
        
        Args:
            global_signals: Global market signals
        
        Returns:
            Signal determination data
        """
        try:
            global_bias = global_signals.get('global_bias', 'neutral')
            alignment_count = global_signals.get('alignment_count', 0)
            bullish_count = global_signals.get('bullish_count', 0)
            bearish_count = global_signals.get('bearish_count', 0)
            
            signal_data = {'valid': False}
            
            # Strong alignment (3+ markets) -> generate signal
            if alignment_count >= 3:
                if global_bias in ['bullish', 'strong_bullish']:
                    signal_data = {
                        'valid': True,
                        'direction': 'bullish',
                        'signal_type': 'strong_global_bullish',
                        'reasoning': f'Strong global bullish bias: {bullish_count}/4 markets bullish'
                    }
                elif global_bias in ['bearish', 'strong_bearish']:
                    signal_data = {
                        'valid': True,
                        'direction': 'bearish',
                        'signal_type': 'strong_global_bearish',
                        'reasoning': f'Strong global bearish bias: {bearish_count}/4 markets bearish'
                    }
            
            # Moderate alignment (2 markets) -> weaker signal
            elif alignment_count == 2:
                if global_bias in ['bullish', 'mildly_bullish']:
                    signal_data = {
                        'valid': True,
                        'direction': 'bullish',
                        'signal_type': 'moderate_global_bullish',
                        'reasoning': f'Moderate global bullish bias: {bullish_count}/4 markets bullish'
                    }
                elif global_bias in ['bearish', 'mildly_bearish']:
                    signal_data = {
                        'valid': True,
                        'direction': 'bearish',
                        'signal_type': 'moderate_global_bearish',
                        'reasoning': f'Moderate global bearish bias: {bearish_count}/4 markets bearish'
                    }
            
            # Add global signals data
            signal_data.update({
                'global_bias': global_bias,
                'alignment_count': alignment_count,
                'bullish_count': bullish_count,
                'bearish_count': bearish_count
            })
            
            return signal_data
            
        except Exception as e:
            self.logger.error(f"Failed to determine global signal: {e}")
            return {'valid': False}
    
    def _calculate_global_strength(self, global_signals: Dict[str, Any], signal_data: Dict[str, Any], 
                                  candle_data: Dict[str, Any]) -> float:
        """
        Calculate global correlation signal strength.
        
        Args:
            global_signals: Global market signals
            signal_data: Signal determination data
            candle_data: Current candle data
        
        Returns:
            Signal strength (0-100)
        """
        try:
            factors = {}
            
            # Alignment strength factor
            alignment_factor = self._calculate_alignment_strength(global_signals)
            factors['alignment'] = alignment_factor
            
            # Consistency factor
            consistency_factor = self._calculate_consistency_factor(global_signals)
            factors['consistency'] = consistency_factor
            
            # Magnitude factor
            magnitude_factor = self._calculate_magnitude_factor(global_signals)
            factors['magnitude'] = magnitude_factor
            
            # Time factor (pre-market vs intraday)
            time_factor = self._calculate_time_factor()
            factors['time'] = time_factor
            
            # Local market confirmation factor
            local_factor = self._calculate_local_confirmation(candle_data, signal_data)
            factors['local'] = local_factor
            
            # Volatility factor
            volatility_factor = self._calculate_volatility_factor(candle_data)
            factors['volatility'] = volatility_factor
            
            return self.calculate_signal_strength(factors)
            
        except Exception as e:
            self.logger.error(f"Failed to calculate global strength: {e}")
            return 50.0
    
    def _calculate_alignment_strength(self, global_signals: Dict[str, Any]) -> float:
        """Calculate strength based on alignment count."""
        try:
            alignment_count = global_signals.get('alignment_count', 0)
            
            if alignment_count == 4:
                return 1.0  # Perfect alignment
            elif alignment_count == 3:
                return 0.85  # Strong alignment
            elif alignment_count == 2:
                return 0.7  # Moderate alignment
            elif alignment_count == 1:
                return 0.4  # Weak alignment
            else:
                return 0.0  # No alignment
                
        except Exception as e:
            self.logger.error(f"Failed to calculate alignment strength: {e}")
            return 0.5
    
    def _calculate_consistency_factor(self, global_signals: Dict[str, Any]) -> float:
        """Calculate consistency of global signals."""
        try:
            # Check if all aligned markets are moving in the same direction
            sgx_direction = global_signals.get('sgx_direction', 'neutral')
            dow_direction = global_signals.get('dow_direction', 'neutral')
            usd_inr_direction = global_signals.get('usd_inr_direction', 'neutral')
            crude_direction = global_signals.get('crude_direction', 'neutral')
            
            directions = [sgx_direction, dow_direction, usd_inr_direction, crude_direction]
            
            # Count non-neutral directions
            non_neutral = [d for d in directions if d != 'neutral']
            
            if len(non_neutral) < 2:
                return 0.3  # Not enough data
            
            # Check if all non-neutral directions are the same
            first_direction = non_neutral[0]
            consistent = all(d == first_direction for d in non_neutral)
            
            if consistent:
                return 1.0  # Perfect consistency
            else:
                return 0.5  # Mixed signals
                
        except Exception as e:
            self.logger.error(f"Failed to calculate consistency factor: {e}")
            return 0.5
    
    def _calculate_magnitude_factor(self, global_signals: Dict[str, Any]) -> float:
        """Calculate strength based on magnitude of global moves."""
        try:
            # Get percentage changes
            sgx_change = abs(global_signals.get('sgx_change_pct', 0))
            dow_change = abs(global_signals.get('dow_change_pct', 0))
            usd_inr_change = abs(global_signals.get('usd_inr_change_pct', 0))
            crude_change = abs(global_signals.get('crude_change_pct', 0))
            
            changes = [sgx_change, dow_change, usd_inr_change, crude_change]
            
            # Calculate average magnitude
            avg_magnitude = sum(changes) / len(changes)
            
            if avg_magnitude > 2.0:
                return 1.0  # Very strong global moves
            elif avg_magnitude > 1.0:
                return 0.8  # Strong global moves
            elif avg_magnitude > 0.5:
                return 0.6  # Moderate global moves
            elif avg_magnitude > 0.2:
                return 0.4  # Weak global moves
            else:
                return 0.2  # Minimal global moves
                
        except Exception as e:
            self.logger.error(f"Failed to calculate magnitude factor: {e}")
            return 0.5
    
    def _calculate_time_factor(self) -> float:
        """Calculate time factor for global signals."""
        try:
            from utils.time_utils import market_time
            
            current_time = datetime.now().time()
            
            # Global signals are most reliable pre-market
            market_open = market_time.parse_time(self.config.get('trading_hours', {}).get('market_open', '09:15'))
            
            if current_time < market_open:
                return 1.0  # Pre-market - highest reliability
            elif current_time < time(10, 0):
                return 0.8  # First hour - good reliability
            elif current_time < time(12, 0):
                return 0.6  # Mid-morning - moderate reliability
            else:
                return 0.4  # Afternoon - lower reliability
                
        except Exception as e:
            self.logger.error(f"Failed to calculate time factor: {e}")
            return 0.6
    
    def _calculate_local_confirmation(self, candle_data: Dict[str, Any], signal_data: Dict[str, Any]) -> float:
        """Calculate local market confirmation of global signal."""
        try:
            global_direction = signal_data.get('direction', '')
            local_price_change = candle_data.get('price_change', 0)
            
            if global_direction == 'bullish':
                # Global bullish should align with local price rise
                if local_price_change > 0.005:  # > 0.5% rise
                    return 1.0  # Strong confirmation
                elif local_price_change > 0.002:  # > 0.2% rise
                    return 0.8  # Good confirmation
                elif local_price_change > 0:
                    return 0.6  # Weak confirmation
                else:
                    return 0.3  # No confirmation or divergence
            
            else:  # bearish
                # Global bearish should align with local price fall
                if local_price_change < -0.005:  # > 0.5% fall
                    return 1.0  # Strong confirmation
                elif local_price_change < -0.002:  # > 0.2% fall
                    return 0.8  # Good confirmation
                elif local_price_change < 0:
                    return 0.6  # Weak confirmation
                else:
                    return 0.3  # No confirmation or divergence
                
        except Exception as e:
            self.logger.error(f"Failed to calculate local confirmation: {e}")
            return 0.5
    
    def _calculate_volatility_factor(self, candle_data: Dict[str, Any]) -> float:
        """Calculate volatility factor for global signals."""
        try:
            # Global signals work better in certain volatility regimes
            vix = self.data_manager.get_india_vix()
            
            if vix > 25:
                return 0.8  # High volatility - global signals more reliable
            elif vix > 18:
                return 1.0  # Normal volatility - optimal
            elif vix > 12:
                return 0.6  # Low volatility - less reliable
            else:
                return 0.4  # Very low volatility - least reliable
                
        except Exception as e:
            self.logger.error(f"Failed to calculate volatility factor: {e}")
            return 0.7
    
    def _get_factor_weight(self, factor_name: str) -> float:
        """Get weight for global-specific factors."""
        global_weights = {
            'alignment': 0.35,
            'consistency': 0.25,
            'magnitude': 0.20,
            'time': 0.10,
            'local': 0.05,
            'volatility': 0.05
        }
        
        return global_weights.get(factor_name, 0.1)
