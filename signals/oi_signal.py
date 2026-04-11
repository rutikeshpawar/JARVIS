"""
OI (Open Interest) direction signal generator for JARVIS Nifty 50 Options AI.

Detects OI shifts that confirm market direction.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Dict, Any

from signals.base_signal import BaseSignalGenerator, Signal
from indicators.options_data import calculate_oi_change_ratio
from utils.logger import get_logger

logger = get_logger(__name__)


class OIDirectionSignal(BaseSignalGenerator):
    """OI direction signal generator."""
    
    def _is_used_by_strategy(self, strategy_name: str, strategy_config: Dict[str, Any]) -> bool:
        """Check if this signal is used by the given strategy."""
        required_signals = strategy_config.get('signals_required', [])
        return 'oi_direction_confirm' in required_signals
    
    def _validate_signal_specific(self, signal: Signal) -> bool:
        """Signal-specific validation for OI direction."""
        try:
            # Check if metadata contains required OI information
            metadata = signal.metadata
            
            required_fields = ['pe_ce_ratio', 'total_pe_change', 'total_ce_change', 'oi_bullish_bias']
            for field in required_fields:
                if field not in metadata:
                    self.logger.error(f"Missing required OI field: {field}")
                    return False
            
            # Validate OI ratio is reasonable
            pe_ce_ratio = metadata.get('pe_ce_ratio', 1.0)
            if pe_ce_ratio <= 0 or pe_ce_ratio > 10:
                self.logger.warning(f"Unusual PE/CE ratio: {pe_ce_ratio:.2f}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"OI signal validation failed: {e}")
            return False
    
    def generate(self, candle_data: Dict[str, Any], option_chain: Dict[str, Any]) -> Optional[Signal]:
        """
        Generate OI direction signal.
        
        Args:
            candle_data: Current candle data with indicators
            option_chain: Current option chain data
        
        Returns:
            OI direction signal or None
        """
        try:
            current_time = datetime.now()
            
            # Session validation - block signals outside market hours
            if not self._validate_session(current_time, 'oi_direction'):
                return None
            
            # Calculate OI change ratio
            oi_analysis = calculate_oi_change_ratio(option_chain)
            
            if not oi_analysis:
                return None
            
            # Determine signal direction
            direction = self._determine_oi_direction(oi_analysis)
            
            if direction == 'neutral':
                return None
            
            # Calculate signal strength
            strength = self._calculate_oi_strength(oi_analysis, candle_data)
            
            # Create signal
            signal = Signal(
                direction=direction,
                strength=strength,
                source='oi_direction_confirm',
                timestamp=current_time,
                metadata={
                    **self.get_signal_metadata(candle_data, option_chain),
                    **oi_analysis
                }
            )
            
            return signal
            
        except Exception as e:
            self.logger.error(f"Failed to generate OI signal: {e}")
            return None
    
    def _determine_oi_direction(self, oi_analysis: Dict[str, float]) -> str:
        """
        Determine market direction based on OI changes.
        
        Args:
            oi_analysis: OI analysis data
        
        Returns:
            Direction: 'bullish', 'bearish', or 'neutral'
        """
        try:
            # Get minimum ratio from config
            entry_params = self.strategy_params.get('entry', {})
            min_ratio = entry_params.get('oi_change_ratio_min', 1.2)
            
            pe_ce_ratio = oi_analysis.get('pe_ce_ratio', 1.0)
            pe_bullish_bias = oi_analysis.get('pe_bullish_bias', False)
            ce_bullish_bias = oi_analysis.get('ce_bullish_bias', False)
            
            # Strong bullish bias: PE change significantly > CE change
            if pe_ce_ratio >= min_ratio and pe_bullish_bias:
                return 'bullish'
            
            # Strong bearish bias: CE change significantly > PE change
            elif pe_ce_ratio <= (1 / min_ratio) and ce_bullish_bias:
                return 'bearish'
            
            # Weak or conflicting signals
            else:
                return 'neutral'
                
        except Exception as e:
            self.logger.error(f"Failed to determine OI direction: {e}")
            return 'neutral'
    
    def _calculate_oi_strength(self, oi_analysis: Dict[str, float], candle_data: Dict[str, Any]) -> float:
        """
        Calculate OI signal strength.
        
        Args:
            oi_analysis: OI analysis data
            candle_data: Current candle data
        
        Returns:
            Signal strength (0-100)
        """
        try:
            factors = {}
            
            # OI ratio strength factor
            pe_ce_ratio = oi_analysis.get('pe_ce_ratio', 1.0)
            ratio_strength = self._calculate_ratio_strength(pe_ce_ratio)
            factors['oi_ratio'] = ratio_strength
            
            # OI change magnitude factor
            total_pe_change = abs(oi_analysis.get('total_pe_change', 0))
            total_ce_change = abs(oi_analysis.get('total_ce_change', 0))
            magnitude_factor = self._calculate_magnitude_factor(total_pe_change, total_ce_change)
            factors['magnitude'] = magnitude_factor
            
            # Consistency factor (direction consistency across strikes)
            consistency_factor = self._calculate_consistency_factor(oi_analysis)
            factors['consistency'] = consistency_factor
            
            # Volume confirmation factor
            volume_factor = self._calculate_volume_confirmation(candle_data)
            factors['volume'] = volume_factor
            
            # Price alignment factor
            price_alignment = self._calculate_price_alignment(oi_analysis, candle_data)
            factors['price_alignment'] = price_alignment
            
            return self.calculate_signal_strength(factors)
            
        except Exception as e:
            self.logger.error(f"Failed to calculate OI strength: {e}")
            return 50.0
    
    def _calculate_ratio_strength(self, pe_ce_ratio: float) -> float:
        """Calculate strength based on PE/CE ratio."""
        try:
            # Get minimum ratio from config
            entry_params = self.strategy_params.get('entry', {})
            min_ratio = entry_params.get('oi_change_ratio_min', 1.2)
            
            if pe_ce_ratio >= min_ratio * 2:
                return 1.0  # Very strong bullish bias
            elif pe_ce_ratio >= min_ratio * 1.5:
                return 0.85  # Strong bullish bias
            elif pe_ce_ratio >= min_ratio:
                return 0.7  # Moderate bullish bias
            elif pe_ce_ratio <= 1 / (min_ratio * 2):
                return 1.0  # Very strong bearish bias
            elif pe_ce_ratio <= 1 / (min_ratio * 1.5):
                return 0.85  # Strong bearish bias
            elif pe_ce_ratio <= 1 / min_ratio:
                return 0.7  # Moderate bearish bias
            else:
                return 0.3  # Weak or neutral bias
                
        except Exception as e:
            self.logger.error(f"Failed to calculate ratio strength: {e}")
            return 0.5
    
    def _calculate_magnitude_factor(self, total_pe_change: float, total_ce_change: float) -> float:
        """Calculate strength based on magnitude of OI changes."""
        try:
            total_change = total_pe_change + total_ce_change
            
            if total_change > 10000000:  # > 1 crore total change
                return 1.0  # Very high activity
            elif total_change > 5000000:  # > 50 lakh total change
                return 0.8  # High activity
            elif total_change > 2000000:  # > 20 lakh total change
                return 0.6  # Moderate activity
            elif total_change > 500000:  # > 5 lakh total change
                return 0.4  # Low activity
            else:
                return 0.2  # Very low activity
                
        except Exception as e:
            self.logger.error(f"Failed to calculate magnitude factor: {e}")
            return 0.5
    
    def _calculate_consistency_factor(self, oi_analysis: Dict[str, float]) -> float:
        """Calculate consistency of OI direction across strikes."""
        try:
            # This would analyze OI changes at different strikes
            # For now, use a simplified approach based on bias consistency
            
            pe_bullish_bias = oi_analysis.get('pe_bullish_bias', False)
            ce_bullish_bias = oi_analysis.get('ce_bullish_bias', False)
            
            # Strong consistency: clear directional bias
            if pe_bullish_bias and not ce_bullish_bias:
                return 0.9  # Consistent bullish bias
            elif ce_bullish_bias and not pe_bullish_bias:
                return 0.9  # Consistent bearish bias
            elif not pe_bullish_bias and not ce_bullish_bias:
                return 0.3  # No clear bias
            else:
                return 0.5  # Mixed signals
                
        except Exception as e:
            self.logger.error(f"Failed to calculate consistency factor: {e}")
            return 0.5
    
    def _calculate_volume_confirmation(self, candle_data: Dict[str, Any]) -> float:
        """Calculate volume confirmation for OI changes."""
        try:
            current_volume = candle_data.get('volume', 0)
            volume_avg = candle_data.get('volume_sma_20', current_volume)
            
            if volume_avg == 0:
                return 0.5
            
            volume_ratio = current_volume / volume_avg
            
            if volume_ratio >= 2.0:
                return 1.0  # Very strong volume
            elif volume_ratio >= 1.5:
                return 0.8  # Strong volume
            elif volume_ratio >= 1.2:
                return 0.6  # Moderate volume
            elif volume_ratio >= 1.0:
                return 0.4  # Normal volume
            else:
                return 0.2  # Low volume
                
        except Exception as e:
            self.logger.error(f"Failed to calculate volume confirmation: {e}")
            return 0.5
    
    def _calculate_price_alignment(self, oi_analysis: Dict[str, float], candle_data: Dict[str, Any]) -> float:
        """Calculate alignment between OI changes and price movement."""
        try:
            price_change = candle_data.get('price_change', 0)
            pe_bullish_bias = oi_analysis.get('pe_bullish_bias', False)
            ce_bullish_bias = oi_analysis.get('ce_bullish_bias', False)
            
            # Bullish OI (PE buildup) should align with price increase
            if pe_bullish_bias and price_change > 0:
                if price_change > 0.005:  # > 0.5% increase
                    return 1.0  # Strong alignment
                elif price_change > 0.002:  # > 0.2% increase
                    return 0.8  # Good alignment
                else:
                    return 0.6  # Weak alignment
            
            # Bearish OI (CE buildup) should align with price decrease
            elif ce_bullish_bias and price_change < 0:
                if price_change < -0.005:  # > 0.5% decrease
                    return 1.0  # Strong alignment
                elif price_change < -0.002:  # > 0.2% decrease
                    return 0.8  # Good alignment
                else:
                    return 0.6  # Weak alignment
            
            # Misalignment
            elif pe_bullish_bias and price_change < 0:
                return 0.3  # Bearish price with bullish OI
            elif ce_bullish_bias and price_change > 0:
                return 0.3  # Bullish price with bearish OI
            else:
                return 0.5  # Neutral
                
        except Exception as e:
            self.logger.error(f"Failed to calculate price alignment: {e}")
            return 0.5
    
    def _get_factor_weight(self, factor_name: str) -> float:
        """Get weight for OI-specific factors."""
        oi_weights = {
            'oi_ratio': 0.35,
            'magnitude': 0.25,
            'consistency': 0.20,
            'volume': 0.10,
            'price_alignment': 0.10
        }
        
        return oi_weights.get(factor_name, 0.1)
