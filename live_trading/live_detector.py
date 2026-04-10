"""
Live Trading Detection System for JARVIS Nifty 50 Options AI.

Detects live trading opportunities and prepares for execution (live trading disabled).
"""
from __future__ import annotations

import time
import threading
from datetime import datetime, time as dt_time
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import market_time
from data.manager import DataManager
from signals.base_signal import SignalManager
from strategies.base_strategy import BaseStrategy
from risk.risk_manager import RiskManager
from scoring.confidence_scorer import ConfidenceScorer
from scoring.regime_detector import RegimeDetector

logger = get_logger(__name__)


class TradingMode(Enum):
    """Trading mode enumeration."""
    PAPER = "paper"
    LIVE = "live"
    DISABLED = "disabled"


@dataclass
class LiveOpportunity:
    """Live trading opportunity data structure."""
    timestamp: datetime
    strategy: str
    direction: str  # 'bullish' or 'bearish'
    option_type: str  # 'CE' or 'PE'
    strike: float
    entry_price: float
    quantity: int
    confidence_score: float
    signals_used: List[str]
    stop_loss: float
    targets: List[float]
    risk_reward_ratio: float
    market_data: Dict[str, Any]
    detection_reason: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'timestamp': self.timestamp.isoformat(),
            'strategy': self.strategy,
            'direction': self.direction,
            'option_type': self.option_type,
            'strike': self.strike,
            'entry_price': self.entry_price,
            'quantity': self.quantity,
            'confidence_score': self.confidence_score,
            'signals_used': self.signals_used,
            'stop_loss': self.stop_loss,
            'targets': self.targets,
            'risk_reward_ratio': self.risk_reward_ratio,
            'market_data': self.market_data,
            'detection_reason': self.detection_reason
        }


