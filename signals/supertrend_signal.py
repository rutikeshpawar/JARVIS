"""
Supertrend flip signal generator for JARVIS Nifty 50 Options AI.

Detects Supertrend direction changes for trend following.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Dict, Any

from signals.base_signal import BaseSignalGenerator, Signal
from utils.logger import get_logger

logger = get_logger(__name__)


class SupertrendFlipSignal(BaseSignalGenerator):
    """Supertrend flip signal generator."""
    
    def _is_used_by_strategy(self, strategy_name: str, strategy_config: Dict[str, Any]) -> bool:
        """Check if this signal is used by the given strategy."""
        required_signals = strategy_config.get('signals_required', [])
        return 'supertrend_flip' in required_signals
    
    def _validate_signal_specific(self, signal: Signal) -> bool:
        """Signal-specific validation for Supertrend flip."""
        try:
            # Check if metadata contains required Supertrend information
            metadata = signal.metadata
            
            required_fields = ['supertrend_value', 'previous_direction', 'current_direction', 'flip_strength']
            for field in required_fields:
                if field not in metadata:
                    self.logger.error(f"Missing required Supertrend field: {field}")
                    return False
            
            # Validate ADX confirmation
            adx_value = metadata.get('adx_value', 0)
            entry_params = self.strategy_params.get('entry', {})
            min_adx = entry_params.get('adx_min', 15)  # Reduced from 20 to 15
            
            if adx_value < min_adx:
                self.logger.warning(f"ADX too low for trend: {adx_value:.1f} < {min_adx}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Supertrend signal validation failed: {e}")
            return False
    
    def generate(self, candle_data: Dict[str, Any], option_chain: Dict[str, Any]) -> Optional[Signal]:
        """
        Generate Supertrend flip signal.
        
        Args:
            candle_data: Current candle data with indicators
            option_chain: Current option chain data
        
        Returns:
            Supertrend flip signal or None
        """
        try:
            current_time = candle_data.get('timestamp', datetime.now())
            print(f"[SUPERTREND FLOW] start time={current_time}")
            
            # Session validation - block signals outside market hours
            if not self._validate_session(current_time, 'supertrend_flip'):
                print(f"[SUPERTREND FLOW] session validation failed")
                return None
            
            # Get Supertrend data
            supertrend_data = self._analyze_supertrend(candle_data)
            print(f"[SUPERTREND DEBUG] valid={supertrend_data.get('valid')} reason={supertrend_data.get('reason')} st={candle_data.get('supertrend')} dir={candle_data.get('supertrend_direction')} prev_dir={candle_data.get('prev_supertrend_direction')}")
            if not supertrend_data['valid']:
                return None
            
            # Check for Supertrend flip OR use current direction
            flip = self._detect_supertrend_flip(candle_data, supertrend_data)
            
            # If no flip, use current direction as trend following signal
            if not flip['detected']:
                current_direction = supertrend_data['current_direction']
                if current_direction == 1:
                    # Add EMA confirmation for bullish entries
                    ema9 = float(candle_data.get('ema9', 0))
                    ema21 = float(candle_data.get('ema21', 0))
                    if ema9 <= ema21:  # Bullish filter: require EMA9 > EMA21
                        return None
                    direction = 'bullish'
                    signal_type = 'trend_following_bullish'
                elif current_direction == -1:
                    direction = 'bearish'
                    signal_type = 'trend_following_bearish'
                else:
                    return None
                
                # Calculate signal strength for trend following
                strength = self._calculate_supertrend_strength(candle_data, supertrend_data, {
                    'detected': True,
                    'direction': direction,
                    'flip_type': signal_type,
                    'flip_strength': 0.5  # Moderate strength for trend following
                })
                
                # Create signal
                signal = Signal(
                    direction=direction,
                    strength=strength,
                    source='supertrend_trend',
                    timestamp=current_time,
                    metadata={
                        **self.get_signal_metadata(candle_data, option_chain),
                        **supertrend_data,
                        'signal_type': signal_type,
                        'trend_following': True
                    }
                )
            else:
                # Use flip signal
                strength = self._calculate_supertrend_strength(candle_data, supertrend_data, flip)
                
                # Create signal
                signal = Signal(
                    direction=flip['direction'],
                    strength=strength,
                    source='supertrend_flip',
                    timestamp=current_time,
                    metadata={
                        **self.get_signal_metadata(candle_data, option_chain),
                        **supertrend_data,
                        **flip
                    }
                )
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Failed to generate Supertrend signal: {e}")
            return None
    
    def _analyze_supertrend(self, candle_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze Supertrend characteristics.
        
        Args:
            candle_data: Current candle data
        
        Returns:
            Supertrend analysis data
        """
        try:
            current_supertrend = candle_data.get('supertrend', 0)
            current_direction = candle_data.get('supertrend_direction', 0)
            current_adx = candle_data.get('adx', 0)
            
            if current_supertrend == 0:
                return {'valid': False, 'reason': 'Supertrend not available'}
            
            # Get previous Supertrend values (would need historical data)
            # For now, simulate with current data
            previous_direction = self._get_previous_direction(candle_data)
            
            return {
                'valid': True,
                'supertrend_value': current_supertrend,
                'current_direction': current_direction,
                'previous_direction': previous_direction,
                'adx_value': current_adx,
                'current_price': candle_data.get('close', 0)
            }
            
        except Exception as e:
            self.logger.error(f"Failed to analyze Supertrend: {e}")
            return {'valid': False, 'reason': str(e)}
    
    def _get_previous_direction(self, candle_data: Dict[str, Any]) -> int:
        """Get previous Supertrend direction from real data."""
        try:
            # Use real previous Supertrend direction from backtest engine
            return candle_data.get('prev_supertrend_direction', 0)
                
        except Exception as e:
            self.logger.error(f"Failed to get previous direction: {e}")
            return 0
    
    def _detect_supertrend_flip(self, candle_data: Dict[str, Any], supertrend_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Detect Supertrend direction flip.
        
        Args:
            candle_data: Current candle data
            supertrend_data: Supertrend analysis data
        
        Returns:
            Flip detection data
        """
        try:
            if not supertrend_data['valid']:
                return {'detected': False}
            
            current_direction = supertrend_data['current_direction']
            previous_direction = supertrend_data['previous_direction']
            
            # Check for flip
            if previous_direction == 0:
                print(f"[SUPERTREND FLIP] no previous direction")
                return {'detected': False}  # No previous direction
            
            if current_direction == previous_direction:
                print(f"[SUPERTREND FLIP] no flip: current={current_direction} prev={previous_direction}")
                return {'detected': False}  # No flip
            
            # Determine flip direction
            if current_direction == 1:
                direction = 'bullish'
                flip_type = 'bearish_to_bullish'
            elif current_direction == -1:
                direction = 'bearish'
                flip_type = 'bullish_to_bearish'
            else:
                return {'detected': False}
            
            # Calculate flip strength
            current_price = float(candle_data.get('close', 0))
            supertrend_value = float(supertrend_data['supertrend_value'])
            flip_strength = abs((current_price - supertrend_value) / supertrend_value) * 100
            
            return {
                'detected': True,
                'direction': direction,
                'flip_type': flip_type,
                'flip_strength': flip_strength,
                'previous_direction': previous_direction,
                'current_direction': current_direction
            }
            
        except Exception as e:
            self.logger.error(f"Failed to detect Supertrend flip: {e}")
            return {'detected': False}
    
    def _calculate_supertrend_strength(self, candle_data: Dict[str, Any], supertrend_data: Dict[str, Any], 
                                     flip: Dict[str, Any]) -> float:
        """
        Calculate Supertrend flip signal strength.
        
        Args:
            candle_data: Current candle data
            supertrend_data: Supertrend analysis data
            flip: Flip detection data
        
        Returns:
            Signal strength (0-100)
        """
        try:
            factors = {}
            
            # ADX strength factor
            adx_data = supertrend_data.get('adx_value', 0)
            if hasattr(adx_data, 'iloc'):
                adx_value = float(adx_data.iloc[-1])
            else:
                adx_value = float(adx_data)
            entry_params = self.strategy_params.get('entry', {})
            min_adx = entry_params.get('adx_min', 15)  # Reduced from 20 to 15
            
            if adx_value >= 40:
                adx_factor = 1.0  # Very strong trend
            elif adx_value >= 30:
                adx_factor = 0.85  # Strong trend
            elif adx_value >= min_adx:
                adx_factor = 0.7  # Moderate trend
            else:
                adx_factor = 0.3  # Weak trend
            
            factors['adx'] = adx_factor
            
            # Flip strength factor
            flip_data = flip.get('flip_strength', 0)
            if hasattr(flip_data, 'iloc'):
                flip_strength = float(flip_data.iloc[-1])
            else:
                flip_strength = float(flip_data)
            if flip_strength > 1.0:
                strength_factor = 1.0  # Very strong flip
            elif flip_strength > 0.5:
                strength_factor = 0.8  # Strong flip
            elif flip_strength > 0.2:
                strength_factor = 0.6  # Moderate flip
            else:
                strength_factor = 0.4  # Weak flip
            
            factors['flip_strength'] = strength_factor
            
            # Volume confirmation factor
            volume_factor = self._calculate_volume_factor(candle_data)
            factors['volume'] = volume_factor
            
            # EMA alignment factor
            ema_factor = self._calculate_ema_alignment(candle_data, flip['direction'])
            factors['ema'] = ema_factor
            
            # RSI factor (avoid extremes)
            rsi_factor = self._calculate_rsi_factor(candle_data)
            factors['rsi'] = rsi_factor
            
            # Price momentum factor
            momentum_factor = self._calculate_momentum_factor(candle_data, flip['direction'])
            factors['momentum'] = momentum_factor
            
            return self.calculate_signal_strength(factors)
            
        except Exception as e:
            self.logger.error(f"Failed to calculate Supertrend strength: {e}")
            return 50.0
    
    def _calculate_volume_factor(self, candle_data: Dict[str, Any]) -> float:
        """Calculate volume confirmation for Supertrend flip."""
        try:
            current_volume = float(candle_data.get('volume', 0))
            volume_avg = float(candle_data.get('volume_sma_20', current_volume))
            
            if volume_avg == 0:
                return 0.5
            
            volume_ratio = current_volume / volume_avg
            
            if volume_ratio >= 2.0:
                return 1.0  # Very strong volume
            elif volume_ratio >= 1.5:
                return 0.85  # Strong volume
            elif volume_ratio >= 1.2:
                return 0.7  # Moderate volume
            elif volume_ratio >= 1.0:
                return 0.5  # Normal volume
            else:
                return 0.3  # Low volume
                
        except Exception as e:
            self.logger.error(f"Failed to calculate volume factor: {e}")
            return 0.5
    
    def _calculate_ema_alignment(self, candle_data: Dict[str, Any], direction: str) -> float:
        """Calculate EMA alignment factor."""
        try:
            ema_9 = float(candle_data.get('ema_9', 0))
            ema_21 = float(candle_data.get('ema_21', 0))
            ema_50 = float(candle_data.get('ema_50', 0))
            current_price = float(candle_data.get('close', 0))
            
            if direction == 'bullish':
                # For bullish flip, price should be above EMAs
                if current_price > ema_9 > ema_21 > ema_50:
                    return 1.0  # Perfect bullish alignment
                elif current_price > ema_9 > ema_21:
                    return 0.8  # Good bullish alignment
                elif current_price > ema_9:
                    return 0.6  # Moderate bullish alignment
                else:
                    return 0.3  # Poor alignment
            
            else:  # bearish
                # For bearish flip, price should be below EMAs
                if current_price < ema_9 < ema_21 < ema_50:
                    return 1.0  # Perfect bearish alignment
                elif current_price < ema_9 < ema_21:
                    return 0.8  # Good bearish alignment
                elif current_price < ema_9:
                    return 0.6  # Moderate bearish alignment
                else:
                    return 0.3  # Poor alignment
                
        except Exception as e:
            self.logger.error(f"Failed to calculate EMA alignment: {e}")
            return 0.5
    
    def _calculate_rsi_factor(self, candle_data: Dict[str, Any]) -> float:
        """Calculate RSI factor (avoid extremes)."""
        try:
            rsi = float(candle_data.get('rsi', 50))
            entry_params = self.strategy_params.get('entry', {})
            rsi_range = entry_params.get('rsi_not_extreme', [30, 70])
            min_rsi, max_rsi = rsi_range
            
            if min_rsi <= rsi <= max_rsi:
                return 1.0  # Perfect RSI range
            elif 25 <= rsi <= 75:
                return 0.8  # Good RSI range
            elif 20 <= rsi <= 80:
                return 0.6  # Acceptable RSI range
            else:
                return 0.3  # Extreme RSI (overbought/oversold)
                
        except Exception as e:
            self.logger.error(f"Failed to calculate RSI factor: {e}")
            return 0.5
    
    def _calculate_momentum_factor(self, candle_data: Dict[str, Any], direction: str) -> float:
        """Calculate price momentum factor."""
        try:
            price_change = float(candle_data.get('price_change', 0))
            
            if direction == 'bullish':
                if price_change > 0.01:  # > 1% increase
                    return 1.0  # Strong bullish momentum
                elif price_change > 0.005:  # > 0.5% increase
                    return 0.8  # Good bullish momentum
                elif price_change > 0.002:  # > 0.2% increase
                    return 0.6  # Moderate bullish momentum
                else:
                    return 0.4  # Weak momentum
            
            else:  # bearish
                if price_change < -0.01:  # > 1% decrease
                    return 1.0  # Strong bearish momentum
                elif price_change < -0.005:  # > 0.5% decrease
                    return 0.8  # Good bearish momentum
                elif price_change < -0.002:  # > 0.2% decrease
                    return 0.6  # Moderate bearish momentum
                else:
                    return 0.4  # Weak momentum
                
        except Exception as e:
            self.logger.error(f"Failed to calculate momentum factor: {e}")
            return 0.5
    
    def _get_factor_weight(self, factor_name: str) -> float:
        """Get weight for Supertrend-specific factors."""
        supertrend_weights = {
            'adx': 0.30,
            'flip_strength': 0.25,
            'volume': 0.20,
            'ema': 0.15,
            'rsi': 0.05,
            'momentum': 0.05
        }
        
        return supertrend_weights.get(factor_name, 0.1)
