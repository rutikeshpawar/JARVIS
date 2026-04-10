"""
Central Pivot Range (CPR) indicator for JARVIS Nifty 50 Options AI.

Calculates CPR levels and determines if CPR is narrow/wide.
"""
from __future__ import annotations

from typing import Dict, Any
import pandas as pd

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


def calculate_cpr(prev_high: float, prev_low: float, prev_close: float) -> Dict[str, Any]:
    """
    Calculate Central Pivot Range (CPR) levels with enhanced logic.
    
    Args:
        prev_high: Previous day's high
        prev_low: Previous day's low
        prev_close: Previous day's close
    
    Returns:
        Dictionary containing CPR levels and analysis
    """
    try:
        # Calculate CPR components
        pivot = (prev_high + prev_low + prev_close) / 3.0
        bc = (prev_high + prev_low) / 2.0
        tc = (pivot - bc) + pivot
        
        # Calculate support and resistance levels
        r1 = (2.0 * pivot) - prev_low
        r2 = pivot + (prev_high - prev_low)
        r3 = prev_high + 2.0 * (pivot - prev_low)
        
        s1 = (2.0 * pivot) - prev_high
        s2 = pivot - (prev_high - prev_low)
        s3 = prev_low - 2.0 * (prev_high - pivot)
        
        # Calculate CPR width and classification (enhanced logic from old implementation)
        cpr_width = abs(tc - bc)
        bias = "BULLISH" if tc > bc else "BEARISH"
        narrow_cpr = cpr_width < 20  # Threshold from old implementation
        
        # Enhanced CPR classification
        cpr_width_pct = (cpr_width / pivot) * 100
        if cpr_width_pct < 0.5:
            cpr_type = 'very_narrow'
        elif cpr_width_pct < 1.0:
            cpr_type = 'narrow'
        elif cpr_width_pct < 2.0:
            cpr_type = 'normal'
        elif cpr_width_pct < 3.0:
            cpr_type = 'wide'
        else:
            cpr_type = 'very_wide'
        
        return {
            'pivot': round(pivot, 2),
            'tc': round(tc, 2),
            'bc': round(bc, 2),
            'r1': round(r1, 2),
            'r2': round(r2, 2),
            'r3': round(r3, 2),
            's1': round(s1, 2),
            's2': round(s2, 2),
            's3': round(s3, 2),
            'cpr_width': round(cpr_width, 2),
            'cpr_width_pct': round(cpr_width_pct, 2),
            'cpr_type': cpr_type,
            'bias': bias.lower(),
            'narrow_cpr': narrow_cpr  # Additional field from old implementation
        }
        
    except Exception as e:
        logger.error(f"Failed to calculate CPR: {e}")
        return {}


def classify_cpr(cpr_width_pct: float, close_price: float) -> str:
    """
    Classify CPR based on width percentage.
    
    Args:
        cpr_width_pct: CPR width as percentage of close price
        close_price: Previous day's close price
    
    Returns:
        CPR type classification
    """
    try:
        # Get thresholds from config
        strategies_config = config.get('strategies', {})
        orb_config = strategies_config.get('orb_oi', {}).get('filters', {})
        
        narrow_max = orb_config.get('skip_if_wide_cpr', True)
        cpr_narrow_max = config.get('trading_hours', {}).get('cpr_narrow_max', 20.0)
        cpr_support_min = config.get('trading_hours', {}).get('cpr_support_min', 35.0)
        cpr_wide_min = config.get('trading_hours', {}).get('cpr_wide_min', 50.0)
        
        if cpr_width_pct <= cpr_narrow_max:
            return 'narrow'
        elif cpr_width_pct <= cpr_support_min:
            return 'normal'
        elif cpr_width_pct <= cpr_wide_min:
            return 'wide'
        else:
            return 'very_wide'
            
    except Exception as e:
        logger.error(f"Failed to classify CPR: {e}")
        return 'unknown'


