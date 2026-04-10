"""
Supertrend + OI Wall strategy for JARVIS Nifty 50 Options AI.

Combines Supertrend flips with OI wall confirmation for trend following.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional, Dict, Any, List

from strategies.base_strategy import BaseStrategy, TradeSetup
from utils.logger import get_logger
from utils.time_utils import market_time

logger = get_logger(__name__)


class SupertrendOIStrategy(BaseStrategy):
    """Supertrend + OI Wall strategy."""
    
    def generate_setup(self, signals: Dict[str, Any], candle_data: Dict[str, Any], 
                      option_chain: Dict[str, Any]) -> Optional[TradeSetup]:
        """
        Generate Supertrend + OI trade setup.
        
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
            supertrend_signal = signals.get('supertrend_flip')
            oi_signal = signals.get('oi_wall_support')
            
            if not supertrend_signal or not oi_signal:
                logger.debug("Missing required Supertrend or OI signals")
                return None
            
            # Check signal directions match
            if supertrend_signal.direction != oi_signal.direction:
                logger.debug(f"Signal direction mismatch: Supertrend={supertrend_signal.direction}, OI={oi_signal.direction}")
                return None
            
            # Check for optional signals
            ema_signal = signals.get('ema_alignment')
            adx_signal = signals.get('adx_trending')
            
            # Get current market data
            spot = option_chain.get('spot', 0)
            if spot == 0:
                logger.error("Invalid spot price")
                return None
            
            # Determine option type based on direction
            option_type = 'CE' if supertrend_signal.direction == 'bullish' else 'PE'
            
            # Select strike
            strike = self.select_strike(supertrend_signal.direction, option_chain, spot)
            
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
                strategy_name='Supertrend_OI',
                direction=supertrend_signal.direction,
                option_type=option_type,
                strike=strike,
                entry_price=entry_price,
                stop_loss_price=0,  # Will be calculated below
                targets=[],  # Will be calculated below
                partial_exits=[0, 0, 100],  # Full position, no partial exits
                confidence_score=0,  # Will be calculated by scorer
                regime='unknown',  # Will be set by regime detector
                lots=1,  # Will be calculated by position sizer
                signals_used=self._get_used_signals(supertrend_signal, oi_signal, ema_signal, adx_signal),
                metadata={
                    'supertrend_signal': supertrend_signal.metadata,
                    'oi_signal': oi_signal.metadata,
                    'ema_signal': ema_signal.metadata if ema_signal else None,
                    'adx_signal': adx_signal.metadata if adx_signal else None,
                    'spot': spot,
                    'timestamp': current_time
                }
            )
            
            # Calculate stop loss
            setup.stop_loss_price = self.calculate_stop_loss(setup, candle_data)
            
            # Calculate targets (wider for trend following)
            setup.targets = self._calculate_trend_targets(entry_price, supertrend_signal.direction)
            
            # Validate setup
            if not self.validate_setup(setup):
                logger.debug("Setup validation failed")
                return None
            
            self.last_setup_time = current_time
            logger.info(f"Generated Supertrend+OI setup: {setup.direction} {setup.option_type} {setup.strike} @ {setup.entry_price}")
            
            return setup
            
        except Exception as e:
            self.logger.error(f"Failed to generate Supertrend+OI setup: {e}")
            return None
    
    def _get_used_signals(self, supertrend_signal, oi_signal, ema_signal, adx_signal) -> List[str]:
        """Get list of signals used for this setup."""
        signals = ['supertrend_flip', 'oi_wall_support']
        
        if ema_signal:
            signals.append('ema_alignment')
        
        if adx_signal:
            signals.append('adx_trending')
        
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
    
    def _calculate_trend_targets(self, entry_price: float, direction: str) -> List[float]:
        """Calculate wider targets for trend following."""
        try:
            exit_config = self.strategy_params.get('exit', {})
            
            # Get wider target percentages for trend following
            t1_pct = exit_config.get('t1_profit_pct', 30)  # Wider than mean reversion
            t2_pct = exit_config.get('t2_profit_pct', 50)
            t3_pct = exit_config.get('t3_profit_pct', 70)
            
            # Calculate targets
            if direction == 'bullish':
                t1 = entry_price * (1 + t1_pct / 100)
                t2 = entry_price * (1 + t2_pct / 100)
                t3 = entry_price * (1 + t3_pct / 100)
            else:
                t1 = entry_price * (1 - t1_pct / 100)
                t2 = entry_price * (1 - t2_pct / 100)
                t3 = entry_price * (1 - t3_pct / 100)
            
            return [t1, t2, t3]  # No T4, ride the trend
            
        except Exception as e:
            self.logger.error(f"Failed to calculate trend targets: {e}")
            # Default wider targets
            if direction == 'bullish':
                return [entry_price * 1.3, entry_price * 1.5, entry_price * 1.7]
            else:
                return [entry_price * 0.7, entry_price * 0.5, entry_price * 0.3]
    
    def _calculate_strategy_sl(self, setup: TradeSetup, candle_data: Dict[str, Any]) -> float:
        """Calculate Supertrend-specific stop loss."""
        try:
            sl_config = self.strategy_params.get('stop_loss', {})
            sl_rule = sl_config.get('supertrend_sl_rule', 'supertrend_flips_opposite')
            
            if sl_rule == 'supertrend_flips_opposite':
                # SL = Supertrend flips opposite direction
                current_supertrend = candle_data.get('supertrend', 0)
                current_direction = candle_data.get('supertrend_direction', 0)
                
                if current_supertrend == 0:
                    return setup.entry_price * 0.7  # Default 30% SL
                
                # For trend following, SL is when Supertrend flips
                # Convert to option price (approximate)
                entry_price = setup.entry_price
                spot = setup.metadata.get('spot', 0)
                
                if spot == 0:
                    return setup.entry_price * 0.7
                
                supertrend_distance_pct = abs(current_supertrend - spot) / spot
                
                # Apply similar percentage move to option
                if setup.direction == 'bullish':
                    sl_option = entry_price * (1 - supertrend_distance_pct * 1.2)  # Extra buffer
                else:
                    sl_option = entry_price * (1 + supertrend_distance_pct * 1.2)
                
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
        """Validate Supertrend+OI specific setup requirements."""
        try:
            # Check trending day filter
            filters = self.strategy_params.get('filters', {})
            only_trending = filters.get('only_on_trending_days', True)
            
            if only_trending:
                # Check CPR is narrow (trending days)
                cpr_data = self.data_manager.get_cpr_levels()
                cpr_type = cpr_data.get('cpr_type', 'normal')
                
                if cpr_type not in ['narrow', 'normal']:
                    self.logger.warning(f"Wide CPR on non-trending day: {cpr_type}")
                    return False
            
                # Check ADX is trending
                current_data = self.data_manager.get_candles('FIVE_MINUTE', 10)
                if not current_data.empty:
                    adx = current_data.iloc[-1].get('adx_14', 0)
                    min_adx = self.config.get('trading_hours', {}).get('adx_min_directional', 20)
                    
                    if adx < min_adx:
                        self.logger.warning(f"ADX too low for trending: {adx:.1f} < {min_adx}")
                        return False
            
            # Check VIX filter
            vix = self.data_manager.get_india_vix()
            vix_filter = filters.get('skip_if_vix_above', 20)
            
            if vix > vix_filter:
                self.logger.warning(f"VIX too high for trend following: {vix:.2f} > {vix_filter}")
                return False
            
            # Check expiry day filter
            if market_time.is_expiry_day():
                expiry_filter = filters.get('skip_if_expiry_day', True)
                if expiry_filter:
                    self.logger.warning("Skipping trend trade on expiry day")
                    return False
            
            # Check EMA alignment for bullish trades
            if setup.direction == 'bullish':
                entry_params = self.strategy_params.get('entry', {})
                ema_above_50 = entry_params.get('ema_above_50', True)
                
                if ema_above_50:
                    current_data = self.data_manager.get_candles('FIVE_MINUTE', 10)
                    if not current_data.empty:
                        ema_50 = current_data.iloc[-1].get('ema_50', 0)
                        spot = setup.metadata.get('spot', 0)
                        
                        if spot <= ema_50:
                            self.logger.warning(f"Price below EMA50 for bullish trade: {spot} <= {ema_50}")
                            return False
            
            # Check ADX minimum
            entry_params = self.strategy_params.get('entry', {})
            min_adx = entry_params.get('adx_min', 20)
            
            current_data = self.data_manager.get_candles('FIVE_MINUTE', 10)
            if not current_data.empty:
                adx = current_data.iloc[-1].get('adx_14', 0)
                
                if adx < min_adx:
                    self.logger.warning(f"ADX too low: {adx:.1f} < {min_adx}")
                    return False
            
            # Check RSI not extreme
            entry_params = self.strategy_params.get('entry', {})
            rsi_range = entry_params.get('rsi_not_extreme', [30, 70])
            min_rsi, max_rsi = rsi_range
            
            current_data = self.data_manager.get_candles('FIVE_MINUTE', 10)
            if not current_data.empty:
                rsi = current_data.iloc[-1].get('rsi_14', 50)
                
                if not (min_rsi <= rsi <= max_rsi):
                    self.logger.warning(f"RSI too extreme: {rsi:.1f}")
                    return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to validate Supertrend+OI setup: {e}")
            return False
    
    def should_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> Optional[str]:
        """
        Check Supertrend+OI specific exit conditions.
        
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
            
            # Supertrend-specific exit: Supertrend flips opposite
            supertrend_exit = self._check_supertrend_flip_exit(position, current_data)
            if supertrend_exit:
                return "supertrend_flip"
            
            # Check OI unwinding (early exit)
            oi_unwind_exit = self._check_oi_unwind_exit(position, current_data)
            if oi_unwind_exit:
                return "oi_unwind"
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check Supertrend+OI exit conditions: {e}")
            return None
    
    def _check_supertrend_flip_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> bool:
        """Check if Supertrend has flipped opposite direction."""
        try:
            current_direction = current_data.get('supertrend_direction', 0)
            entry_direction = position.get('direction', '')
            
            if entry_direction == 'bullish':
                return current_direction == -1  # Supertrend flipped bearish
            else:
                return current_direction == 1   # Supertrend flipped bullish
                
        except Exception as e:
            self.logger.error(f"Failed to check Supertrend flip exit: {e}")
            return False
    
    def _check_oi_unwind_exit(self, position: Dict[str, Any], current_data: Dict[str, Any]) -> bool:
        """Check for OI unwinding at support/resistance."""
        try:
            # This would check if OI at the support/resistance level is dropping
            # For now, implement a simplified version
            
            exit_config = self.strategy_params.get('exit', {})
            override_exit = exit_config.get('override_exit_on_oi_unwind', True)
            
            if not override_exit:
                return False
            
            # Get current option chain
            option_chain = self.data_manager.get_option_chain()
            
            # Check OI at relevant strike
            strike = position.get('strike', 0)
            option_type = position.get('option_type', '')
            
            strikes_data = option_chain.get('strikes', {})
            if strike not in strikes_data or option_type not in strikes_data[strike]:
                return False
            
            option_data = strikes_data[strike][option_type]
            current_oi = option_data.get('oi', 0)
            change_oi = option_data.get('change_oi', 0)
            
            # Check for significant OI drop
            if current_oi > 0 and change_oi < 0:
                oi_drop_pct = abs(change_oi) / current_oi * 100
                
                if oi_drop_pct > 30:  # More than 30% drop
                    self.logger.warning(f"Significant OI unwinding: {oi_drop_pct:.1f}%")
                    return True
            
            return False
            
        except Exception as e:
            self.logger.error(f"Failed to check OI unwind exit: {e}")
            return False
    
    def get_strategy_metrics(self) -> Dict[str, Any]:
        """Get Supertrend+OI specific performance metrics."""
        try:
            base_status = self.get_strategy_status()
            
            # Add Supertrend+OI specific metrics
            supertrend_metrics = {
                'supertrend_success_rate': 0.0,  # Would calculate from historical data
                'oi_wall_success_rate': 0.0,  # Would calculate from historical data
                'avg_adx': 0.0,  # Would calculate from historical data
                'best_time_window': '09:30-14:30',  # From config
                'required_signals': ['supertrend_flip', 'oi_wall_support'],
                'optional_signals': ['ema_alignment', 'adx_trending']
            }
            
            return {**base_status, **supertrend_metrics}
            
        except Exception as e:
            self.logger.error(f"Failed to get Supertrend+OI metrics: {e}")
            return self.get_strategy_status()
