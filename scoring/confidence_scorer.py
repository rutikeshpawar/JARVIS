"""
Confidence scoring system for JARVIS Nifty 50 Options AI.

Calculates confidence scores for trade setups based on multiple factors.
"""
from __future__ import annotations

from typing import Dict, Any, List
from datetime import datetime

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import market_time

logger = get_logger(__name__)


class ConfidenceScorer:
    """Confidence scoring engine for trade setups."""
    
    def __init__(self, config_obj) -> None:
        self.config = config_obj
        self.logger = get_logger(__name__)
        
        # Load confidence weights
        self.weights = self.config.get('confidence', {}).get('weights', {})
        
        # Load thresholds
        self.min_score_trade = self.config.get('confidence', {}).get('min_score_trade', 65)
        self.min_score_2nd_trade = self.config.get('confidence', {}).get('min_score_2nd_trade', 75)
        self.full_size_threshold = self.config.get('confidence', {}).get('full_size_threshold', 75)
        self.half_size_threshold = self.config.get('confidence', {}).get('half_size_threshold', 65)
    
    def calculate_confidence_score(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                                 signals: Dict[str, Any]) -> int:
        """
        Calculate overall confidence score for a trade setup.
        
        Args:
            setup: Trade setup data
            market_data: Current market data
            signals: Signal data
        
        Returns:
            Confidence score (0-100)
        """
        try:
            # Calculate individual factor scores
            factor_scores = {}
            
            # 1. OI confirmation score
            factor_scores['oi_confirmation'] = self._calculate_oi_score(setup, market_data, signals)
            
            # 2. PCR support score
            factor_scores['pcr_support'] = self._calculate_pcr_score(setup, market_data, signals)
            
            # 3. Technical alignment score
            factor_scores['technical_alignment'] = self._calculate_technical_score(setup, market_data, signals)
            
            # 4. Volume spike score
            factor_scores['volume_spike'] = self._calculate_volume_score(setup, market_data, signals)
            
            # 5. IV rank favorability score
            factor_scores['iv_rank_favorable'] = self._calculate_iv_score(setup, market_data, signals)
            
            # 6. Global correlation score
            factor_scores['global_correlation'] = self._calculate_global_score(setup, market_data, signals)
            
            # 7. Regime fit score
            factor_scores['regime_fit'] = self._calculate_regime_score(setup, market_data, signals)
            
            # 8. News sentiment score
            factor_scores['news_sentiment'] = self._calculate_sentiment_score(setup, market_data, signals)
            
            # Calculate weighted average
            total_score = 0
            total_weight = 0
            
            for factor, score in factor_scores.items():
                weight = self.weights.get(factor, 0)
                if weight > 0:
                    total_score += score * weight
                    total_weight += weight
            
            # Normalize to 0-100
            if total_weight > 0:
                confidence_score = int(total_score / total_weight)
            else:
                confidence_score = 50  # Default
            
            # Apply time-based adjustments
            confidence_score = self._apply_time_adjustments(confidence_score, setup, market_data)
            
            # Apply regime adjustments
            confidence_score = self._apply_regime_adjustments(confidence_score, setup, market_data)
            
            # Clamp to valid range
            confidence_score = max(0, min(100, confidence_score))
            
            self.logger.debug(f"Confidence score breakdown: {factor_scores}, final: {confidence_score}")
            
            return confidence_score
            
        except Exception as e:
            self.logger.error(f"Failed to calculate confidence score: {e}")
            return 50
    
    def _calculate_oi_score(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                           signals: Dict[str, Any]) -> int:
        """Calculate OI confirmation score."""
        try:
            # Check for OI direction signal
            oi_signal = signals.get('oi_direction_confirm')
            if not oi_signal:
                return 30  # No OI confirmation
            
            # Base score from OI signal strength
            base_score = int(oi_signal.strength)
            
            # Bonus for strong OI ratio
            oi_metadata = oi_signal.metadata
            pe_ce_ratio = oi_metadata.get('pe_ce_ratio', 1.0)
            total_pe_change = oi_metadata.get('total_pe_change', 0)
            total_ce_change = oi_metadata.get('total_ce_change', 0)
            
            # Strong OI change bonus
            total_change = abs(total_pe_change) + abs(total_ce_change)
            if total_change > 10000000:  # > 1 crore
                base_score = min(100, base_score + 10)
            elif total_change > 5000000:  # > 50 lakh
                base_score = min(100, base_score + 5)
            
            # Direction consistency bonus
            if setup.get('direction') == oi_signal.direction:
                base_score = min(100, base_score + 5)
            
            return base_score
            
        except Exception as e:
            self.logger.error(f"Failed to calculate OI score: {e}")
            return 50
    
    def _calculate_pcr_score(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                           signals: Dict[str, Any]) -> int:
        """Calculate PCR support score."""
        try:
            # Check for PCR signal
            pcr_signal = signals.get('pcr_support')
            if not pcr_signal:
                return 30  # No PCR support
            
            # Base score from PCR signal strength
            base_score = int(pcr_signal.strength)
            
            # PCR value bonus
            pcr_value = pcr_signal.metadata.get('pcr_value', 1.0)
            pcr_level = pcr_signal.metadata.get('pcr_level', 'normal')
            
            if pcr_level == 'extreme':
                base_score = min(100, base_score + 15)  # Strong bonus for extreme PCR
            elif pcr_level == 'normal':
                base_score = min(100, base_score + 5)
            
            # PCR momentum bonus
            pcr_change = pcr_signal.metadata.get('pcr_change', 0)
            if setup.get('direction') == 'bullish' and pcr_change > 0:
                base_score = min(100, base_score + 5)  # PCR increasing for bullish
            elif setup.get('direction') == 'bearish' and pcr_change < 0:
                base_score = min(100, base_score + 5)  # PCR decreasing for bearish
            
            return base_score
            
        except Exception as e:
            self.logger.error(f"Failed to calculate PCR score: {e}")
            return 50
    
    def _calculate_technical_score(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                                 signals: Dict[str, Any]) -> int:
        """Calculate technical alignment score."""
        try:
            score = 50  # Base score
            
            # Check for technical signals
            orb_signal = signals.get('orb_breakout')
            vwap_signal = signals.get('vwap_bounce')
            supertrend_signal = signals.get('supertrend_flip')
            
            # Add scores for technical signals
            if orb_signal and orb_signal.direction == setup.get('direction'):
                score = min(100, score + int(orb_signal.strength * 0.3))
            
            if vwap_signal and vwap_signal.direction == setup.get('direction'):
                score = min(100, score + int(vwap_signal.strength * 0.3))
            
            if supertrend_signal and supertrend_signal.direction == setup.get('direction'):
                score = min(100, score + int(supertrend_signal.strength * 0.3))
            
            # EMA alignment bonus
            current_data = market_data.get('candle_data', {})
            if current_data:
                ema_9 = current_data.get('ema_9', 0)
                ema_21 = current_data.get('ema_21', 0)
                ema_50 = current_data.get('ema_50', 0)
                current_price = current_data.get('close', 0)
                
                if setup.get('direction') == 'bullish':
                    if current_price > ema_9 > ema_21 > ema_50:
                        score = min(100, score + 10)
                    elif current_price > ema_9 > ema_21:
                        score = min(100, score + 5)
                else:  # bearish
                    if current_price < ema_9 < ema_21 < ema_50:
                        score = min(100, score + 10)
                    elif current_price < ema_9 < ema_21:
                        score = min(100, score + 5)
            
            # RSI bonus
            rsi = current_data.get('rsi_14', 50)
            if 40 <= rsi <= 60:  # Neutral RSI is good for continuation
                score = min(100, score + 5)
            elif 30 <= rsi <= 70:  # Acceptable range
                score = min(100, score + 2)
            
            return score
            
        except Exception as e:
            self.logger.error(f"Failed to calculate technical score: {e}")
            return 50
    
    def _calculate_volume_score(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                              signals: Dict[str, Any]) -> int:
        """Calculate volume spike score."""
        try:
            current_data = market_data.get('candle_data', {})
            if not current_data:
                return 50
            
            current_volume = current_data.get('volume', 0)
            volume_avg = current_data.get('volume_sma_20', current_volume)
            
            if volume_avg == 0:
                return 50
            
            volume_ratio = current_volume / volume_avg
            
            # Score based on volume ratio
            if volume_ratio >= 2.0:
                return 100  # Very strong volume
            elif volume_ratio >= 1.5:
                return 85  # Strong volume
            elif volume_ratio >= 1.2:
                return 70  # Good volume
            elif volume_ratio >= 1.0:
                return 55  # Normal volume
            elif volume_ratio >= 0.8:
                return 40  # Low volume
            else:
                return 25  # Very low volume
                
        except Exception as e:
            self.logger.error(f"Failed to calculate volume score: {e}")
            return 50
    
    def _calculate_iv_score(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                          signals: Dict[str, Any]) -> int:
        """Calculate IV rank favorability score."""
        try:
            # Get IV rank
            vix = market_data.get('vix', 15)
            
            # Score based on VIX level
            if vix <= 12:
                return 40  # Very low IV - options cheap but might indicate complacency
            elif vix <= 16:
                return 70  # Low IV - favorable for option buying
            elif vix <= 20:
                return 85  # Normal IV - good balance
            elif vix <= 25:
                return 60  # High IV - expensive options
            else:
                return 30  # Very high IV - risk-off environment
                
        except Exception as e:
            self.logger.error(f"Failed to calculate IV score: {e}")
            return 50
    
    def _calculate_global_score(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                             signals: Dict[str, Any]) -> int:
        """Calculate global correlation score."""
        try:
            global_signal = signals.get('global_correlation')
            if not global_signal:
                return 50  # No global signal
            
            # Base score from global signal strength
            base_score = int(global_signal.strength)
            
            # Alignment bonus
            if setup.get('direction') == global_signal.direction:
                base_score = min(100, base_score + 10)
            
            # Alignment count bonus
            alignment_count = global_signal.metadata.get('alignment_count', 0)
            if alignment_count >= 3:
                base_score = min(100, base_score + 10)
            elif alignment_count >= 2:
                base_score = min(100, base_score + 5)
            
            return base_score
            
        except Exception as e:
            self.logger.error(f"Failed to calculate global score: {e}")
            return 50
    
    def _calculate_regime_score(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                              signals: Dict[str, Any]) -> int:
        """Calculate regime fit score."""
        try:
            # Get current regime (would come from regime detector)
            current_regime = market_data.get('regime', 'unknown')
            strategy_name = setup.get('strategy_name', '')
            
            # Regime-strategy mapping
            regime_scores = {
                'momentum_up': {
                    'ORB_OI': 90,
                    'Supertrend_OI': 85,
                    'VWAP_PCR': 60
                },
                'momentum_down': {
                    'ORB_OI': 90,
                    'Supertrend_OI': 85,
                    'VWAP_PCR': 60
                },
                'mean_reversion': {
                    'VWAP_PCR': 90,
                    'ORB_OI': 50,
                    'Supertrend_OI': 40
                },
                'low_vol_squeeze': {
                    'ORB_OI': 85,
                    'Supertrend_OI': 70,
                    'VWAP_PCR': 50
                },
                'crisis': {
                    'VWAP_PCR': 40,
                    'ORB_OI': 20,
                    'Supertrend_OI': 20
                }
            }
            
            if current_regime in regime_scores and strategy_name in regime_scores[current_regime]:
                return regime_scores[current_regime][strategy_name]
            else:
                return 50  # Default score
                
        except Exception as e:
            self.logger.error(f"Failed to calculate regime score: {e}")
            return 50
    
    def _calculate_sentiment_score(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                                 signals: Dict[str, Any]) -> int:
        """Calculate news sentiment score."""
        try:
            sentiment_data = market_data.get('sentiment', {})
            if not sentiment_data:
                return 50  # No sentiment data
            
            overall_sentiment = sentiment_data.get('overall', 'neutral')
            confidence_addition = sentiment_data.get('confidence_addition', 0)
            
            # Base score from confidence addition
            base_score = 50 + confidence_addition
            
            # Sentiment alignment bonus
            if overall_sentiment == 'bullish' and setup.get('direction') == 'bullish':
                base_score = min(100, base_score + 10)
            elif overall_sentiment == 'bearish' and setup.get('direction') == 'bearish':
                base_score = min(100, base_score + 10)
            elif overall_sentiment == 'alert':
                base_score = max(0, base_score - 20)  # Penalty for alert
            
            return max(0, min(100, base_score))
            
        except Exception as e:
            self.logger.error(f"Failed to calculate sentiment score: {e}")
            return 50
    
    def _apply_time_adjustments(self, score: int, setup: Dict[str, Any], market_data: Dict[str, Any]) -> int:
        """Apply time-based adjustments to score."""
        try:
            current_time = datetime.now().time()
            
            # Time weight from market_time utility
            time_weight = market_time.get_time_weight()
            
            # Apply time adjustment
            if time_weight == 1.0:
                return score  # No adjustment for optimal time
            elif time_weight == 0.0:
                return max(0, score - 20)  # Penalty for dead zone
            else:
                return max(0, score - int((1 - time_weight) * 10))  # Partial penalty
                
        except Exception as e:
            self.logger.error(f"Failed to apply time adjustments: {e}")
            return score
    
    def _apply_regime_adjustments(self, score: int, setup: Dict[str, Any], market_data: Dict[str, Any]) -> int:
        """Apply regime-based adjustments to score."""
        try:
            # Get regime parameters
            regime_name = market_data.get('regime', 'unknown')
            regime_config = self.config.get('regime_params', {}).get('regimes', {}).get(regime_name, {})
            
            confidence_boost = regime_config.get('confidence_boost', 0)
            
            # Apply regime boost/penalty
            adjusted_score = score + confidence_boost
            
            return max(0, min(100, adjusted_score))
            
        except Exception as e:
            self.logger.error(f"Failed to apply regime adjustments: {e}")
            return score
    
    def should_take_trade(self, confidence_score: int, trade_count_today: int = 0) -> bool:
        """
        Determine if trade should be taken based on confidence score.
        
        Args:
            confidence_score: Calculated confidence score
            trade_count_today: Number of trades already taken today
        
        Returns:
            True if trade should be taken
        """
        try:
            # Check minimum score requirement
            min_required = self.min_score_2nd_trade if trade_count_today > 0 else self.min_score_trade
            
            if confidence_score < min_required:
                self.logger.debug(f"Confidence score too low: {confidence_score} < {min_required}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to evaluate trade decision: {e}")
            return False
    
    def get_position_size(self, confidence_score: int, max_lots: int) -> int:
        """
        Determine position size based on confidence score.
        
        Args:
            confidence_score: Calculated confidence score
            max_lots: Maximum allowed lots
        
        Returns:
            Number of lots to trade
        """
        try:
            if confidence_score >= self.full_size_threshold:
                return max_lots
            elif confidence_score >= self.half_size_threshold:
                return max(1, max_lots // 2)
            else:
                return 1  # Minimum size
                
        except Exception as e:
            self.logger.error(f"Failed to determine position size: {e}")
            return 1
    
    def get_score_breakdown(self, setup: Dict[str, Any], market_data: Dict[str, Any], 
                          signals: Dict[str, Any]) -> Dict[str, Any]:
        """
        Get detailed breakdown of confidence score calculation.
        
        Args:
            setup: Trade setup data
            market_data: Current market data
            signals: Signal data
        
        Returns:
            Detailed score breakdown
        """
        try:
            # Calculate individual factor scores
            factor_scores = {}
            
            factor_scores['oi_confirmation'] = self._calculate_oi_score(setup, market_data, signals)
            factor_scores['pcr_support'] = self._calculate_pcr_score(setup, market_data, signals)
            factor_scores['technical_alignment'] = self._calculate_technical_score(setup, market_data, signals)
            factor_scores['volume_spike'] = self._calculate_volume_score(setup, market_data, signals)
            factor_scores['iv_rank_favorable'] = self._calculate_iv_score(setup, market_data, signals)
            factor_scores['global_correlation'] = self._calculate_global_score(setup, market_data, signals)
            factor_scores['regime_fit'] = self._calculate_regime_score(setup, market_data, signals)
            factor_scores['news_sentiment'] = self._calculate_sentiment_score(setup, market_data, signals)
            
            # Calculate weighted average
            total_score = 0
            total_weight = 0
            
            for factor, score in factor_scores.items():
                weight = self.weights.get(factor, 0)
                if weight > 0:
                    total_score += score * weight
                    total_weight += weight
            
            final_score = int(total_score / total_weight) if total_weight > 0 else 50
            
            return {
                'factor_scores': factor_scores,
                'weights': self.weights,
                'raw_score': final_score,
                'final_score': self._apply_time_adjustments(final_score, setup, market_data),
                'thresholds': {
                    'min_score_trade': self.min_score_trade,
                    'min_score_2nd_trade': self.min_score_2nd_trade,
                    'full_size_threshold': self.full_size_threshold,
                    'half_size_threshold': self.half_size_threshold
                }
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get score breakdown: {e}")
            return {}
