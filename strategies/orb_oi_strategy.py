"""
ORB + OI Confirmation strategy for JARVIS Nifty 50 Options AI.

Combines opening range breakout with OI confirmation for momentum trading.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Dict, Any, List

from strategies.base_strategy import BaseStrategy, TradeSetup
from utils.logger import get_logger
from utils.time_utils import market_time
from indicators.options_data import calculate_option_premium

logger = get_logger(__name__)


class ORBOIStrategy(BaseStrategy):
    """ORB + OI Confirmation strategy."""
    
    def generate_setup(self, signals: Dict[str, Any], candle_data: Dict[str, Any], 
                      option_chain: Dict[str, Any]) -> Optional[TradeSetup]:
        """
        Generate ORB + OI trade setup.
        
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
            orb_signal = signals.get('orb_breakout')
            oi_signal = signals.get('oi_direction_confirm')
            
            if not orb_signal or not oi_signal:
                logger.debug("Missing required ORB or OI signals")
                return None
            
            # Check signal directions match
            if orb_signal.direction != oi_signal.direction:
                logger.debug(f"Signal direction mismatch: ORB={orb_signal.direction}, OI={oi_signal.direction}")
                return None
            
            # Get current market data
            spot = option_chain.get('spot', 0)
            if spot == 0:
                logger.error("Invalid spot price")
                return None
            
            # Determine option type based on direction
            option_type = 'CE' if orb_signal.direction == 'bullish' else 'PE'
            
            # Select strike
            strike = self.select_strike(orb_signal.direction, option_chain, spot)
            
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
                strategy_name='ORB_OI',
                direction=orb_signal.direction,
                option_type=option_type,
                strike=strike,
                entry_price=entry_price,
                stop_loss_price=0,  # Will be calculated below
                targets=[],  # Will be calculated below
                partial_exits=[40, 40, 20],  # From config
                confidence_score=0,  # Will be calculated by scorer
                regime='unknown',  # Will be set by regime detector
                lots=1,  # Will be calculated by position sizer
                signals_used=['orb_breakout', 'oi_direction_confirm'],
                metadata={
                    'orb_signal': orb_signal.metadata,
                    'oi_signal': oi_signal.metadata,
                    'spot': spot,
                    'timestamp': current_time
                }
            )
            
            # Calculate stop loss
            setup.stop_loss_price = self.calculate_stop_loss(setup, candle_data)
            
            # Calculate targets
            setup.targets = self.calculate_targets(entry_price, orb_signal.direction)
            
            # Validate setup
            if not self.validate_setup(setup):
                logger.debug("Setup validation failed")
                return None
            
            self.last_setup_time = current_time
            logger.info(f"Generated ORB+OI setup: {setup.direction} {setup.option_type} {setup.strike} @ {setup.entry_price}")
            
            return setup
            
        except Exception as e:
            self.logger.error(f"Failed to generate ORB+OI setup: {e}")
            return None
    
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
        """Calculate ORB-specific stop loss."""
        try:
            sl_config = self.strategy_params.get('stop_loss', {})
            sl_rule = sl_config.get('orb_sl_rule', 'price_re_enters_range')
            
            if sl_rule == 'price_re_enters_range':
                # SL = Nifty re-enters OR range
                orb_high = setup.metadata.get('orb_signal', {}).get('orb_high', 0)
                orb_low = setup.metadata.get('orb_signal', {}).get('orb_low', 0)
                spot = setup.metadata.get('spot', 0)
                
                if setup.direction == 'bullish':
                    # For bullish, SL is below OR low
                    sl_spot = orb_low
                else:
                    # For bearish, SL is above OR high
                    sl_spot = orb_high
                
                # Convert spot SL to option price using Black-Scholes
                entry_price = setup.entry_price
                
                # Get expiry days and VIX for Black-Scholes
                days_to_expiry = 3  # Default to weekly expiry
                current_vix = self.data_manager.get_india_vix()
                
                # Calculate option premium at SL spot level
                sl_premium = calculate_option_premium(
                    spot=sl_spot,
                    strike=setup.strike,
                    expiry_days=days_to_expiry,
                    vix=current_vix,
                    option_type=setup.option_type
                )
                
                sl_option = sl_premium
                
                # Apply maximum SL percentage
                max_sl_pct = sl_config.get('max_sl_pct', 25)
                max_sl = entry_price * (1 - max_sl_pct / 100) if setup.direction == 'bullish' else entry_price * (1 + max_sl_pct / 100)
                
                if setup.direction == 'bullish':
                    return max(sl_option, max_sl)
                else:
                    return min(sl_option, max_sl)
            
            else:
                # Default percentage-based SL
                return setup.entry_price * 0.75  # 25% SL
                
        except Exception as e:
            self.logger.error(f"Failed to calculate strategy SL: {e}")
            return setup.entry_price * 0.75
    
    def _validate_setup_specific(self, setup: TradeSetup) -> bool:
        """Validate ORB+OI specific setup requirements."""
        try:
            # Check if ORB range is reasonable
            orb_range_pct = setup.metadata.get('orb_signal', {}).get('orb_range_pct', 0)
            max_range_pct = self.config.get('trading_hours', {}).get('orb_max_range_pct', 0.8)
            
            if orb_range_pct > max_range_pct:
                self.logger.warning(f"ORB range too wide: {orb_range_pct:.2f}%")
                return False
            
            # Check VIX filter
            vix = self.data_manager.get_india_vix()
            vix_filter = self.strategy_params.get('filters', {}).get('skip_if_vix_above', 18)
            
            if vix > vix_filter:
                self.logger.warning(f"VIX too high: {vix:.2f} > {vix_filter}")
                return False
            
            # Check expiry day filter
            from utils.time_utils import market_time
            if market_time.is_expiry_day():
                expiry_filter = self.strategy_params.get('filters', {}).get('skip_if_expiry_day', True)
                if expiry_filter:
                    self.logger.warning("Skipping trade on expiry day")
                    return False
            
            # Check CPR filter
            cpr_data = self.data_manager.get_cpr_levels()
            cpr_type = cpr_data.get('cpr_type', 'normal')
            cpr_filter = self.strategy_params.get('filters', {}).get('skip_if_wide_cpr', True)
            
            if cpr_filter and cpr_type in ['wide', 'very_wide']:
                self.logger.warning(f"Skipping trade due to wide CPR: {cpr_type}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to validate ORB+OI setup: {e}")
            return False
    
    def should_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> Optional[str]:
        """
        Check ORB+OI specific exit conditions.
        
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
            
            # ORB-specific exit: price re-enters OR range
            orb_exit = self._check_orb_range_exit(position, current_data)
            if orb_exit:
                return "orb_re_entry"
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check ORB+OI exit conditions: {e}")
            return None
    
    def _check_orb_range_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> bool:
        """Check if price has re-entered OR range (exit condition)."""
        try:
            # This would need the original OR range from the setup
            # For now, implement a simplified version
            
            current_price = current_data.get('close', 0)
            direction = position.get('direction', '')
            
            # Get OR range from position metadata
            orb_high = position.get('metadata', {}).get('orb_signal', {}).get('orb_high', 0)
            orb_low = position.get('metadata', {}).get('orb_signal', {}).get('orb_low', 0)
            
            if orb_high == 0 or orb_low == 0:
                return False
            
            # Check if price re-entered OR range
            if direction == 'bullish':
                # For bullish position, exit if price goes below OR low
                return current_price < orb_low
            else:
                # For bearish position, exit if price goes above OR high
                return current_price > orb_high
                
        except Exception as e:
            self.logger.error(f"Failed to check ORB range exit: {e}")
            return False
    
    def get_strategy_metrics(self) -> Dict[str, Any]:
        """Get ORB+OI specific performance metrics."""
        try:
            base_status = self.get_strategy_status()
            
            # Add ORB+OI specific metrics
            orb_metrics = {
                'orb_success_rate': 0.0,  # Would calculate from historical data
                'oi_confirmation_rate': 0.0,  # Would calculate from historical data
                'avg_orb_range_pct': 0.0,  # Would calculate from historical data
                'best_time_window': '09:20-10:30',  # From config
                'required_signals': ['orb_breakout', 'oi_direction_confirm'],
                'optional_signals': ['volume_spike', 'global_correlation']
            }
            
            return {**base_status, **orb_metrics}
            
        except Exception as e:
            self.logger.error(f"Failed to get ORB+OI metrics: {e}")
            return self.get_strategy_status()
