"""
Implied Volatility analysis for JARVIS Nifty 50 Options AI.

IV rank, IV percentile, IV vs RV spread, IV skew analysis.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Dict, Any, List, Tuple
from datetime import datetime, timedelta

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


def calculate_iv_rank(current_iv: float, iv_history_252days: List[float]) -> float:
    """
    Calculate IV rank = (current - min) / (max - min) * 100.
    
    Args:
        current_iv: Current IV value
        iv_history_252days: List of IV values for past 252 trading days
    
    Returns:
        IV rank as percentage (0-100)
    """
    try:
        if not iv_history_252days or len(iv_history_252days) < 50:
            logger.warning("Insufficient IV history for rank calculation")
            return 50.0  # Default to middle value
        
        iv_min = min(iv_history_252days)
        iv_max = max(iv_history_252days)
        
        if iv_max == iv_min:
            return 50.0  # No variation, return middle value
        
        iv_rank = ((current_iv - iv_min) / (iv_max - iv_min)) * 100
        
        # Clamp to 0-100 range
        iv_rank = max(0, min(100, iv_rank))
        
        logger.debug(f"IV rank: {iv_rank:.1f}% (Current: {current_iv:.2f}, Min: {iv_min:.2f}, Max: {iv_max:.2f})")
        
        return iv_rank
        
    except Exception as e:
        logger.error(f"Failed to calculate IV rank: {e}")
        return 50.0


def calculate_iv_percentile(current_iv: float, iv_history_252days: List[float]) -> float:
    """
    Calculate IV percentile = % of days IV was below current level.
    
    Args:
        current_iv: Current IV value
        iv_history_252days: List of IV values for past 252 trading days
    
    Returns:
        IV percentile as percentage (0-100)
    """
    try:
        if not iv_history_252days or len(iv_history_252days) < 50:
            logger.warning("Insufficient IV history for percentile calculation")
            return 50.0
        
        # Count how many days had IV below current
        days_below = sum(1 for iv in iv_history_252days if iv < current_iv)
        total_days = len(iv_history_252days)
        
        iv_percentile = (days_below / total_days) * 100
        
        logger.debug(f"IV percentile: {iv_percentile:.1f}% ({days_below}/{total_days} days below)")
        
        return iv_percentile
        
    except Exception as e:
        logger.error(f"Failed to calculate IV percentile: {e}")
        return 50.0


def calculate_rv(close_prices: pd.Series, window: int = 20) -> float:
    """
    Calculate Realized Volatility = std(log returns) * sqrt(252) * 100.
    
    Args:
        close_prices: Series of close prices
        window: Lookback window for calculation
    
    Returns:
        Realized volatility as annualized percentage
    """
    try:
        if len(close_prices) < window + 1:
            logger.warning(f"Insufficient data for RV calculation: need {window + 1}, got {len(close_prices)}")
            return 15.0  # Default RV
        
        # Calculate log returns
        log_returns = np.log(close_prices / close_prices.shift(1)).dropna()
        
        # Calculate standard deviation
        std_dev = log_returns.tail(window).std()
        
        # Annualize (252 trading days) and convert to percentage
        rv = std_dev * np.sqrt(252) * 100
        
        logger.debug(f"Realized volatility: {rv:.2f}% (window: {window} days)")
        
        return rv
        
    except Exception as e:
        logger.error(f"Failed to calculate RV: {e}")
        return 15.0


def iv_vs_rv_spread(current_iv: float, rv: float) -> float:
    """
    Calculate IV vs RV spread.
    
    Positive = options overpriced, negative = underpriced.
    
    Args:
        current_iv: Current implied volatility
        rv: Realized volatility
    
    Returns:
        IV-RV spread in percentage points
    """
    try:
        spread = current_iv - rv
        
        logger.debug(f"IV-RV spread: {spread:.2f}% (IV: {current_iv:.2f}%, RV: {rv:.2f}%)")
        
        return spread
        
    except Exception as e:
        logger.error(f"Failed to calculate IV-RV spread: {e}")
        return 0.0


def iv_skew(option_chain: Dict[str, Any], spot: float) -> Dict[str, Any]:
    """
    Compare IV of OTM puts vs OTM calls.
    
    Skew tells us if market is pricing in more downside risk.
    
    Args:
        option_chain: Option chain data
        spot: Current spot price
    
    Returns:
        IV skew analysis
    """
    try:
        strikes_data = option_chain.get('strikes', {})
        if not strikes_data:
            return {'skew_value': 0.0, 'skew_interpretation': 'no_data'}
        
        # Find OTM strikes (typically 2-3 strikes away from ATM)
        otm_puts = []
        otm_calls = []
        
        for strike in strikes_data:
            ce_data = strikes_data[strike].get('CE', {})
            pe_data = strikes_data[strike].get('PE', {})
            
            ce_iv = ce_data.get('iv', 0)
            pe_iv = pe_data.get('iv', 0)
            
            # OTM puts (strike < spot)
            if strike < spot and pe_iv > 0:
                distance_from_spot = (spot - strike) / spot * 100
                if 2 <= distance_from_spot <= 8:  # 2-8% OTM
                    otm_puts.append({'strike': strike, 'iv': pe_iv, 'distance': distance_from_spot})
            
            # OTM calls (strike > spot)
            if strike > spot and ce_iv > 0:
                distance_from_spot = (strike - spot) / spot * 100
                if 2 <= distance_from_spot <= 8:  # 2-8% OTM
                    otm_calls.append({'strike': strike, 'iv': ce_iv, 'distance': distance_from_spot})
        
        if not otm_puts or not otm_calls:
            return {'skew_value': 0.0, 'skew_interpretation': 'insufficient_data'}
        
        # Calculate average IV for similar distance strikes
        # Group by distance ranges
        distance_ranges = [(2, 4), (4, 6), (6, 8)]
        
        skew_values = []
        
        for min_dist, max_dist in distance_ranges:
            puts_in_range = [p for p in otm_puts if min_dist <= p['distance'] < max_dist]
            calls_in_range = [c for c in otm_calls if min_dist <= c['distance'] < max_dist]
            
            if puts_in_range and calls_in_range:
                avg_put_iv = np.mean([p['iv'] for p in puts_in_range])
                avg_call_iv = np.mean([c['iv'] for c in calls_in_range])
                
                skew = (avg_put_iv - avg_call_iv) / avg_call_iv * 100
                skew_values.append(skew)
        
        if not skew_values:
            return {'skew_value': 0.0, 'skew_interpretation': 'no_matching_strikes'}
        
        # Average skew across ranges
        avg_skew = np.mean(skew_values)
        
        # Interpret skew
        if avg_skew > 10:
            interpretation = 'high_fear'  # Puts much more expensive
        elif avg_skew > 5:
            interpretation = 'moderate_fear'
        elif avg_skew > 0:
            interpretation = 'slight_fear'
        elif avg_skew > -5:
            interpretation = 'neutral'
        elif avg_skew > -10:
            interpretation = 'slight_complacency'
        else:
            interpretation = 'high_complacency'  # Calls much more expensive
        
        result = {
            'skew_value': avg_skew,
            'skew_interpretation': interpretation,
            'otm_puts_count': len(otm_puts),
            'otm_calls_count': len(otm_calls),
            'skew_by_range': skew_values
        }
        
        logger.debug(f"IV skew: {result}")
        return result
        
    except Exception as e:
        logger.error(f"Failed to calculate IV skew: {e}")
        return {'skew_value': 0.0, 'skew_interpretation': 'error'}


def analyze_iv_term_structure(option_chain: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyze IV term structure across expiries.
    
    Args:
        option_chain: Option chain data with multiple expiries
    
    Returns:
        Term structure analysis
    """
    try:
        expiries = option_chain.get('expiries', [])
        strikes_data = option_chain.get('strikes', {})
        
        if len(expiries) < 2:
            return {'term_structure': 'flat', 'contango': 0.0, 'backwardation': 0.0}
        
        # Calculate average IV for each expiry
        expiry_ivs = {}
        
        for expiry in expiries[:3]:  # Analyze first 3 expiries
            total_iv = 0
            iv_count = 0
            
            for strike in strikes_data:
                ce_data = strikes_data[strike].get('CE', {})
                pe_data = strikes_data[strike].get('PE', {})
                
                ce_iv = ce_data.get('iv', 0)
                pe_iv = pe_data.get('iv', 0)
                
                if ce_iv > 0:
                    total_iv += ce_iv
                    iv_count += 1
                if pe_iv > 0:
                    total_iv += pe_iv
                    iv_count += 1
            
            if iv_count > 0:
                expiry_ivs[expiry] = total_iv / iv_count
        
        if len(expiry_ivs) < 2:
            return {'term_structure': 'insufficient_data', 'contango': 0.0, 'backwardation': 0.0}
        
        # Sort expiries and analyze term structure
        sorted_expiries = sorted(expiry_ivs.keys())
        
        near_iv = expiry_ivs[sorted_expiries[0]]
        far_iv = expiry_ivs[sorted_expiries[-1]]
        
        # Calculate contango/backwardation
        contango = ((far_iv - near_iv) / near_iv) * 100 if near_iv > 0 else 0
        
        # Determine term structure
        if contango > 5:
            term_structure = 'steep_contango'
        elif contango > 2:
            term_structure = 'normal_contango'
        elif contango > -2:
            term_structure = 'flat'
        elif contango > -5:
            term_structure = 'normal_backwardation'
        else:
            term_structure = 'steep_backwardation'
        
        result = {
            'term_structure': term_structure,
            'contango': contango,
            'backwardation': -contango,  # For convenience
            'near_iv': near_iv,
            'far_iv': far_iv,
            'expiry_ivs': expiry_ivs
        }
        
        logger.debug(f"IV term structure: {result}")
        return result
        
    except Exception as e:
        logger.error(f"Failed to analyze IV term structure: {e}")
        return {'term_structure': 'error', 'contango': 0.0, 'backwardation': 0.0}


