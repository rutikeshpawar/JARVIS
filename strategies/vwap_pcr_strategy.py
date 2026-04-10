"""
VWAP + PCR Confirmation strategy for JARVIS Nifty 50 Options AI.

Combines VWAP bounces with PCR confirmation for mean reversion trading.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Dict, Any, List

from strategies.base_strategy import BaseStrategy, TradeSetup
from utils.logger import get_logger
from utils.time_utils import market_time

logger = get_logger(__name__)


class VWAPPCRStrategy(BaseStrategy):
    """VWAP + PCR Confirmation strategy."""
    
    def generate_setup(self, signals: Dict[str, Any], candle_data: Dict[str, Any], 
                      option_chain: Dict[str, Any]) -> Optional[TradeSetup]:
        """
        Generate VWAP + PCR trade setup.
        
        Args:
            signals: Dictionary of all active signals
            candle_data: Current candle data with indicators
            option_chain: Current option chain data
        
        Returns:
            TradeSetup or None if no setup
        """
        try:
            current_time = datetime.now()
            
            # Check if both required signals are present
            vwap_signal = signals.get('vwap_bounce')
            pcr_signal = signals.get('pcr_support')
            
            if not vwap_signal or not pcr_signal:
                logger.debug("Missing required VWAP or PCR signals")
                return None
            
            # Check signal directions match
            if vwap_signal.direction != pcr_signal.direction:
                logger.debug(f"Signal direction mismatch: VWAP={vwap_signal.direction}, PCR={pcr_signal.direction}")
                return None
            
            # Check for optional signals
            rsi_signal = signals.get('rsi_cross_50')
            oi_signal = signals.get('oi_at_support')
            
            # Get current market data
            spot = option_chain.get('spot', 0)
            if spot == 0:
                logger.error("Invalid spot price")
                return None
            
            # Determine option type based on direction
            option_type = 'CE' if vwap_signal.direction == 'bullish' else 'PE'
            
            # Select strike
            strike = self.select_strike(vwap_signal.direction, option_chain, spot)
            
            # Get option data
            strikes_data = option_chain.get('strikes', {})
            if strike not in strikes_data or option_type not in strikes_data[strike]:
                logger.error(f"Option data not found for strike {strike} {option_type}")
                return None
            
            option_data = strikes_data[strike][option_type]
            entry_price = option_data.get('ltp', 0)
            
            if entry_price == 0:
                logger.error(f"Invalid option price for strike {strike} {option_type}")
                return None
            
            # Validate option liquidity
            if not self._validate_option_liquidity(option_data):
                logger.debug(f"Insufficient liquidity for strike {strike} {option_type}")
                return None
            
            # Calculate stop loss
            setup = TradeSetup(
                strategy_name='VWAP_PCR',
                direction=vwap_signal.direction,
                option_type=option_type,
                strike=strike,
                entry_price=entry_price,
                stop_loss_price=0,  # Will be calculated below
                targets=[],  # Will be calculated below
                partial_exits=[40, 40, 20],  # From config
                confidence_score=0,  # Will be calculated by scorer
                regime='unknown',  # Will be set by regime detector
                lots=1,  # Will be calculated by position sizer
                signals_used=self._get_used_signals(vwap_signal, pcr_signal, rsi_signal, oi_signal),
                metadata={
                    'vwap_signal': vwap_signal.metadata,
                    'pcr_signal': pcr_signal.metadata,
                    'rsi_signal': rsi_signal.metadata if rsi_signal else None,
                    'oi_signal': oi_signal.metadata if oi_signal else None,
                    'spot': spot,
                    'timestamp': current_time
                }
            )
            
            # Calculate stop loss
            setup.stop_loss_price = self.calculate_stop_loss(setup, candle_data)
            
            # Calculate targets
            setup.targets = self.calculate_targets(entry_price, vwap_signal.direction)
            
            # Validate setup
            if not self.validate_setup(setup):
                logger.debug("Setup validation failed")
                return None
            
            self.last_setup_time = current_time
            logger.info(f"Generated VWAP+PCR setup: {setup.direction} {setup.option_type} {setup.strike} @ {setup.entry_price}")
            
            return setup
            
        except Exception as e:
            self.logger.error(f"Failed to generate VWAP+PCR setup: {e}")
            return None
    
    def _get_used_signals(self, vwap_signal, pcr_signal, rsi_signal, oi_signal) -> List[str]:
        """Get list of signals used for this setup."""
        signals = ['vwap_bounce', 'pcr_support']
        
        if rsi_signal:
            signals.append('rsi_cross_50')
        
        if oi_signal:
            signals.append('oi_at_support')
        
        return signals
    
    def _validate_option_liquidity(self, option_data: Dict[str, Any]) -> bool:
        """Validate option has sufficient liquidity."""
        try:
            # Get minimum OI from config
            filters = self.strategy_params.get('filters', {})
            min_oi = filters.get('min_oi_at_strike', 1000000)  # 10 lakh default
            
            # Check OI
            oi = option_data.get('oi', 0)
            if oi < min_oi:
                return False
            
            # Check bid-ask spread
            bid = option_data.get('bid', 0)
            ask = option_data.get('ask', 0)
            
            if bid > 0 and ask > 0:
                spread = ask - bid
                if spread > 3:  # More than 3 points spread
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to validate option liquidity: {e}")
            return False
    
    def _calculate_strategy_sl(self, setup: TradeSetup, candle_data: Dict[str, Any]) -> float:
        """Calculate VWAP-specific stop loss."""
        try:
            sl_config = self.strategy_params.get('stop_loss', {})
            sl_rule = sl_config.get('vwap_sl_rule', 'candle_close_below_vwap')
            
            if sl_rule == 'candle_close_below_vwap':
                # SL = 5-min candle close below VWAP
                current_vwap = candle_data.get('vwap', 0)
                
                if current_vwap == 0:
                    return setup.entry_price * 0.7  # Default 30% SL
                
                # Convert VWAP SL to option price (approximate)
                # This is a simplified calculation - in practice would use Greeks
                entry_price = setup.entry_price
                spot = setup.metadata.get('spot', 0)
                
                if spot == 0:
                    return setup.entry_price * 0.7
                
                vwap_distance_pct = abs(current_vwap - spot) / spot
                
                # Apply similar percentage move to option
                if setup.direction == 'bullish':
                    sl_option = entry_price * (1 - vwap_distance_pct)
                else:
                    sl_option = entry_price * (1 + vwap_distance_pct)
                
                # Apply maximum SL percentage
                max_sl_pct = sl_config.get('max_sl_pct', 30)
                max_sl = entry_price * (1 - max_sl_pct / 100) if setup.direction == 'bullish' else entry_price * (1 + max_sl_pct / 100)
                
                if setup.direction == 'bullish':
                    return max(sl_option, max_sl)
                else:
                    return min(sl_option, max_sl)
            
            else:
                # Default percentage-based SL
                return setup.entry_price * 0.7  # 30% SL
                
        except Exception as e:
            self.logger.error(f"Failed to calculate strategy SL: {e}")
            return setup.entry_price * 0.7
    
    def _validate_setup_specific(self, setup: TradeSetup) -> bool:
        """Validate VWAP+PCR specific setup requirements."""
        try:
            # Check VWAP slope filter
            vwap_signal = setup.metadata.get('vwap_signal', {})
            vwap_slope = vwap_signal.get('vwap_slope', 0)
            
            filters = self.strategy_params.get('filters', {})
            skip_if_flat = filters.get('skip_if_vwap_flat', True)
            min_slope = self.config.get('trading_hours', {}).get('vwap_slope_min_pts', 2.0)
            
            if skip_if_flat and abs(vwap_slope) < 0.01:
                self.logger.warning(f"VWAP too flat: {vwap_slope:.4f}")
                return False
            
            # Check lunch hour filter
            lunch_filter = filters.get('skip_if_lunch_hour', True)
            if lunch_filter:
                from utils.time_utils import market_time
                current_time = datetime.now().time()
                lunch_start = market_time.parse_time(self.config.get('trading_hours', {}).get('lunch_dead_zone_start', '12:00'))
                lunch_end = market_time.parse_time(self.config.get('trading_hours', {}).get('lunch_dead_zone_end', '13:00'))
                
                if lunch_start <= current_time <= lunch_end:
                    self.logger.warning("Skipping trade during lunch hour")
                    return False
            
            # Check PCR extreme filters
            pcr_signal = setup.metadata.get('pcr_signal', {})
            pcr_value = pcr_signal.get('pcr_value', 1.0)
            
            extreme_bullish = filters.get('pcr_extreme_bullish', 1.5)
            extreme_bearish = filters.get('pcr_extreme_bearish', 0.5)
            
            # For mean reversion, extreme PCR might indicate reversal opportunity
            # But could also indicate strong trend - be careful
            if pcr_value >= extreme_bullish:
                self.logger.info(f"Extreme bullish PCR: {pcr_value:.2f} - potential reversal play")
            elif pcr_value <= extreme_bearish:
                self.logger.info(f"Extreme bearish PCR: {pcr_value:.2f} - potential reversal play")
            
            # Check RSI confirmation if available
            rsi_signal = setup.metadata.get('rsi_signal')
            if rsi_signal:
                rsi = rsi_signal.get('rsi_value', 50)
                entry_params = self.strategy_params.get('entry', {})
                
                if setup.direction == 'bullish':
                    rsi_range = entry_params.get('rsi_bullish_range', [45, 65])
                    min_rsi, max_rsi = rsi_range
                    
                    if not (min_rsi <= rsi <= max_rsi):
                        self.logger.warning(f"RSI not in bullish range: {rsi:.1f}")
                        return False
                else:
                    rsi_range = entry_params.get('rsi_bearish_range', [35, 55])
                    min_rsi, max_rsi = rsi_range
                    
                    if not (min_rsi <= rsi <= max_rsi):
                        self.logger.warning(f"RSI not in bearish range: {rsi:.1f}")
                        return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to validate VWAP+PCR setup: {e}")
            return False
    
    def should_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> Optional[str]:
        """
        Check VWAP+PCR specific exit conditions.
        
        Args:
            position: Current position data
            current_data: Current market data
        
        Returns:
            Exit reason or None if should hold
        """
        try:
            # Check base exit conditions first
            base_exit = super().should_exit(position, current_data)
            if base_exit:
                return base_exit
            
            # VWAP-specific exit: candle close below/above VWAP
            vwap_exit = self._check_vwap_cross_exit(position, current_data)
            if vwap_exit:
                return "vwap_cross"
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check VWAP+PCR exit conditions: {e}")
            return None
    
    def _check_vwap_cross_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> bool:
        """Check if price has crossed VWAP (exit condition)."""
        try:
            current_price = current_data.get('close', 0)
            current_vwap = current_data.get('vwap', 0)
            direction = position.get('direction', '')
            
            if current_vwap == 0:
                return False
            
            # Check for VWAP cross
            if direction == 'bullish':
                # For bullish position, exit if candle closes below VWAP
                return current_price < current_vwap
            else:
                # For bearish position, exit if candle closes above VWAP
                return current_price > current_vwap
                
        except Exception as e:
            self.logger.error(f"Failed to check VWAP cross exit: {e}")
            return False
    
    def get_strategy_metrics(self) -> Dict[str, Any]:
        """Get VWAP+PCR specific performance metrics."""
        try:
            base_status = self.get_strategy_status()
            
            # Add VWAP+PCR specific metrics
            vwap_metrics = {
                'vwap_bounce_success_rate': 0.0,  # Would calculate from historical data
                'pcr_confirmation_rate': 0.0,  # Would calculate from historical data
                'avg_vwap_slope': 0.0,  # Would calculate from historical data
                'best_time_window': '10:30-14:30',  # From config
                'required_signals': ['vwap_bounce', 'pcr_support'],
                'optional_signals': ['rsi_cross_50', 'oi_at_support']
            }
            
            return {**base_status, **vwap_metrics}
            
        except Exception as e:
            self.logger.error(f"Failed to get VWAP+PCR metrics: {e}")
            return self.get_strategy_status()
