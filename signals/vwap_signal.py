"""
VWAP bounce signal generator for JARVIS Nifty 50 Options AI.

Detects VWAP bounces and rejections for mean reversion trading.
"""
from __future__ import annotations

from datetime import datetime, time
from typing import Optional, Dict, Any

from signals.base_signal import BaseSignalGenerator, Signal
from utils.logger import get_logger
from utils.time_utils import market_time

logger = get_logger(__name__)


class VWAPBounceSignal(BaseSignalGenerator):
    """VWAP bounce signal generator."""
    
    def _is_used_by_strategy(self, strategy_name: str, strategy_config: Dict[str, Any]) -> bool:
        """Check if this signal is used by the given strategy."""
        required_signals = strategy_config.get('signals_required', [])
        return 'vwap_bounce' in required_signals
    
    def _validate_signal_specific(self, signal: Signal) -> bool:
        """Signal-specific validation for VWAP bounce."""
        try:
            # Check if metadata contains required VWAP information
            metadata = signal.metadata
            
            required_fields = ['vwap_value', 'touch_distance_pct', 'vwap_slope', 'bounce_type']
            for field in required_fields:
                if field not in metadata:
                    self.logger.error(f"Missing required VWAP field: {field}")
                    return False
            
            # Validate VWAP slope is not too flat
            vwap_slope = metadata.get('vwap_slope', 0)
            if abs(vwap_slope) < 0.01:
                self.logger.warning(f"VWAP too flat: {vwap_slope:.4f}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"VWAP signal validation failed: {e}")
            return False
    
    def generate(self, candle_data: Dict[str, Any], option_chain: Dict[str, Any]) -> Optional[Signal]:
        """
        Generate VWAP bounce signal.
        
        Args:
            candle_data: Current candle data with indicators
            option_chain: Current option chain data
        
        Returns:
            VWAP bounce signal or None
        """
        try:
            current_time = candle_data.get('timestamp', datetime.now())
            print(f"[VWAP FLOW] start time={current_time}")
            
            # Session validation - block signals outside market hours
            if not self._validate_session(current_time, 'vwap_bounce'):
                print(f"[VWAP FLOW] session validation failed")
                return None
            
            # Check if we're in VWAP window
            if not self._is_in_vwap_window(current_time):
                print(f"[VWAP FLOW] vwap window check failed")
                return None
            
            # Get VWAP data
            vwap_data = self._analyze_vwap(candle_data)
            print(f"[VWAP DEBUG] valid={vwap_data.get('valid')} reason={vwap_data.get('reason')} vwap={candle_data.get('vwap')} close={candle_data.get('close')}")
            if not vwap_data['valid']:
                return None
            
            # Check for VWAP touch/bounce
            current_high = candle_data.get('high', 0)
            current_low = candle_data.get('low', 0)
            print(f"[VWAP RANGE] low={current_low} high={current_high} vwap={vwap_data['vwap_value']} touch={current_low <= vwap_data['vwap_value'] <= current_high}")
            bounce = self._detect_vwap_bounce(candle_data, vwap_data)
            print(f"[VWAP BOUNCE] detected={bounce['detected']} reason={bounce.get('reason', 'N/A')}")
            if not bounce['detected']:
                return None
            
            # Calculate signal strength
            strength = self._calculate_vwap_strength(candle_data, vwap_data, bounce)
            
            # Create signal
            signal = Signal(
                direction=bounce['direction'],
                strength=strength,
                source='vwap_bounce',
                timestamp=current_time,
                metadata={
                    **self.get_signal_metadata(candle_data, option_chain),
                    **vwap_data,
                    **bounce
                }
            )
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Failed to generate VWAP signal: {e}")
            return None
    
    def _is_in_vwap_window(self, current_time: datetime) -> bool:
        """Check if current time is within VWAP trading window."""
        try:
            vwap_start = market_time.parse_time(self.config.get('trading_hours', {}).get('vwap_window_start', '10:00'))  # Extended from 10:30
            vwap_end = market_time.parse_time(self.config.get('trading_hours', {}).get('vwap_window_end', '15:00'))      # Extended to 15:00
            
            current_time_only = current_time.time()
            
            return vwap_start <= current_time_only <= vwap_end
            
        except Exception as e:
            self.logger.error(f"Failed to check VWAP window: {e}")
            return False
    
    def _analyze_vwap(self, candle_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze VWAP characteristics.
        
        Args:
            candle_data: Current candle data
        
        Returns:
            VWAP analysis data
        """
        try:
            current_price = candle_data.get('close', 0)
            current_vwap = candle_data.get('vwap', 0)
            
            if current_vwap == 0:
                return {'valid': False, 'reason': 'VWAP not available'}
            
            # Calculate distance from VWAP
            vwap_distance = current_price - current_vwap
            vwap_distance_pct = (vwap_distance / current_vwap) * 100
            
            # Calculate VWAP slope (using recent candles)
            vwap_slope = self._calculate_vwap_slope(candle_data)
            
            # Determine VWAP trend
            vwap_trend = 'up' if vwap_slope > 0.01 else 'down' if vwap_slope < -0.01 else 'flat'
            
            # Check if VWAP is too flat (force disabled for more signals)
            # filters = self.strategy_params.get('filters', {})
            # skip_if_flat = filters.get('skip_if_vwap_flat', False)
            # Force disable flat filter to generate more signals
            skip_if_flat = False
            
            if skip_if_flat and abs(vwap_slope) < 0.01:
                return {'valid': False, 'reason': 'VWAP too flat'}
            
            return {
                'valid': True,
                'vwap_value': current_vwap,
                'vwap_distance': vwap_distance,
                'vwap_distance_pct': vwap_distance_pct,
                'vwap_slope': vwap_slope,
                'vwap_trend': vwap_trend,
                'current_price': current_price
            }
            
        except Exception as e:
            self.logger.error(f"Failed to analyze VWAP: {e}")
            return {'valid': False, 'reason': str(e)}
    
    def _calculate_vwap_slope(self, candle_data: Dict[str, Any]) -> float:
        """Calculate VWAP slope over recent period."""
        try:
            # Real slope = difference between current
            # and previous VWAP values
            current_vwap = candle_data.get('vwap', 0)
            prev_vwap = candle_data.get('prev_vwap', current_vwap)
            
            if prev_vwap == 0:
                return 0.0
            
            slope = (current_vwap - prev_vwap) / prev_vwap * 100
            return round(slope, 4)
            
        except Exception as e:
            self.logger.error(f"Failed to calculate VWAP slope: {e}")
            return 0.0
    
    def _detect_vwap_bounce(self, candle_data: Dict[str, Any], vwap_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Detect VWAP bounce or rejection.
        
        Args:
            candle_data: Current candle data
            vwap_data: VWAP analysis data
        
        Returns:
            Bounce detection data
        """
        try:
            if not vwap_data['valid']:
                return {'detected': False}
            
            current_price = candle_data.get('close', 0)
            current_high = candle_data.get('high', current_price)
            current_low = candle_data.get('low', current_price)
            vwap_value = vwap_data['vwap_value']
            vwap_trend = vwap_data['vwap_trend']
            
            # Get touch tolerance from config
            entry_params = self.strategy_params.get('entry', {})
            tolerance_pct = entry_params.get('vwap_touch_tolerance_pct', 0.5)  # Reduced from 1.0% to 0.5%
            print(f"[VWAP TOLERANCE] pct={tolerance_pct}% calc={vwap_value} * ({tolerance_pct}/100) = {vwap_value * (tolerance_pct / 100)}")
            
            touch_distance = vwap_value * (tolerance_pct / 100)
            
            # Check for VWAP touch (including proximity)
            touched_vwap = False
            if current_low <= vwap_value <= current_high:
                touched_vwap = True
                print(f"[VWAP TOUCH] direct touch detected")
            else:
                # Check if price is within tolerance of VWAP
                price_dist = abs(current_price - vwap_value)
                high_dist = abs(current_high - vwap_value)
                low_dist = abs(current_low - vwap_value)
                print(f"[VWAP PROXIMITY] price_dist={price_dist} high_dist={high_dist} low_dist={low_dist} tolerance={touch_distance}")
                if price_dist <= touch_distance:
                    touched_vwap = True
                    print(f"[VWAP TOUCH] price proximity detected")
                elif high_dist <= touch_distance:
                    touched_vwap = True
                    print(f"[VWAP TOUCH] high proximity detected")
                elif low_dist <= touch_distance:
                    touched_vwap = True
                    print(f"[VWAP TOUCH] low proximity detected")
            
            if not touched_vwap:
                return {'detected': False}
            
            # Simplified bounce detection - less restrictive
            print(f"[VWAP TREND] trend={vwap_trend} current_price={current_price} vwap={vwap_value}")
            
            # Simple logic: if price touched VWAP, determine direction by price position
            if current_price > vwap_value:
                # Price above VWAP - bullish signal
                print(f"[VWAP BOUNCE TYPE] price above VWAP - bullish")
                return {
                    'detected': True,
                    'direction': 'bullish',
                    'bounce_type': 'above_vwap',
                    'bounce_price': vwap_value,
                    'vwap_trend': vwap_trend,
                    'touch_distance_pct': abs((current_price - vwap_value) / vwap_value * 100)
                }
            elif current_price < vwap_value:
                # Price below VWAP - bearish signal
                print(f"[VWAP BOUNCE TYPE] price below VWAP - bearish")
                return {
                    'detected': True,
                    'direction': 'bearish',
                    'bounce_type': 'below_vwap',
                    'bounce_price': vwap_value,
                    'vwap_trend': vwap_trend,
                    'touch_distance_pct': abs((current_price - vwap_value) / vwap_value * 100)
                }
            else:
                print(f"[VWAP BOUNCE TYPE] price exactly at VWAP - no clear direction")
                return {'detected': False}
            
        except Exception as e:
            self.logger.error(f"Failed to detect VWAP bounce: {e}")
            return {'detected': False}
    
    def _calculate_vwap_strength(self, candle_data: Dict[str, Any], vwap_data: Dict[str, Any], 
                                bounce: Dict[str, Any]) -> float:
        """
        Calculate VWAP bounce signal strength.
        
        Args:
            candle_data: Current candle data
            vwap_data: VWAP analysis data
            bounce: Bounce detection data
        
        Returns:
            Signal strength (0-100)
        """
        try:
            factors = {}
            
            # VWAP trend strength factor
            vwap_slope = vwap_data.get('vwap_slope', 0)
            trend_strength = min(abs(vwap_slope) * 100, 1.0)
            factors['trend'] = trend_strength
            
            # Touch precision factor
            touch_distance = bounce.get('touch_distance_pct', 1.0)
            entry_params = self.strategy_params.get('entry', {})
            tolerance_pct = entry_params.get('vwap_touch_tolerance_pct', 0.1)
            
            if touch_distance <= tolerance_pct:
                precision_factor = 1.0
            elif touch_distance <= tolerance_pct * 2:
                precision_factor = 0.8
            else:
                precision_factor = 0.6
            
            factors['precision'] = precision_factor
            
            # Volume confirmation factor
            volume_factor = self._calculate_volume_factor(candle_data)
            factors['volume'] = volume_factor
            
            # RSI confirmation factor
            rsi_factor = self._calculate_rsi_confirmation(candle_data, bounce['direction'])
            factors['rsi'] = rsi_factor
            
            # Price action factor
            price_action_factor = self._calculate_price_action_factor(candle_data, bounce)
            factors['price_action'] = price_action_factor
            
            # Time factor (avoid lunch hour)
            time_factor = self._calculate_time_factor()
            factors['time'] = time_factor
            
            return self.calculate_signal_strength(factors)
            
        except Exception as e:
            self.logger.error(f"Failed to calculate VWAP strength: {e}")
            return 50.0
    
    def _calculate_volume_factor(self, candle_data: Dict[str, Any]) -> float:
        """Calculate volume confirmation for VWAP bounce."""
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
    
    def _calculate_rsi_confirmation(self, candle_data: Dict[str, Any], direction: str) -> float:
        """Calculate RSI confirmation for VWAP bounce."""
        try:
            rsi = candle_data.get('rsi', 50)
            entry_params = self.strategy_params.get('entry', {})
            
            if direction == 'bullish':
                bullish_range = entry_params.get('rsi_bullish_range', [45, 65])
                min_rsi, max_rsi = bullish_range
                
                if min_rsi <= rsi <= max_rsi:
                    return 1.0  # Perfect RSI for bullish bounce
                elif 40 <= rsi <= 70:
                    return 0.8  # Good RSI
                elif 30 <= rsi <= 80:
                    return 0.6  # Acceptable RSI
                else:
                    return 0.3  # Poor RSI (oversold/overbought)
            
            else:  # bearish
                bearish_range = entry_params.get('rsi_bearish_range', [35, 55])
                min_rsi, max_rsi = bearish_range
                
                if min_rsi <= rsi <= max_rsi:
                    return 1.0  # Perfect RSI for bearish bounce
                elif 30 <= rsi <= 60:
                    return 0.8  # Good RSI
                elif 20 <= rsi <= 70:
                    return 0.6  # Acceptable RSI
                else:
                    return 0.3  # Poor RSI
                
        except Exception as e:
            self.logger.error(f"Failed to calculate RSI confirmation: {e}")
            return 0.5
    
    def _calculate_price_action_factor(self, candle_data: Dict[str, Any], bounce: Dict[str, Any]) -> float:
        """Calculate price action factor for VWAP bounce."""
        try:
            bounce_type = bounce.get('bounce_type', '')
            current_close = candle_data.get('close', 0)
            current_high = candle_data.get('high', current_close)
            current_low = candle_data.get('low', current_close)
            
            if bounce_type == 'support_bounce':
                # Strong bounce: close significantly above VWAP
                vwap_value = bounce.get('vwap_value', current_close)
                bounce_strength = (current_close - vwap_value) / vwap_value * 100
                
                if bounce_strength > 0.3:
                    return 1.0  # Strong bounce
                elif bounce_strength > 0.15:
                    return 0.8  # Good bounce
                elif bounce_strength > 0.05:
                    return 0.6  # Weak bounce
                else:
                    return 0.3  # Very weak bounce
            
            elif bounce_type == 'resistance_rejection':
                # Strong rejection: close significantly below VWAP
                vwap_value = bounce.get('vwap_value', current_close)
                rejection_strength = (vwap_value - current_close) / vwap_value * 100
                
                if rejection_strength > 0.3:
                    return 1.0  # Strong rejection
                elif rejection_strength > 0.15:
                    return 0.8  # Good rejection
                elif rejection_strength > 0.05:
                    return 0.6  # Weak rejection
                else:
                    return 0.3  # Very weak rejection
            
            return 0.5
            
        except Exception as e:
            self.logger.error(f"Failed to calculate price action factor: {e}")
            return 0.5
    
    def _calculate_time_factor(self) -> float:
        """Calculate time factor (avoid lunch hour)."""
        try:
            current_time = datetime.now().time()
            
            # Get lunch dead zone from config
            lunch_start = market_time.parse_time(self.config.get('trading_hours', {}).get('lunch_dead_zone_start', '12:00'))
            lunch_end = market_time.parse_time(self.config.get('trading_hours', {}).get('lunch_dead_zone_end', '13:00'))
            
            # Skip lunch hour
            if lunch_start <= current_time <= lunch_end:
                return 0.0
            
            # Prefer morning or late afternoon
            morning_end = time(11, 30)
            afternoon_start = time(14, 0)
            
            if current_time <= morning_end:
                return 1.0  # Morning preferred
            elif current_time >= afternoon_start:
                return 0.8  # Afternoon acceptable
            else:
                return 0.6  # Mid-day less preferred
                
        except Exception as e:
            self.logger.error(f"Failed to calculate time factor: {e}")
            return 0.7
    
    def _get_factor_weight(self, factor_name: str) -> float:
        """Get weight for VWAP-specific factors."""
        vwap_weights = {
            'trend': 0.25,
            'precision': 0.20,
            'volume': 0.20,
            'rsi': 0.15,
            'price_action': 0.10,
            'time': 0.10
        }
        
        return vwap_weights.get(factor_name, 0.1)