def get_iv_trading_signals(iv_analysis: Dict[str, Any]) -> Dict[str, bool]:
    """
    Generate trading signals based on IV analysis.
    
    Args:
        iv_analysis: Complete IV analysis
    
    Returns:
        Dictionary of IV-based signals
    """
    try:
        signals = {}
        
        # IV rank signals
        iv_rank = iv_analysis.get('iv_rank', 50)
        if iv_rank < 20:
            signals['iv_low'] = True
            signals['iv_cheap'] = True
        elif iv_rank > 80:
            signals['iv_high'] = True
            signals['iv_expensive'] = True
        
        # IV vs RV signals
        iv_rv_spread = iv_analysis.get('iv_rv_spread', 0)
        if iv_rv_spread > 5:
            signals['iv_overpriced'] = True
            signals['favor_selling'] = True
        elif iv_rv_spread < -5:
            signals['iv_underpriced'] = True
            signals['favor_buying'] = True
        
        # IV skew signals
        skew_data = iv_analysis.get('iv_skew', {})
        skew_interpretation = skew_data.get('skew_interpretation', 'neutral')
        
        if skew_interpretation in ['high_fear', 'moderate_fear']:
            signals['fear_premium'] = True
            signals['puts_expensive'] = True
        elif skew_interpretation in ['high_complacency', 'slight_complacency']:
            signals['complacency'] = True
            signals['calls_expensive'] = True
        
        # Term structure signals
        term_structure = iv_analysis.get('term_structure', {}).get('term_structure', 'flat')
        if 'contango' in term_structure:
            signals['normal_term_structure'] = True
        elif 'backwardation' in term_structure:
            signals['inverted_term_structure'] = True
            signals['near_term_fear'] = True
        
        return signals
        
    except Exception as e:
        logger.error(f"Failed to get IV trading signals: {e}")
        return {}