def analyze_cpr_with_price(current_price: float, cpr_levels: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze current price relative to CPR levels.
    
    Args:
        current_price: Current market price
        cpr_levels: CPR levels from calculate_cpr()
    
    Returns:
        Analysis of price position relative to CPR
    """
    try:
        pivot = cpr_levels.get('pivot', 0)
        tc = cpr_levels.get('tc', 0)
        bc = cpr_levels.get('bc', 0)
        
        if not all([pivot, tc, bc]):
            return {}
        
        # Determine price position
        if current_price > tc:
            price_position = 'above_tc'
        elif current_price > pivot:
            price_position = 'between_tc_pivot'
        elif current_price > bc:
            price_position = 'between_pivot_bc'
        else:
            price_position = 'below_bc'
        
        # Calculate distances
        distance_to_tc = current_price - tc
        distance_to_pivot = current_price - pivot
        distance_to_bc = current_price - bc
        
        # Determine support/resistance levels
        support_levels = []
        resistance_levels = []
        
        if current_price > tc:
            support_levels.extend(['TC', 'Pivot', 'BC'])
        elif current_price > pivot:
            support_levels.extend(['Pivot', 'BC'])
            resistance_levels.append('TC')
        elif current_price > bc:
            support_levels.append('BC')
            resistance_levels.extend(['Pivot', 'TC'])
        else:
            resistance_levels.extend(['BC', 'Pivot', 'TC'])
        
        # CPR strength based on width
        cpr_width_pct = cpr_levels.get('cpr_width_pct', 0)
        if cpr_width_pct <= 0.2:
            cpr_strength = 'very_strong'
        elif cpr_width_pct <= 0.5:
            cpr_strength = 'strong'
        elif cpr_width_pct <= 1.0:
            cpr_strength = 'moderate'
        else:
            cpr_strength = 'weak'
        
        result = {
            'current_price': current_price,
            'price_position': price_position,
            'distance_to_tc': distance_to_tc,
            'distance_to_pivot': distance_to_pivot,
            'distance_to_bc': distance_to_bc,
            'support_levels': support_levels,
            'resistance_levels': resistance_levels,
            'cpr_strength': cpr_strength,
            'in_cpr_range': bc <= current_price <= tc,
            'above_pivot': current_price > pivot,
            'below_pivot': current_price < pivot
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Failed to analyze CPR with price: {e}")
        return {}


def calculate_cpr_targets(cpr_levels: Dict[str, Any], current_price: float) -> Dict[str, Any]:
    """
    Calculate price targets based on CPR levels.
    
    Args:
        cpr_levels: CPR levels from calculate_cpr()
        current_price: Current market price
    
    Returns:
        Target prices based on CPR analysis
    """
    try:
        pivot = cpr_levels.get('pivot', 0)
        tc = cpr_levels.get('tc', 0)
        bc = cpr_levels.get('bc', 0)
        prev_high = cpr_levels.get('prev_high', 0)
        prev_low = cpr_levels.get('prev_low', 0)
        
        if not all([pivot, tc, bc, prev_high, prev_low]):
            return {}
        
        # Calculate standard pivot targets
        r1 = (2 * pivot) - prev_low
        r2 = pivot + (prev_high - prev_low)
        r3 = prev_high + 2 * (pivot - prev_low)
        
        s1 = (2 * pivot) - prev_high
        s2 = pivot - (prev_high - prev_low)
        s3 = prev_low - 2 * (prev_high - pivot)
        
        # Determine which targets are relevant based on current price
        if current_price > pivot:
            # Price above pivot - focus on resistance targets
            relevant_targets = {
                'r1': r1,
                'r2': r2,
                'r3': r3,
                'nearest_resistance': min([t for t in [r1, r2, r3] if t > current_price], default=None)
            }
        else:
            # Price below pivot - focus on support targets
            relevant_targets = {
                's1': s1,
                's2': s2,
                's3': s3,
                'nearest_support': max([t for t in [s1, s2, s3] if t < current_price], default=None)
            }
        
        # Add CPR levels as targets
        cpr_targets = {
            'tc': tc,
            'pivot': pivot,
            'bc': bc
        }
        
        result = {
            'cpr_targets': cpr_targets,
            'pivot_targets': relevant_targets,
            'all_targets': {
                'r1': r1, 'r2': r2, 'r3': r3,
                's1': s1, 's2': s2, 's3': s3,
                'tc': tc, 'pivot': pivot, 'bc': bc
            }
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Failed to calculate CPR targets: {e}")
        return {}


def get_cpr_signals(cpr_analysis: Dict[str, Any], price_analysis: Dict[str, Any]) -> Dict[str, bool]:
    """
    Generate trading signals based on CPR analysis.
    
    Args:
        cpr_analysis: CPR levels and type
        price_analysis: Price position relative to CPR
    
    Returns:
        Dictionary of CPR-based signals
    """
    try:
        signals = {}
        
        # CPR width signals
        cpr_type = cpr_analysis.get('cpr_type', '')
        if cpr_type == 'narrow':
            signals['cpr_narrow'] = True
            signals['breakout_potential'] = True
        elif cpr_type == 'wide':
            signals['cpr_wide'] = True
            signals['range_bound'] = True
        
        # Price position signals
        price_position = price_analysis.get('price_position', '')
        if price_position == 'above_tc':
            signals['price_strong_bullish'] = True
        elif price_position == 'below_bc':
            signals['price_strong_bearish'] = True
        elif price_position == 'between_tc_pivot':
            signals['price_moderately_bullish'] = True
        elif price_position == 'between_pivot_bc':
            signals['price_moderately_bearish'] = True
        
        # CPR bounce signals
        if price_analysis.get('in_cpr_range', False):
            signals['price_in_cpr'] = True
            if cpr_analysis.get('cpr_strength') in ['very_strong', 'strong']:
                signals['strong_cpr_support'] = True
        
        # Pivot cross signals
        if price_analysis.get('above_pivot', False):
            signals['above_pivot'] = True
        else:
            signals['below_pivot'] = True
        
        return signals
        
    except Exception as e:
        logger.error(f"Failed to get CPR signals: {e}")
        return {}


def validate_cpr_data(prev_high: float, prev_low: float, prev_close: float) -> Dict[str, Any]:
    """
    Validate input data for CPR calculation.
    
    Args:
        prev_high: Previous day's high
        prev_low: Previous day's low
        prev_close: Previous day's close
    
    Returns:
        Validation result
    """
    try:
        validation = {
            'is_valid': True,
            'errors': [],
            'warnings': []
        }
        
        # Check for valid price relationships
        if not (prev_high >= prev_close >= prev_low):
            validation['is_valid'] = False
            validation['errors'].append("Invalid price relationships: high >= close >= low")
        
        # Check for zero or negative prices
        if any(price <= 0 for price in [prev_high, prev_low, prev_close]):
            validation['is_valid'] = False
            validation['errors'].append("Prices must be positive")
        
        # Check for reasonable ranges (prevent outliers)
        daily_range = prev_high - prev_low
        range_pct = (daily_range / prev_close) * 100
        
        if range_pct > 20:  # More than 20% daily range is unusual
            validation['warnings'].append(f"Unusually wide range: {range_pct:.2f}%")
        
        if range_pct < 0.1:  # Less than 0.1% daily range is very narrow
            validation['warnings'].append(f"Extremely narrow range: {range_pct:.2f}%")
        
        return validation
        
    except Exception as e:
        logger.error(f"Failed to validate CPR data: {e}")
        return {'is_valid': False, 'errors': [str(e)], 'warnings': []}
