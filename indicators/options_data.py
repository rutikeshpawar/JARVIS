"""
Options-specific indicators for JARVIS Nifty 50 Options AI.

Put-Call Ratio (PCR), OI analysis, max pain, Gamma Exposure (GEX).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import math
from typing import Dict, Any, List, Tuple
from datetime import datetime, timedelta

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


def calculate_pcr(option_chain: Dict[str, Any]) -> float:
    """Calculate Put-Call Ratio = total_PE_OI / total_CE_OI."""
    try:
        strikes_data = option_chain.get('strikes', {})
        if not strikes_data:
            return 1.0
        
        total_ce_oi = 0
        total_pe_oi = 0
        
        for strike in strikes_data:
            ce_data = strikes_data[strike].get('CE', {})
            pe_data = strikes_data[strike].get('PE', {})
            
            total_ce_oi += ce_data.get('oi', 0)
            total_pe_oi += pe_data.get('oi', 0)
        
        if total_ce_oi == 0:
            return float('inf') if total_pe_oi > 0 else 1.0
        
        pcr = total_pe_oi / total_ce_oi
        logger.debug(f"PCR: {pcr:.3f} (PE OI: {total_pe_oi}, CE OI: {total_ce_oi})")
        
        return pcr
        
    except Exception as e:
        logger.error(f"Failed to calculate PCR: {e}")
        return 1.0


def calculate_pcr_change(current_pcr: float, prev_pcr: float) -> float:
    """Calculate rate of change of PCR."""
    try:
        if prev_pcr == 0:
            return float('inf') if current_pcr > 0 else 0.0
        
        pcr_change = ((current_pcr - prev_pcr) / prev_pcr) * 100
        logger.debug(f"PCR change: {pcr_change:.2f}% (from {prev_pcr:.3f} to {current_pcr:.3f})")
        
        return pcr_change
        
    except Exception as e:
        logger.error(f"Failed to calculate PCR change: {e}")
        return 0.0


def find_max_oi_strikes(option_chain: Dict[str, Any]) -> Dict[str, Any]:
    """Find strikes with highest CE and PE OI."""
    try:
        strikes_data = option_chain.get('strikes', {})
        if not strikes_data:
            return {'ce_strike': 0, 'pe_strike': 0, 'ce_oi': 0, 'pe_oi': 0}
        
        max_ce_oi = 0
        max_pe_oi = 0
        max_ce_strike = 0
        max_pe_strike = 0
        
        for strike, strike_data in strikes_data.items():
            ce_data = strike_data.get('CE', {})
            pe_data = strike_data.get('PE', {})
            
            ce_oi = ce_data.get('oi', 0)
            pe_oi = pe_data.get('oi', 0)
            
            if ce_oi > max_ce_oi:
                max_ce_oi = ce_oi
                max_ce_strike = strike
            
            if pe_oi > max_pe_oi:
                max_pe_oi = pe_oi
                max_pe_strike = strike
        
        result = {
            'ce_strike': max_ce_strike,
            'pe_strike': max_pe_strike,
            'ce_oi': max_ce_oi,
            'pe_oi': max_pe_oi,
            'spot': option_chain.get('spot', 0),
            'ce_distance_pct': ((max_ce_strike - option_chain.get('spot', 0)) / option_chain.get('spot', 1)) * 100,
            'pe_distance_pct': ((option_chain.get('spot', 0) - max_pe_strike) / option_chain.get('spot', 1)) * 100
        }
        
        logger.debug(f"Max OI strikes: {result}")
        return result
        
    except Exception as e:
        logger.error(f"Failed to find max OI strikes: {e}")
        return {'ce_strike': 0, 'pe_strike': 0, 'ce_oi': 0, 'pe_oi': 0}


def calculate_oi_change_ratio(option_chain: Dict[str, Any]) -> Dict[str, float]:
    """Calculate OI change ratio: PE_change / CE_change."""
    try:
        strikes_data = option_chain.get('strikes', {})
        if not strikes_data:
            return {'pe_ce_ratio': 1.0, 'total_pe_change': 0, 'total_ce_change': 0}
        
        total_pe_change = 0
        total_ce_change = 0
        positive_pe_change = 0
        positive_ce_change = 0
        
        for strike in strikes_data:
            ce_data = strikes_data[strike].get('CE', {})
            pe_data = strikes_data[strike].get('PE', {})
            
            ce_change = ce_data.get('change_oi', 0)
            pe_change = pe_data.get('change_oi', 0)
            
            total_ce_change += ce_change
            total_pe_change += pe_change
            
            if ce_change > 0:
                positive_ce_change += ce_change
            if pe_change > 0:
                positive_pe_change += pe_change
        
        # Calculate ratios
        pe_ce_ratio = positive_pe_change / positive_ce_change if positive_ce_change > 0 else 1.0
        
        result = {
            'pe_ce_ratio': pe_ce_ratio,
            'total_pe_change': total_pe_change,
            'total_ce_change': total_ce_change,
            'positive_pe_change': positive_pe_change,
            'positive_ce_change': positive_ce_change,
            'pe_bullish_bias': positive_pe_change > positive_ce_change * 1.2,
            'ce_bullish_bias': positive_ce_change > positive_pe_change * 1.2
        }
        
        logger.debug(f"OI change ratio: {result}")
        return result
        
    except Exception as e:
        logger.error(f"Failed to calculate OI change ratio: {e}")
        return {'pe_ce_ratio': 1.0, 'total_pe_change': 0, 'total_ce_change': 0}


def detect_oi_buildup(option_chain: Dict[str, Any], strike: int, option_type: str) -> str:
    """Detect OI buildup pattern."""
    try:
        strikes_data = option_chain.get('strikes', {})
        if strike not in strikes_data or option_type not in strikes_data[strike]:
            return 'no_data'
        
        option_data = strikes_data[strike][option_type]
        oi = option_data.get('oi', 0)
        change_oi = option_data.get('change_oi', 0)
        volume = option_data.get('volume', 0)
        
        # Get spot price for context
        spot = option_chain.get('spot', 0)
        
        # Determine if strike is ITM/OTM
        is_itm_ce = spot > strike
        is_itm_pe = spot < strike
        
        # Classify OI pattern
        if change_oi > 0 and volume > 0:
            if (option_type == 'CE' and is_itm_ce) or (option_type == 'PE' and is_itm_pe):
                return 'long_buildup'  # OI up + price up (CE) or price down (PE)
            else:
                return 'short_buildup'  # OI up + price down (CE) or price up (PE)
        
        elif change_oi < 0 and volume > 0:
            if (option_type == 'CE' and is_itm_ce) or (option_type == 'PE' and is_itm_pe):
                return 'long_unwinding'  # OI down + price up (CE) or price down (PE)
            else:
                return 'short_covering'  # OI down + price down (CE) or price up (PE)
        
        return 'neutral'
        
    except Exception as e:
        logger.error(f"Failed to detect OI buildup: {e}")
        return 'error'


def detect_oi_unwinding(option_chain: Dict[str, Any], strike: int, threshold_pct: float = 30) -> bool:
    """Detect significant OI unwinding at a strike."""
    try:
        strikes_data = option_chain.get('strikes', {})
        if strike not in strikes_data:
            return False
        
        # This would need historical OI data for proper implementation
        # For now, use change_oi as proxy
        ce_data = strikes_data[strike].get('CE', {})
        pe_data = strikes_data[strike].get('PE', {})
        
        ce_change = ce_data.get('change_oi', 0)
        pe_change = pe_data.get('change_oi', 0)
        
        ce_oi = ce_data.get('oi', 0)
        pe_oi = pe_data.get('oi', 0)
        
        # Check for significant OI drop
        ce_unwinding = (ce_change < 0 and abs(ce_change) > ce_oi * (threshold_pct / 100))
        pe_unwinding = (pe_change < 0 and abs(pe_change) > pe_oi * (threshold_pct / 100))
        
        result = ce_unwinding or pe_unwinding
        
        if result:
            logger.debug(f"OI unwinding detected at strike {strike}: CE={ce_change}, PE={pe_change}")
        
        return result
        
    except Exception as e:
        logger.error(f"Failed to detect OI unwinding: {e}")
        return False


def calculate_max_pain(option_chain: Dict[str, Any]) -> float:
    """Calculate max pain strike from OI data."""
    try:
        strikes_data = option_chain.get('strikes', {})
        if not strikes_data:
            return 0.0
        
        spot = option_chain.get('spot', 0)
        pain_values = {}
        
        for strike in strikes_data:
            ce_data = strikes_data[strike].get('CE', {})
            pe_data = strikes_data[strike].get('PE', {})
            
            ce_oi = ce_data.get('oi', 0)
            pe_oi = pe_data.get('oi', 0)
            ce_ltp = ce_data.get('ltp', 0)
            pe_ltp = pe_data.get('ltp', 0)
            
            # Calculate pain for writers at this strike
            total_pain = 0
            
            # CE writers lose if spot > strike
            if spot > strike:
                ce_loss = (spot - strike) * ce_oi
                total_pain += ce_loss
            
            # PE writers lose if spot < strike
            if spot < strike:
                pe_loss = (strike - spot) * pe_oi
                total_pain += pe_loss
            
            pain_values[strike] = total_pain
        
        if pain_values:
            max_pain_strike = min(pain_values, key=pain_values.get)
            logger.debug(f"Max pain strike: {max_pain_strike} (pain: {pain_values[max_pain_strike]:.0f})")
            return float(max_pain_strike)
        
        return 0.0
        
    except Exception as e:
        logger.error(f"Failed to calculate max pain: {e}")
        return 0.0


def calculate_gex(option_chain: Dict[str, Any], spot: float) -> Dict[str, Any]:
    """
    Calculate Gamma Exposure (GEX) with Black-Scholes gamma calculations.
    
    Args:
        option_chain: Option chain data
        spot: Current spot price
    
    Returns:
        GEX analysis
    """
    try:
        strikes_data = option_chain.get('strikes', {})
        if not strikes_data:
            return {'gex_value': 0.0, 'gex_interpretation': 'no_data'}
        
        total_gex = 0.0
        gex_by_strike = {}
        
        for strike in strikes_data:
            ce_data = strikes_data[strike].get('CE', {})
            pe_data = strikes_data[strike].get('PE', {})
            
            ce_oi = ce_data.get('oi', 0)
            pe_oi = pe_data.get('oi', 0)
            ce_iv = ce_data.get('iv', 20)  # Default IV
            pe_iv = pe_data.get('iv', 20)
            
            if ce_oi > 0 or pe_oi > 0:
                # Enhanced gamma calculation using Black-Scholes approximation
                # From old implementation with real gamma calculations
                distance = abs(strike - spot)
                moneyness = strike / spot
                
                # Time to expiry (simplified - would use actual expiry date)
                t_days = 7  # Assume weekly expiry
                t_years = max(t_days / 365.0, 0.25 / 365.0)
                
                # Calculate gamma for CE
                if ce_oi > 0:
                    ce_gamma = _bs_gamma(spot, strike, t_days, ce_iv)
                    ce_gex = -ce_oi * ce_gamma  # CE has negative gamma
                else:
                    ce_gamma = 0
                    ce_gex = 0
                
                # Calculate gamma for PE
                if pe_oi > 0:
                    pe_gamma = _bs_gamma(spot, strike, t_days, pe_iv)
                    pe_gex = pe_oi * pe_gamma  # PE has positive gamma
                else:
                    pe_gamma = 0
                    pe_gex = 0
                
                strike_gex = ce_gex + pe_gex
                total_gex += strike_gex
                
                gex_by_strike[strike] = {
                    'ce_gex': ce_gex,
                    'pe_gex': pe_gex,
                    'total_gex': strike_gex,
                    'ce_gamma': ce_gamma,
                    'pe_gamma': pe_gamma,
                    'moneyness': moneyness
                }
        
        # Enhanced GEX interpretation
        if total_gex > 1000000:
            interpretation = 'high_gamma_support'  # Positive gamma supports price
        elif total_gex < -1000000:
            interpretation = 'high_gamma_resistance'  # Negative gamma resists price
        elif total_gex > 0:
            interpretation = 'moderate_gamma_support'
        elif total_gex < 0:
            interpretation = 'moderate_gamma_resistance'
        else:
            interpretation = 'neutral'
        
        return {
            'gex_value': total_gex,
            'gex_interpretation': interpretation,
            'gex_by_strike': gex_by_strike,
            'max_gamma_strike': max(gex_by_strike.keys(), key=lambda k: abs(gex_by_strike[k]['total_gex'])) if gex_by_strike else None
        }
        
    except Exception as e:
        logger.error(f"Failed to calculate GEX: {e}")
        return {'gex_value': 0.0, 'gex_interpretation': 'error'}


def _bs_gamma(S: float, K: float, T_days: float, iv_pct: float) -> float:
    """
    Real Black-Scholes gamma calculation from old implementation.
    
    Args:
        S: Spot price
        K: Strike price
        T_days: Time to expiry in days
        iv_pct: Implied volatility percentage
    
    Returns:
        Gamma value
    """
    try:
        T = max(float(T_days), 0.25) / 365.0
        sigma = max(float(iv_pct), 5.0) / 100.0
        
        d1 = (math.log(S / K) + (0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
        
        # Black-Scholes gamma formula
        gamma = (1 / (S * sigma * math.sqrt(T))) * (1 / math.sqrt(2 * math.pi)) * math.exp(-d1 ** 2 / 2)
        
        return gamma
        
    except Exception as e:
        logger.error(f"Failed to calculate Black-Scholes gamma: {e}")
        return 0.0001  # Default small gamma


def calculate_option_premium(
    spot: float,
    strike: float, 
    expiry_days: float,
    vix: float,
    option_type: str  # 'CE' or 'PE'
) -> float:
    """
    Full Black-Scholes option premium.
    Used in backtest AND paper AND live as fallback.
    """
    import math
    T = max(float(expiry_days), 0.25) / 365.0
    S = float(spot)
    K = float(strike)
    r = 0.065  # India risk-free rate
    sigma = max(float(vix), 5.0) / 100.0

    d1 = (math.log(S/K) + (r + 0.5*sigma**2)*T) / (sigma*math.sqrt(T))
    d2 = d1 - sigma*math.sqrt(T)

    def N(x):
        return 0.5*(1 + math.erf(x/math.sqrt(2)))

    if option_type == 'CE':
        premium = S*N(d1) - K*math.exp(-r*T)*N(d2)
    else:
        premium = K*math.exp(-r*T)*N(-d2) - S*N(-d1)

    # Minimum premium = intrinsic value
    if option_type == 'CE':
        intrinsic = max(0, S - K)
    else:
        intrinsic = max(0, K - S)

    return max(round(float(premium), 2), intrinsic)

def get_atm_strike(spot: float) -> int:
    return int(round(float(spot) / 50) * 50)

def days_to_next_expiry(current_date) -> int:
    # Nifty expiry = every Tuesday
    from datetime import date, timedelta
    d = current_date if isinstance(current_date, date) else current_date.date()
    days_ahead = 1 - d.weekday()  # Tuesday=1
    if days_ahead <= 0:
        days_ahead += 7
    expiry = d + timedelta(days=days_ahead)
    return max((expiry - d).days, 1)

def analyze_oi_distribution(option_chain: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze OI distribution across strikes."""
    try:
        strikes_data = option_chain.get('strikes', {})
        if not strikes_data:
            return {}
        
        spot = option_chain.get('spot', 0)
        
        # Categorize strikes
        otm_ce_strikes = []
        itm_ce_strikes = []
        otm_pe_strikes = []
        itm_pe_strikes = []
        
        for strike in strikes_data:
            if strike > spot:
                otm_ce_strikes.append(strike)
                itm_pe_strikes.append(strike)
            elif strike < spot:
                itm_ce_strikes.append(strike)
                otm_pe_strikes.append(strike)
        
        # Calculate OI concentration
        total_ce_oi = sum(strikes_data[s].get('CE', {}).get('oi', 0) for s in strikes_data)
        total_pe_oi = sum(strikes_data[s].get('PE', {}).get('oi', 0) for s in strikes_data)
        
        # OI concentration at key levels
        key_levels = {
            'atm_ce': 0, 'atm_pe': 0,
            'nearest_otm_ce': 0, 'nearest_itm_ce': 0,
            'nearest_otm_pe': 0, 'nearest_itm_pe': 0
        }
        
        # Find ATM strikes
        atm_strike = min(strikes_data.keys(), key=lambda s: abs(s - spot))
        if atm_strike in strikes_data:
            key_levels['atm_ce'] = strikes_data[atm_strike].get('CE', {}).get('oi', 0)
            key_levels['atm_pe'] = strikes_data[atm_strike].get('PE', {}).get('oi', 0)
        
        # Find nearest OTM/ITM strikes
        if otm_ce_strikes:
            nearest_otm_ce = min(otm_ce_strikes)
            key_levels['nearest_otm_ce'] = strikes_data[nearest_otm_ce].get('CE', {}).get('oi', 0)
        
        if itm_ce_strikes:
            nearest_itm_ce = max(itm_ce_strikes)
            key_levels['nearest_itm_ce'] = strikes_data[nearest_itm_ce].get('CE', {}).get('oi', 0)
        
        if otm_pe_strikes:
            nearest_otm_pe = min(otm_pe_strikes)
            key_levels['nearest_otm_pe'] = strikes_data[nearest_otm_pe].get('PE', {}).get('oi', 0)
        
        if itm_pe_strikes:
            nearest_itm_pe = max(itm_pe_strikes)
            key_levels['nearest_itm_pe'] = strikes_data[nearest_itm_pe].get('PE', {}).get('oi', 0)
        
        result = {
            'total_ce_oi': total_ce_oi,
            'total_pe_oi': total_pe_oi,
            'spot': spot,
            'atm_strike': atm_strike,
            'key_levels': key_levels,
            'oi_concentration': {
                'ce_top_3': sum(strikes_data[s].get('CE', {}).get('oi', 0) 
                                for s in sorted(strikes_data.keys())[-3:]),
                'pe_top_3': sum(strikes_data[s].get('PE', {}).get('oi', 0) 
                                for s in sorted(strikes_data.keys())[:3])
            }
        }
        
        return result
        
    except Exception as e:
        logger.error(f"Failed to analyze OI distribution: {e}")
        return {}