def calculate_iv_surface(option_chain: Dict[str, Any], spot: float) -> Dict[str, Any]:
    """
    Calculate IV surface for visualization.
    
    Args:
        option_chain: Option chain data
        spot: Current spot price
    
    Returns:
        IV surface data points
    """
    try:
        strikes_data = option_chain.get('strikes', {})
        surface_points = []
        
        for strike in strikes_data:
            ce_data = strikes_data[strike].get('CE', {})
            pe_data = strikes_data[strike].get('PE', {})
            
            ce_iv = ce_data.get('iv', 0)
            pe_iv = pe_data.get('iv', 0)
            
            # Moneyness
            ce_moneyness = strike / spot
            pe_moneyness = spot / strike
            
            if ce_iv > 0:
                surface_points.append({
                    'type': 'CE',
                    'strike': strike,
                    'moneyness': ce_moneyness,
                    'iv': ce_iv,
                    'distance_pct': ((strike - spot) / spot) * 100
                })
            
            if pe_iv > 0:
                surface_points.append({
                    'type': 'PE',
                    'strike': strike,
                    'moneyness': pe_moneyness,
                    'iv': pe_iv,
                    'distance_pct': ((spot - strike) / spot) * 100
                })
        
        # Sort by moneyness
        surface_points.sort(key=lambda x: x['moneyness'])
        
        result = {
            'surface_points': surface_points,
            'spot': spot,
            'total_points': len(surface_points)
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Failed to calculate IV surface: {e}")
        return {'surface_points': [], 'spot': spot, 'total_points': 0}