class LiveTradingDetector:
    """Live trading opportunity detection system."""
    
    def __init__(self, config_obj) -> None:
        self.config = config_obj
        self.logger = get_logger(__name__)
        
        # Trading mode (LIVE trading disabled by default)
        self.trading_mode = TradingMode.DISABLED
        self.live_trading_enabled = False
        
        # Detection configuration
        self.detection_config = self.config.get('live_trading', {}).get('detection', {})
        self.min_confidence_threshold = self.detection_config.get('min_confidence_threshold', 65)
        self.max_opportunities_per_minute = self.detection_config.get('max_opportunities_per_minute', 2)
        self.opportunity_cooldown_seconds = self.detection_config.get('opportunity_cooldown_seconds', 30)
        
        # Detection state
        self.is_running = False
        self.last_detection_time = None
        self.opportunity_count = 0
        self.opportunities_today = []
        self.last_opportunity_time = None
        
        # Component references
        self.data_manager = None
        self.signal_manager = None
        self.strategies = {}
        self.risk_manager = None
        self.confidence_scorer = None
        self.regime_detector = None
        
        # Detection thread
        self.detection_thread = None
        self.stop_event = threading.Event()
        
        # Performance tracking
        self.detection_stats = {
            'total_opportunities': 0,
            'high_confidence_opportunities': 0,
            'opportunities_by_strategy': {},
            'opportunities_by_direction': {'bullish': 0, 'bearish': 0},
            'detection_errors': 0,
            'last_detection': None
        }
    
    def initialize(self, data_manager: DataManager, signal_manager: SignalManager,
                  strategies: Dict[str, BaseStrategy], risk_manager: RiskManager,
                  confidence_scorer: ConfidenceScorer, regime_detector: RegimeDetector) -> bool:
        """Initialize live trading detector."""
        try:
            self.data_manager = data_manager
            self.signal_manager = signal_manager
            self.strategies = strategies
            self.risk_manager = risk_manager
            self.confidence_scorer = confidence_scorer
            self.regime_detector = regime_detector
            
            # Initialize strategy stats
            for strategy_name in strategies:
                self.detection_stats['opportunities_by_strategy'][strategy_name] = 0
            
            self.logger.info("Live trading detector initialized")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize live trading detector: {e}")
            return False
    
    def set_trading_mode(self, mode: TradingMode) -> None:
        """Set trading mode."""
        if mode == TradingMode.LIVE and not self.live_trading_enabled:
            self.logger.warning("Live trading is disabled. Cannot set to LIVE mode")
            return
        
        self.trading_mode = mode
        self.logger.info(f"Trading mode set to: {mode.value}")
    
    def enable_live_trading(self, enable: bool) -> None:
        """Enable or disable live trading."""
        self.live_trading_enabled = enable
        if enable:
            self.logger.warning("Live trading ENABLED - Real capital will be used")
        else:
            self.logger.info("Live trading DISABLED - Only detection and paper trading")
    
    def start_detection(self) -> bool:
        """Start live trading detection."""
        try:
            if self.is_running:
                self.logger.warning("Detection already running")
                return False
            
            if not self.data_manager or not self.signal_manager:
                self.logger.error("Components not initialized")
                return False
            
            self.is_running = True
            self.stop_event.clear()
            
            # Start detection thread
            self.detection_thread = threading.Thread(target=self._detection_loop, daemon=True)
            self.detection_thread.start()
            
            self.logger.info("Live trading detection started")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start detection: {e}")
            return False
    
    def stop_detection(self) -> None:
        """Stop live trading detection."""
        try:
            self.is_running = False
            self.stop_event.set()
            
            if self.detection_thread and self.detection_thread.is_alive():
                self.detection_thread.join(timeout=5)
            
            self.logger.info("Live trading detection stopped")
            
        except Exception as e:
            self.logger.error(f"Failed to stop detection: {e}")
    
    def _detection_loop(self) -> None:
        """Main detection loop."""
        while self.is_running and not self.stop_event.is_set():
            try:
                # Check if market is open
                if not market_time.is_market_open():
                    time.sleep(60)  # Check every minute
                    continue
                
                # Check if in trading window
                if not market_time.is_trading_allowed():
                    time.sleep(30)  # Check every 30 seconds
                    continue
                
                # Detect opportunities
                opportunities = self._detect_opportunities()
                
                # Process opportunities
                for opportunity in opportunities:
                    self._process_opportunity(opportunity)
                
                # Sleep between detections
                time.sleep(5)  # Check every 5 seconds
                
            except Exception as e:
                self.logger.error(f"Error in detection loop: {e}")
                self.detection_stats['detection_errors'] += 1
                time.sleep(10)
    
    def _detect_opportunities(self) -> List[LiveOpportunity]:
        """Detect live trading opportunities."""
        try:
            opportunities = []
            
            # Get current market data
            market_data = self._get_current_market_data()
            if not market_data:
                return opportunities
            
            # Generate signals
            signals = self.signal_manager.generate_all_signals(
                market_data.get('candles', {}),
                market_data.get('option_chain', {})
            )
            
            # Check each strategy
            for strategy_name, strategy in self.strategies.items():
                try:
                    # Generate setup
                    setup = strategy.generate_setup(signals, market_data.get('candles', {}), market_data.get('option_chain', {}))
                    
                    if not setup or not setup.get('valid', False):
                        continue
                    
                    # Calculate confidence score
                    confidence = self.confidence_scorer.calculate_confidence_score(
                        setup, signals, market_data
                    )
                    
                    if confidence < self.min_confidence_threshold:
                        continue
                    
                    # Validate with risk manager
                    risk_validation = self.risk_manager.validate_trade(setup)
                    if not risk_validation.get('valid', False):
                        continue
                    
                    # Calculate position size
                    position_size = self.risk_manager.calculate_position_size(
                        confidence, setup.get('max_lots', 1), setup
                    )
                    
                    # Create opportunity
                    opportunity = self._create_opportunity(setup, signals, market_data, confidence, position_size)
                    
                    if opportunity:
                        opportunities.append(opportunity)
                        
                except Exception as e:
                    self.logger.error(f"Error in strategy {strategy_name}: {e}")
                    continue
            
            return opportunities
            
        except Exception as e:
            self.logger.error(f"Failed to detect opportunities: {e}")
            return []
    
    def _get_current_market_data(self) -> Optional[Dict[str, Any]]:
        """Get current market data."""
        try:
            # Get spot price
            spot = self.data_manager.get_nifty_spot()
            if not spot:
                return None
            
            # Get option chain
            option_chain = self.data_manager.get_option_chain()
            if not option_chain:
                return None
            
            # Get candle data
            candles = self.data_manager.get_historical_candles('NIFTY', '5minute', 100)
            
            # Get additional market data
            vix = self.data_manager.get_india_vix()
            pcr = self.data_manager.get_pcr()
            
            # Get regime
            regime = 'unknown'
            if self.regime_detector:
                regime = self.regime_detector.predict_regime(candles, option_chain)
            
            return {
                'timestamp': datetime.now(),
                'spot': spot,
                'option_chain': option_chain,
                'candles': candles,
                'vix': vix,
                'pcr': pcr,
                'regime': regime
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get market data: {e}")
            return None
    
    def _create_opportunity(self, setup: Dict[str, Any], signals: Dict[str, Any],
                          market_data: Dict[str, Any], confidence: float, position_size: int) -> Optional[LiveOpportunity]:
        """Create live opportunity from setup."""
        try:
            opportunity = LiveOpportunity(
                timestamp=datetime.now(),
                strategy=setup.get('strategy', 'unknown'),
                direction=setup.get('direction', 'bullish'),
                option_type=setup.get('option_type', 'CE'),
                strike=setup.get('strike', 0),
                entry_price=setup.get('entry_price', 0),
                quantity=position_size * 75,  # 75 lots per position
                confidence_score=confidence,
                signals_used=list(signals.keys()),
                stop_loss=setup.get('stop_loss', 0),
                targets=setup.get('targets', []),
                risk_reward_ratio=setup.get('risk_reward_ratio', 0),
                market_data=market_data,
                detection_reason=self._get_detection_reason(setup, signals)
            )
            
            return opportunity
            
        except Exception as e:
            self.logger.error(f"Failed to create opportunity: {e}")
            return None
    
    def _get_detection_reason(self, setup: Dict[str, Any], signals: Dict[str, Any]) -> str:
        """Get detection reason for opportunity."""
        try:
            reasons = []
            
            # Strategy-specific reasons
            if setup.get('strategy') == 'ORB_OI':
                reasons.append("ORB breakout with OI confirmation")
            elif setup.get('strategy') == 'VWAP_PCR':
                reasons.append("VWAP bounce with PCR support")
            elif setup.get('strategy') == 'Supertrend_OI':
                reasons.append("Supertrend flip with OI wall")
            
            # Signal-based reasons
            for signal_name, signal_data in signals.items():
                if signal_data.get('signal') == 'bullish':
                    reasons.append(f"{signal_name} bullish")
                elif signal_data.get('signal') == 'bearish':
                    reasons.append(f"{signal_name} bearish")
            
            # Market conditions
            if setup.get('confidence_score', 0) > 80:
                reasons.append("High confidence score")
            
            return "; ".join(reasons) if reasons else "General detection"
            
        except Exception as e:
            self.logger.error(f"Failed to get detection reason: {e}")
            return "Unknown reason"
    
    def _process_opportunity(self, opportunity: LiveOpportunity) -> None:
        """Process detected opportunity."""
        try:
            # Check cooldown
            if self.last_opportunity_time:
                time_since_last = (datetime.now() - self.last_opportunity_time).total_seconds()
                if time_since_last < self.opportunity_cooldown_seconds:
                    return
            
            # Update statistics
            self.detection_stats['total_opportunities'] += 1
            self.detection_stats['opportunities_by_strategy'][opportunity.strategy] += 1
            self.detection_stats['opportunities_by_direction'][opportunity.direction] += 1
            
            if opportunity.confidence_score > 75:
                self.detection_stats['high_confidence_opportunities'] += 1
            
            # Add to today's opportunities
            self.opportunities_today.append(opportunity)
            
            # Log opportunity
            self._log_opportunity(opportunity)
            
            # Handle based on trading mode
            if self.trading_mode == TradingMode.LIVE and self.live_trading_enabled:
                self._handle_live_trading(opportunity)
            elif self.trading_mode == TradingMode.PAPER:
                self._handle_paper_trading(opportunity)
            else:
                self._log_detection_only(opportunity)
            
            # Update last opportunity time
            self.last_opportunity_time = datetime.now()
            self.detection_stats['last_detection'] = datetime.now()
            
        except Exception as e:
            self.logger.error(f"Failed to process opportunity: {e}")
    
    def _log_opportunity(self, opportunity: LiveOpportunity) -> None:
        """Log detected opportunity."""
        try:
            self.logger.info(
                f"[OPPORTUNITY] {opportunity.strategy} {opportunity.direction.upper()} "
                f"{opportunity.option_type} @ {opportunity.strike} | "
                f"Confidence: {opportunity.confidence_score:.1f}% | "
                f"RR: {opportunity.risk_reward_ratio:.2f} | "
                f"Reason: {opportunity.detection_reason}"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to log opportunity: {e}")
    
    def _handle_live_trading(self, opportunity: LiveOpportunity) -> None:
        """Handle live trading (DISABLED)."""
        try:
            self.logger.warning(
                f"[LIVE TRADING DISABLED] Would execute: {opportunity.strategy} "
                f"{opportunity.direction} {opportunity.option_type} @ {opportunity.strike}"
            )
            
            # Live trading is disabled - only log
            
        except Exception as e:
            self.logger.error(f"Failed to handle live trading: {e}")
    
    def _handle_paper_trading(self, opportunity: LiveOpportunity) -> None:
        """Handle paper trading."""
        try:
            self.logger.info(
                f"[PAPER TRADING] Executing: {opportunity.strategy} "
                f"{opportunity.direction} {opportunity.option_type} @ {opportunity.strike}"
            )
            
            # Here you would integrate with paper trading engine
            
        except Exception as e:
            self.logger.error(f"Failed to handle paper trading: {e}")
    
    def _log_detection_only(self, opportunity: LiveOpportunity) -> None:
        """Log detection only."""
        try:
            self.logger.info(
                f"[DETECTION ONLY] Detected: {opportunity.strategy} "
                f"{opportunity.direction} {opportunity.option_type} @ {opportunity.strike}"
            )
            
        except Exception as e:
            self.logger.error(f"Failed to log detection only: {e}")
    
    def get_detection_stats(self) -> Dict[str, Any]:
        """Get detection statistics."""
        try:
            stats = self.detection_stats.copy()
            stats.update({
                'is_running': self.is_running,
                'trading_mode': self.trading_mode.value,
                'live_trading_enabled': self.live_trading_enabled,
                'opportunities_today': len(self.opportunities_today),
                'last_detection_time': self.last_detection_time,
                'min_confidence_threshold': self.min_confidence_threshold
            })
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Failed to get detection stats: {e}")
            return {}
    
    def get_recent_opportunities(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent opportunities."""
        try:
            recent = self.opportunities_today[-limit:] if self.opportunities_today else []
            return [opp.to_dict() for opp in recent]
            
        except Exception as e:
            self.logger.error(f"Failed to get recent opportunities: {e}")
            return []
    
    def reset_daily_stats(self) -> None:
        """Reset daily statistics."""
        try:
            self.opportunities_today = []
            self.opportunity_count = 0
            
            self.logger.info("Daily detection stats reset")
            
        except Exception as e:
            self.logger.error(f"Failed to reset daily stats: {e}")
