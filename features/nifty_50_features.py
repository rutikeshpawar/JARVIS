"""
Nifty 50 Options - 9 ALL Features Implementation.

Advanced features for Nifty 50 options trading analysis and execution.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import is_market_hours

logger = get_logger(__name__)


class FeatureType(Enum):
    """Feature type enumeration."""
    TECHNICAL = "technical"
    OPTIONS = "options"
    SENTIMENT = "sentiment"
    FLOW = "flow"
    VOLATILITY = "volatility"
    CORRELATION = "correlation"
    MOMENTUM = "momentum"
    STRUCTURE = "structure"
    MICROSTRUCTURE = "microstructure"


@dataclass
class FeatureResult:
    """Feature analysis result."""
    feature_name: str
    feature_type: FeatureType
    value: float
    signal: str  # 'bullish', 'bearish', 'neutral'
    confidence: float
    timestamp: datetime
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'feature_name': self.feature_name,
            'feature_type': self.feature_type.value,
            'value': self.value,
            'signal': self.signal,
            'confidence': self.confidence,
            'timestamp': self.timestamp.isoformat(),
            'metadata': self.metadata
        }


class Nifty50Features:
    """Nifty 50 options advanced features analysis."""
    
    def __init__(self, config_obj) -> None:
        self.config = config_obj
        self.logger = get_logger(__name__)
        
        # Feature configuration
        self.features_config = self.config.get('features', {})
        self.enabled_features = self.features_config.get('enabled_9_all', [
            'advanced_pcr',
            'oi_velocity',
            'gamma_exposure',
            'volatility_surface',
            'options_flow',
            'market_microstructure',
            'correlation_analysis',
            'momentum_cycles',
            'support_resistance'
        ])
        
        # Feature weights for scoring
        self.feature_weights = self.features_config.get('weights', {
            'advanced_pcr': 0.15,
            'oi_velocity': 0.12,
            'gamma_exposure': 0.13,
            'volatility_surface': 0.11,
            'options_flow': 0.12,
            'market_microstructure': 0.10,
            'correlation_analysis': 0.09,
            'momentum_cycles': 0.09,
            'support_resistance': 0.09
        })
        
        # Feature history for trend analysis
        self.feature_history = {}
        
        # Initialize feature modules
        self._initialize_feature_modules()
    
    def _initialize_feature_modules(self) -> None:
        """Initialize feature analysis modules."""
        try:
            self.feature_modules = {
                'advanced_pcr': self._analyze_advanced_pcr,
                'oi_velocity': self._analyze_oi_velocity,
                'gamma_exposure': self._analyze_gamma_exposure,
                'volatility_surface': self._analyze_volatility_surface,
                'options_flow': self._analyze_options_flow,
                'market_microstructure': self._analyze_market_microstructure,
                'correlation_analysis': self._analyze_correlation,
                'momentum_cycles': self._analyze_momentum_cycles,
                'support_resistance': self._analyze_support_resistance
            }
            
            self.logger.info("9 ALL feature modules initialized")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize feature modules: {e}")
    
    def analyze_all_features(self, market_data: Dict[str, Any]) -> Dict[str, FeatureResult]:
        """Analyze all enabled features."""
        try:
            results = {}
            
            for feature_name in self.enabled_features:
                if feature_name in self.feature_modules:
                    try:
                        result = self.feature_modules[feature_name](market_data)
                        if result:
                            results[feature_name] = result
                            
                            # Store in history
                            if feature_name not in self.feature_history:
                                self.feature_history[feature_name] = []
                            
                            self.feature_history[feature_name].append(result)
                            
                            # Keep history manageable
                            if len(self.feature_history[feature_name]) > 1000:
                                self.feature_history[feature_name] = self.feature_history[feature_name][-500:]
                    
                    except Exception as e:
                        self.logger.error(f"Error analyzing feature {feature_name}: {e}")
                        continue
            
            return results
            
        except Exception as e:
            self.logger.error(f"Failed to analyze all features: {e}")
            return {}
    
    def _analyze_advanced_pcr(self, market_data: Dict[str, Any]) -> Optional[FeatureResult]:
        """Analyze advanced Put-Call Ratio with multiple timeframes."""
        try:
            option_chain = market_data.get('option_chain', {})
            if not option_chain:
                return None
            
            # Calculate PCR for different strike ranges
            strikes_data = option_chain.get('strikes', {})
            spot = market_data.get('spot', 0)
            
            if not strikes_data or spot == 0:
                return None
            
            # ATM PCR (±2% of spot)
            atm_range = 0.02
            atm_strikes = [s for s in strikes_data.keys() 
                          if abs(s - spot) / spot <= atm_range]
            
            # OTM PCR (±5% of spot)
            otm_range = 0.05
            otm_strikes = [s for s in strikes_data.keys() 
                          if abs(s - spot) / spot <= otm_range]
            
            # Calculate PCR values
            atm_pcr = self._calculate_pcr_for_strikes(strikes_data, atm_strikes)
            otm_pcr = self._calculate_pcr_for_strikes(strikes_data, otm_strikes)
            total_pcr = self._calculate_pcr_for_strikes(strikes_data, list(strikes_data.keys()))
            
            # PCR momentum (change from previous)
            atm_pcr_momentum = self._get_feature_momentum('advanced_pcr', 'atm_pcr', atm_pcr)
            
            # Signal generation
            signal = 'neutral'
            confidence = 50
            
            if atm_pcr > 1.5 and otm_pcr > 1.3:
                signal = 'bullish'
                confidence = min(85, 50 + (atm_pcr - 1.5) * 20)
            elif atm_pcr < 0.7 and otm_pcr < 0.8:
                signal = 'bearish'
                confidence = min(85, 50 + (0.7 - atm_pcr) * 20)
            
            # Adjust confidence based on momentum
            if atm_pcr_momentum > 0.1:
                confidence = min(95, confidence + 10)
            elif atm_pcr_momentum < -0.1:
                confidence = min(95, confidence + 10)
            
            return FeatureResult(
                feature_name='advanced_pcr',
                feature_type=FeatureType.OPTIONS,
                value=atm_pcr,
                signal=signal,
                confidence=confidence,
                timestamp=datetime.now(),
                metadata={
                    'atm_pcr': atm_pcr,
                    'otm_pcr': otm_pcr,
                    'total_pcr': total_pcr,
                    'atm_strikes_count': len(atm_strikes),
                    'otm_strikes_count': len(otm_strikes),
                    'momentum': atm_pcr_momentum
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze advanced PCR: {e}")
            return None
    
    def _analyze_oi_velocity(self, market_data: Dict[str, Any]) -> Optional[FeatureResult]:
        """Analyze Open Interest velocity and acceleration."""
        try:
            option_chain = market_data.get('option_chain', {})
            if not option_chain:
                return None
            
            strikes_data = option_chain.get('strikes', {})
            spot = market_data.get('spot', 0)
            
            if not strikes_data or spot == 0:
                return None
            
            # Calculate OI changes for different strikes
            oi_changes = {}
            for strike, data in strikes_data.items():
                ce_data = data.get('CE', {})
                pe_data = data.get('PE', {})
                
                ce_oi_change = ce_data.get('oi_change', 0)
                pe_oi_change = pe_data.get('oi_change', 0)
                
                # Weight by distance from ATM
                distance = abs(strike - spot) / spot
                weight = max(0.1, 1 - distance)
                
                oi_changes[strike] = {
                    'ce_change': ce_oi_change * weight,
                    'pe_change': pe_oi_change * weight,
                    'total_change': (ce_oi_change + pe_oi_change) * weight
                }
            
            # Calculate velocity metrics
            total_ce_change = sum(v['ce_change'] for v in oi_changes.values())
            total_pe_change = sum(v['pe_change'] for v in oi_changes.values())
            total_oi_change = sum(v['total_change'] for v in oi_changes.values())
            
            # Find strikes with maximum velocity
            max_ce_strike = max(oi_changes.keys(), key=lambda k: oi_changes[k]['ce_change']) if oi_changes else None
            max_pe_strike = max(oi_changes.keys(), key=lambda k: oi_changes[k]['pe_change']) if oi_changes else None
            
            # Signal generation
            signal = 'neutral'
            confidence = 50
            
            if total_ce_change > 50000 and total_pe_change < 20000:
                signal = 'bearish'  # High CE OI buildup
                confidence = min(85, 50 + (total_ce_change / 100000) * 20)
            elif total_pe_change > 50000 and total_ce_change < 20000:
                signal = 'bullish'  # High PE OI buildup
                confidence = min(85, 50 + (total_pe_change / 100000) * 20)
            
            # Institutional activity detection (large OI changes)
            institutional_activity = max(abs(total_ce_change), abs(total_pe_change)) > 100000
            
            return FeatureResult(
                feature_name='oi_velocity',
                feature_type=FeatureType.FLOW,
                value=total_oi_change,
                signal=signal,
                confidence=confidence,
                timestamp=datetime.now(),
                metadata={
                    'total_ce_change': total_ce_change,
                    'total_pe_change': total_pe_change,
                    'max_ce_strike': max_ce_strike,
                    'max_pe_strike': max_pe_strike,
                    'institutional_activity': institutional_activity,
                    'strikes_analyzed': len(oi_changes)
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze OI velocity: {e}")
            return None
    
    def _analyze_gamma_exposure(self, market_data: Dict[str, Any]) -> Optional[FeatureResult]:
        """Analyze Gamma Exposure (GEX) with Black-Scholes calculations."""
        try:
            option_chain = market_data.get('option_chain', {})
            if not option_chain:
                return None
            
            strikes_data = option_chain.get('strikes', {})
            spot = market_data.get('spot', 0)
            
            if not strikes_data or spot == 0:
                return None
            
            # Calculate GEX for each strike
            gex_values = {}
            for strike, data in strikes_data.items():
                ce_data = data.get('CE', {})
                pe_data = data.get('PE', {})
                
                ce_oi = ce_data.get('oi', 0)
                pe_oi = pe_data.get('oi', 0)
                ce_iv = ce_data.get('iv', 20)
                pe_iv = pe_data.get('iv', 20)
                
                # Calculate gamma using Black-Scholes
                distance = abs(strike - spot)
                moneyness = strike / spot
                t_days = 7  # Assume weekly expiry
                
                if ce_oi > 0:
                    ce_gamma = self._calculate_gamma(spot, strike, t_days, ce_iv)
                    ce_gex = -ce_oi * ce_gamma  # CE has negative gamma
                else:
                    ce_gamma = 0
                    ce_gex = 0
                
                if pe_oi > 0:
                    pe_gamma = self._calculate_gamma(spot, strike, t_days, pe_iv)
                    pe_gex = pe_oi * pe_gamma  # PE has positive gamma
                else:
                    pe_gamma = 0
                    pe_gex = 0
                
                strike_gex = ce_gex + pe_gex
                gex_values[strike] = {
                    'ce_gex': ce_gex,
                    'pe_gex': pe_gex,
                    'total_gex': strike_gex,
                    'gamma': max(abs(ce_gamma), abs(pe_gamma))
                }
            
            # Calculate total GEX
            total_gex = sum(v['total_gex'] for v in gex_values.values())
            
            # Find gamma wall (strike with highest absolute GEX)
            gamma_wall = max(gex_values.keys(), key=lambda k: abs(gex_values[k]['total_gex'])) if gex_values else None
            
            # Signal generation
            signal = 'neutral'
            confidence = 50
            
            if total_gex > 1000000:
                signal = 'bullish'  # Positive gamma supports price
                confidence = min(85, 50 + (total_gex / 2000000) * 20)
            elif total_gex < -1000000:
                signal = 'bearish'  # Negative gamma resists price
                confidence = min(85, 50 + (abs(total_gex) / 2000000) * 20)
            
            # Gamma wall analysis
            gamma_wall_strength = abs(gex_values[gamma_wall]['total_gex']) if gamma_wall else 0
            
            return FeatureResult(
                feature_name='gamma_exposure',
                feature_type=FeatureType.OPTIONS,
                value=total_gex,
                signal=signal,
                confidence=confidence,
                timestamp=datetime.now(),
                metadata={
                    'total_gex': total_gex,
                    'gamma_wall': gamma_wall,
                    'gamma_wall_strength': gamma_wall_strength,
                    'strikes_analyzed': len(gex_values),
                    'positive_gex_strikes': len([k for k, v in gex_values.items() if v['total_gex'] > 0]),
                    'negative_gex_strikes': len([k for k, v in gex_values.items() if v['total_gex'] < 0])
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze gamma exposure: {e}")
            return None
    
    def _analyze_volatility_surface(self, market_data: Dict[str, Any]) -> Optional[FeatureResult]:
        """Analyze volatility surface and term structure."""
        try:
            option_chain = market_data.get('option_chain', {})
            vix = market_data.get('vix', 0)
            
            if not option_chain or vix == 0:
                return None
            
            strikes_data = option_chain.get('strikes', {})
            spot = market_data.get('spot', 0)
            
            if not strikes_data or spot == 0:
                return None
            
            # Calculate IV for different moneyness levels
            iv_values = {}
            for strike, data in strikes_data.items():
                ce_data = data.get('CE', {})
                pe_data = data.get('PE', {})
                
                ce_iv = ce_data.get('iv', 0)
                pe_iv = pe_data.get('iv', 0)
                
                # Calculate moneyness
                moneyness = strike / spot
                
                # Average IV for this strike
                avg_iv = (ce_iv + pe_iv) / 2 if ce_iv > 0 and pe_iv > 0 else max(ce_iv, pe_iv)
                
                if avg_iv > 0:
                    iv_values[moneyness] = avg_iv
            
            if not iv_values:
                return None
            
            # Calculate IV skew
            sorted_moneyness = sorted(iv_values.keys())
            iv_skew = iv_values[sorted_moneyness[-1]] - iv_values[sorted_moneyness[0]]  # OTM - ITM
            
            # IV term structure (simplified - compare with VIX)
            avg_iv = np.mean(list(iv_values.values()))
            iv_premium = avg_iv - vix
            
            # Signal generation
            signal = 'neutral'
            confidence = 50
            
            if iv_skew > 5:
                signal = 'bearish'  # High skew = fear
                confidence = min(85, 50 + (iv_skew / 10) * 20)
            elif iv_skew < -2:
                signal = 'bullish'  # Low skew = complacency
                confidence = min(85, 50 + (abs(iv_skew) / 5) * 20)
            
            # Adjust for IV premium
            if iv_premium > 3:
                confidence = min(90, confidence + 5)
            elif iv_premium < -2:
                confidence = min(90, confidence + 5)
            
            return FeatureResult(
                feature_name='volatility_surface',
                feature_type=FeatureType.VOLATILITY,
                value=iv_skew,
                signal=signal,
                confidence=confidence,
                timestamp=datetime.now(),
                metadata={
                    'iv_skew': iv_skew,
                    'avg_iv': avg_iv,
                    'vix': vix,
                    'iv_premium': iv_premium,
                    'strikes_analyzed': len(iv_values),
                    'moneyness_range': [min(sorted_moneyness), max(sorted_moneyness)]
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze volatility surface: {e}")
            return None
    
    def _analyze_options_flow(self, market_data: Dict[str, Any]) -> Optional[FeatureResult]:
        """Analyze options flow and large order detection."""
        try:
            option_chain = market_data.get('option_chain', {})
            if not option_chain:
                return None
            
            strikes_data = option_chain.get('strikes', {})
            spot = market_data.get('spot', 0)
            
            if not strikes_data or spot == 0:
                return None
            
            # Analyze volume and OI changes
            flow_data = {}
            for strike, data in strikes_data.items():
                ce_data = data.get('CE', {})
                pe_data = data.get('PE', {})
                
                ce_volume = ce_data.get('volume', 0)
                pe_volume = pe_data.get('volume', 0)
                ce_oi_change = ce_data.get('oi_change', 0)
                pe_oi_change = pe_data.get('oi_change', 0)
                
                # Calculate flow score
                ce_flow = ce_volume + abs(ce_oi_change)
                pe_flow = pe_volume + abs(pe_oi_change)
                
                flow_data[strike] = {
                    'ce_flow': ce_flow,
                    'pe_flow': pe_flow,
                    'total_flow': ce_flow + pe_flow,
                    'distance_from_spot': abs(strike - spot) / spot
                }
            
            # Find large flow strikes (institutional activity)
            large_flow_threshold = 100000  # Adjust based on typical volumes
            large_flow_strikes = [k for k, v in flow_data.items() if v['total_flow'] > large_flow_threshold]
            
            # Calculate flow imbalance
            total_ce_flow = sum(v['ce_flow'] for v in flow_data.values())
            total_pe_flow = sum(v['pe_flow'] for v in flow_data.values())
            flow_imbalance = (total_ce_flow - total_pe_flow) / (total_ce_flow + total_pe_flow) if (total_ce_flow + total_pe_flow) > 0 else 0
            
            # Signal generation
            signal = 'neutral'
            confidence = 50
            
            if flow_imbalance > 0.3:
                signal = 'bearish'  # More CE flow
                confidence = min(85, 50 + (flow_imbalance * 50))
            elif flow_imbalance < -0.3:
                signal = 'bullish'  # More PE flow
                confidence = min(85, 50 + (abs(flow_imbalance) * 50))
            
            # Boost confidence for large flow detection
            if len(large_flow_strikes) > 0:
                confidence = min(95, confidence + 10)
            
            return FeatureResult(
                feature_name='options_flow',
                feature_type=FeatureType.FLOW,
                value=flow_imbalance,
                signal=signal,
                confidence=confidence,
                timestamp=datetime.now(),
                metadata={
                    'total_ce_flow': total_ce_flow,
                    'total_pe_flow': total_pe_flow,
                    'flow_imbalance': flow_imbalance,
                    'large_flow_strikes': large_flow_strikes,
                    'large_flow_count': len(large_flow_strikes),
                    'total_flow': total_ce_flow + total_pe_flow
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze options flow: {e}")
            return None
    
    def _analyze_market_microstructure(self, market_data: Dict[str, Any]) -> Optional[FeatureResult]:
        """Analyze market microstructure and order book dynamics."""
        try:
            # This would typically use order book data
            # For now, we'll use proxy indicators from option chain
            
            option_chain = market_data.get('option_chain', {})
            if not option_chain:
                return None
            
            strikes_data = option_chain.get('strikes', {})
            spot = market_data.get('spot', 0)
            
            if not strikes_data or spot == 0:
                return None
            
            # Calculate bid-ask spread proxy (using IV differences)
            spread_values = []
            for strike, data in strikes_data.items():
                ce_data = data.get('CE', {})
                pe_data = data.get('PE', {})
                
                ce_bid = ce_data.get('bid', 0)
                ce_ask = ce_data.get('ask', 0)
                pe_bid = pe_data.get('bid', 0)
                pe_ask = pe_data.get('ask', 0)
                
                if ce_bid > 0 and ce_ask > 0:
                    ce_spread = (ce_ask - ce_bid) / ce_bid
                    spread_values.append(ce_spread)
                
                if pe_bid > 0 and pe_ask > 0:
                    pe_spread = (pe_ask - pe_bid) / pe_bid
                    spread_values.append(pe_spread)
            
            if not spread_values:
                return None
            
            # Calculate microstructure metrics
            avg_spread = np.mean(spread_values)
            spread_volatility = np.std(spread_values)
            
            # Order imbalance proxy (using volume differences)
            volume_imbalance = 0
            volume_data = []
            for strike, data in strikes_data.items():
                ce_volume = data.get('CE', {}).get('volume', 0)
                pe_volume = data.get('PE', {}).get('volume', 0)
                
                if ce_volume > 0 or pe_volume > 0:
                    imbalance = (ce_volume - pe_volume) / (ce_volume + pe_volume) if (ce_volume + pe_volume) > 0 else 0
                    volume_imbalance += imbalance
                    volume_data.append(imbalance)
            
            avg_volume_imbalance = volume_imbalance / len(volume_data) if volume_data else 0
            
            # Signal generation
            signal = 'neutral'
            confidence = 50
            
            # High spreads indicate uncertainty
            if avg_spread > 0.02:
                signal = 'neutral'  # High uncertainty
                confidence = 60
            elif avg_spread < 0.005 and avg_volume_imbalance > 0.2:
                signal = 'bullish'
                confidence = min(85, 50 + (0.02 - avg_spread) * 1000 + abs(avg_volume_imbalance) * 20)
            elif avg_spread < 0.005 and avg_volume_imbalance < -0.2:
                signal = 'bearish'
                confidence = min(85, 50 + (0.02 - avg_spread) * 1000 + abs(avg_volume_imbalance) * 20)
            
            return FeatureResult(
                feature_name='market_microstructure',
                feature_type=FeatureType.MICROSTRUCTURE,
                value=avg_spread,
                signal=signal,
                confidence=confidence,
                timestamp=datetime.now(),
                metadata={
                    'avg_spread': avg_spread,
                    'spread_volatility': spread_volatility,
                    'avg_volume_imbalance': avg_volume_imbalance,
                    'spread_samples': len(spread_values),
                    'volume_samples': len(volume_data)
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze market microstructure: {e}")
            return None
    
    def _analyze_correlation_analysis(self, market_data: Dict[str, Any]) -> Optional[FeatureResult]:
        """Analyze correlation with global markets."""
        try:
            # Get global market data
            global_data = market_data.get('global_data', {})
            if not global_data:
                return None
            
            # Extract key correlations
            sgx_nifty_change = global_data.get('sgx_nifty_change', 0)
            dow_change = global_data.get('dow_change', 0)
            usd_inr_change = global_data.get('usd_inr_change', 0)
            crude_change = global_data.get('crude_change', 0)
            
            # Calculate correlation score
            correlation_score = 0
            correlation_factors = []
            
            # SGX Nifty correlation (highest weight)
            if sgx_nifty_change != 0:
                sgx_weight = 0.4
                correlation_score += sgx_nifty_change * sgx_weight
                correlation_factors.append(f"SGX: {sgx_nifty_change:.2f}%")
            
            # Dow Jones correlation
            if dow_change != 0:
                dow_weight = 0.25
                correlation_score += dow_change * dow_weight
                correlation_factors.append(f"DOW: {dow_change:.2f}%")
            
            # USD/INR correlation
            if usd_inr_change != 0:
                usd_weight = 0.2
                correlation_score += (-usd_inr_change) * usd_weight  # Inverted correlation
                correlation_factors.append(f"USD/INR: {usd_inr_change:.2f}%")
            
            # Crude oil correlation
            if crude_change != 0:
                crude_weight = 0.15
                correlation_score += crude_change * crude_weight
                correlation_factors.append(f"CRUDE: {crude_change:.2f}%")
            
            # Signal generation
            signal = 'neutral'
            confidence = 50
            
            if correlation_score > 1.0:
                signal = 'bullish'
                confidence = min(85, 50 + (correlation_score / 2) * 20)
            elif correlation_score < -1.0:
                signal = 'bearish'
                confidence = min(85, 50 + (abs(correlation_score) / 2) * 20)
            
            # Adjust confidence based on data quality
            data_quality = len([f for f in [sgx_nifty_change, dow_change, usd_inr_change, crude_change] if f != 0]) / 4
            confidence = confidence * (0.5 + 0.5 * data_quality)
            
            return FeatureResult(
                feature_name='correlation_analysis',
                feature_type=FeatureType.CORRELATION,
                value=correlation_score,
                signal=signal,
                confidence=confidence,
                timestamp=datetime.now(),
                metadata={
                    'correlation_score': correlation_score,
                    'sgx_nifty_change': sgx_nifty_change,
                    'dow_change': dow_change,
                    'usd_inr_change': usd_inr_change,
                    'crude_change': crude_change,
                    'correlation_factors': correlation_factors,
                    'data_quality': data_quality
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze correlation: {e}")
            return None
    
    def _analyze_momentum_cycles(self, market_data: Dict[str, Any]) -> Optional[FeatureResult]:
        """Analyze momentum cycles and patterns."""
        try:
            candles = market_data.get('candles', {})
            if not candles or len(candles) < 50:
                return None
            
            # Convert to DataFrame if needed
            if isinstance(candles, dict):
                df = pd.DataFrame(candles)
            else:
                df = candles
            
            # Calculate momentum indicators
            df['returns'] = df['close'].pct_change()
            df['momentum_5'] = df['close'].pct_change(5)
            df['momentum_10'] = df['close'].pct_change(10)
            df['momentum_20'] = df['close'].pct_change(20)
            
            # Calculate momentum score
            momentum_score = 0
            momentum_factors = []
            
            # Short-term momentum
            if df['momentum_5'].iloc[-1] > 0.01:
                momentum_score += 0.3
                momentum_factors.append("5-day bullish")
            elif df['momentum_5'].iloc[-1] < -0.01:
                momentum_score -= 0.3
                momentum_factors.append("5-day bearish")
            
            # Medium-term momentum
            if df['momentum_10'].iloc[-1] > 0.02:
                momentum_score += 0.4
                momentum_factors.append("10-day bullish")
            elif df['momentum_10'].iloc[-1] < -0.02:
                momentum_score -= 0.4
                momentum_factors.append("10-day bearish")
            
            # Long-term momentum
            if df['momentum_20'].iloc[-1] > 0.03:
                momentum_score += 0.3
                momentum_factors.append("20-day bullish")
            elif df['momentum_20'].iloc[-1] < -0.03:
                momentum_score -= 0.3
                momentum_factors.append("20-day bearish")
            
            # Calculate momentum consistency
            positive_days = len(df[df['returns'] > 0])
            total_days = len(df[df['returns'] != 0])
            momentum_consistency = positive_days / total_days if total_days > 0 else 0.5
            
            # Signal generation
            signal = 'neutral'
            confidence = 50
            
            if momentum_score > 0.5:
                signal = 'bullish'
                confidence = min(85, 50 + (momentum_score * 30))
            elif momentum_score < -0.5:
                signal = 'bearish'
                confidence = min(85, 50 + (abs(momentum_score) * 30))
            
            # Adjust confidence based on consistency
            if momentum_consistency > 0.6:
                confidence = min(90, confidence + 10)
            elif momentum_consistency < 0.4:
                confidence = min(90, confidence + 10)
            
            return FeatureResult(
                feature_name='momentum_cycles',
                feature_type=FeatureType.MOMENTUM,
                value=momentum_score,
                signal=signal,
                confidence=confidence,
                timestamp=datetime.now(),
                metadata={
                    'momentum_score': momentum_score,
                    'momentum_5': df['momentum_5'].iloc[-1],
                    'momentum_10': df['momentum_10'].iloc[-1],
                    'momentum_20': df['momentum_20'].iloc[-1],
                    'momentum_consistency': momentum_consistency,
                    'momentum_factors': momentum_factors,
                    'positive_days': positive_days,
                    'total_days': total_days
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze momentum cycles: {e}")
            return None
    
    def _analyze_support_resistance(self, market_data: Dict[str, Any]) -> Optional[FeatureResult]:
        """Analyze support and resistance levels."""
        try:
            candles = market_data.get('candles', {})
            option_chain = market_data.get('option_chain', {})
            
            if not candles or len(candles) < 20:
                return None
            
            # Convert to DataFrame if needed
            if isinstance(candles, dict):
                df = pd.DataFrame(candles)
            else:
                df = candles
            
            current_price = df['close'].iloc[-1]
            
            # Calculate key levels
            high_20 = df['high'].rolling(20).max().iloc[-1]
            low_20 = df['low'].rolling(20).min().iloc[-1]
            high_10 = df['high'].rolling(10).max().iloc[-1]
            low_10 = df['low'].rolling(10).min().iloc[-1]
            
            # Calculate distance from key levels
            distance_to_resistance = (high_20 - current_price) / current_price
            distance_to_support = (current_price - low_20) / current_price
            
            # Option chain support/resistance
            oi_support = 0
            oi_resistance = 0
            if option_chain:
                strikes_data = option_chain.get('strikes', {})
                for strike, data in strikes_data.items():
                    if strike < current_price:
                        pe_oi = data.get('PE', {}).get('oi', 0)
                        oi_support += pe_oi
                    else:
                        ce_oi = data.get('CE', {}).get('oi', 0)
                        oi_resistance += ce_oi
            
            # Calculate support/resistance score
            sr_score = 0
            
            # Price position relative to ranges
            if distance_to_support < 0.02:
                sr_score -= 0.4  # Near support
            elif distance_to_resistance < 0.02:
                sr_score += 0.4  # Near resistance
            
            # OI support/resistance
            if oi_support > oi_resistance * 1.5:
                sr_score -= 0.3  # Strong OI support
            elif oi_resistance > oi_support * 1.5:
                sr_score += 0.3  # Strong OI resistance
            
            # Signal generation
            signal = 'neutral'
            confidence = 50
            
            if sr_score > 0.3:
                signal = 'bearish'  # Near resistance
                confidence = min(85, 50 + (sr_score * 40))
            elif sr_score < -0.3:
                signal = 'bullish'  # Near support
                confidence = min(85, 50 + (abs(sr_score) * 40))
            
            # Adjust confidence based on OI strength
            oi_strength = (oi_support + oi_resistance) / 1000000  # Normalize
            if oi_strength > 1:
                confidence = min(90, confidence + 10)
            
            return FeatureResult(
                feature_name='support_resistance',
                feature_type=FeatureType.STRUCTURE,
                value=sr_score,
                signal=signal,
                confidence=confidence,
                timestamp=datetime.now(),
                metadata={
                    'sr_score': sr_score,
                    'current_price': current_price,
                    'high_20': high_20,
                    'low_20': low_20,
                    'high_10': high_10,
                    'low_10': low_10,
                    'distance_to_support': distance_to_support,
                    'distance_to_resistance': distance_to_resistance,
                    'oi_support': oi_support,
                    'oi_resistance': oi_resistance,
                    'oi_strength': oi_strength
                }
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze support/resistance: {e}")
            return None
    
    def _calculate_pcr_for_strikes(self, strikes_data: Dict[str, Any], strikes: List[float]) -> float:
        """Calculate PCR for specific strikes."""
        try:
            total_pe_oi = 0
            total_ce_oi = 0
            
            for strike in strikes:
                if strike in strikes_data:
                    data = strikes_data[strike]
                    total_pe_oi += data.get('PE', {}).get('oi', 0)
                    total_ce_oi += data.get('CE', {}).get('oi', 0)
            
            return total_pe_oi / total_ce_oi if total_ce_oi > 0 else 0
            
        except Exception as e:
            self.logger.error(f"Failed to calculate PCR for strikes: {e}")
            return 0
    
    def _calculate_gamma(self, S: float, K: float, T_days: float, iv_pct: float) -> float:
        """Calculate Black-Scholes gamma."""
        try:
            import math
            
            T = max(float(T_days), 0.25) / 365.0
            sigma = max(float(iv_pct), 5.0) / 100.0
            
            d1 = (math.log(S / K) + (0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
            
            # Black-Scholes gamma formula
            gamma = (1 / (S * sigma * math.sqrt(T))) * (1 / math.sqrt(2 * math.pi)) * math.exp(-d1 ** 2 / 2)
            
            return gamma
            
        except Exception as e:
            self.logger.error(f"Failed to calculate gamma: {e}")
            return 0.0001
    
    def _get_feature_momentum(self, feature_name: str, metric_name: str, current_value: float) -> float:
        """Get momentum for a feature metric."""
        try:
            if feature_name not in self.feature_history or len(self.feature_history[feature_name]) < 2:
                return 0
            
            recent_history = self.feature_history[feature_name][-10:]  # Last 10 values
            
            if len(recent_history) < 2:
                return 0
            
            # Get previous value
            previous_value = recent_history[-2].metadata.get(metric_name, current_value)
            
            # Calculate momentum
            momentum = (current_value - previous_value) / previous_value if previous_value != 0 else 0
            
            return momentum
            
        except Exception as e:
            self.logger.error(f"Failed to get feature momentum: {e}")
            return 0
    
    def get_feature_summary(self) -> Dict[str, Any]:
        """Get summary of all features."""
        try:
            summary = {
                'enabled_features': self.enabled_features,
                'feature_count': len(self.enabled_features),
                'feature_weights': self.feature_weights,
                'feature_history_lengths': {
                    name: len(history) for name, history in self.feature_history.items()
                },
                'last_update': datetime.now().isoformat()
            }
            
            return summary
            
        except Exception as e:
            self.logger.error(f"Failed to get feature summary: {e}")
            return {}
    
    def get_feature_trends(self, feature_name: str, periods: int = 10) -> List[Dict[str, Any]]:
        """Get trend analysis for a specific feature."""
        try:
            if feature_name not in self.feature_history:
                return []
            
            history = self.feature_history[feature_name][-periods:]
            
            trends = []
            for i, result in enumerate(history):
                trend_data = {
                    'timestamp': result.timestamp.isoformat(),
                    'value': result.value,
                    'signal': result.signal,
                    'confidence': result.confidence
                }
                trends.append(trend_data)
            
            return trends
            
        except Exception as e:
            self.logger.error(f"Failed to get feature trends: {e}")
            return []
