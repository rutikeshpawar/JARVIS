"""
JARVIS Nifty 50 Options AI - Main Entry Point

Implements the complete blueprint with modular architecture and zero hardcoding.
"""
from __future__ import annotations

import os
import sys
import argparse
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

# Import core components
from utils.config_loader import config
from utils.logger import get_logger
from data.manager import DataManager
from risk.risk_manager import RiskManager
from execution.execution_engine import ExecutionEngine
from scoring.confidence_scorer import ConfidenceScorer
from scoring.regime_detector import RegimeDetector
from signals.base_signal import SignalManager
from signals.orb_signal import ORBSignal
from signals.oi_signal import OIDirectionSignal
from signals.vwap_signal import VWAPBounceSignal
from signals.supertrend_signal import SupertrendFlipSignal
from signals.pcr_signal import PCRSignal
from signals.global_signal import GlobalCorrelationSignal
from strategies.orb_oi_strategy import ORBOIStrategy
from strategies.vwap_pcr_strategy import VWAPPCRStrategy
from strategies.supertrend_oi_strategy import SupertrendOIStrategy
from backtesting.backtest_engine import BacktestEngine
from paper_trading.paper_engine import PaperTradingEngine
from analytics.performance_analytics import PerformanceAnalytics
from analytics.self_learning import SelfLearningEngine
from live_trading.live_detector import LiveTradingDetector, TradingMode


class JARVISOmega:
    """Main JARVIS Omega application class."""
    
    def __init__(self) -> None:
        """Initialize JARVIS Omega application."""
        self.logger = get_logger(__name__)
        self.config = config
        
        # Initialize core components
        self.data_manager = None
        self.signal_manager = None
        self.strategies = {}
        self.risk_manager = None
        self.execution_engine = None
        self.confidence_scorer = None
        self.regime_detector = None
        self.backtest_engine = None
        self.paper_engine = None
        self.analytics = None
        self.learning_engine = None
        self.live_detector = None
        
        # Application state
        self.is_running = False
        self.mode = None
    
    def initialize(self, mode: str = "paper") -> bool:
        """Initialize all components."""
        try:
            self.mode = mode
            self.logger.info(f"Initializing JARVIS Omega in {mode} mode")
            
            # Initialize data manager
            self.data_manager = DataManager()
            
            # Initialize signal manager
            self.signal_manager = SignalManager(self.config, self.data_manager)
            
            # Initialize strategies
            self.strategies["ORB_OI"] = ORBOIStrategy(self.config, self.data_manager)
            self.strategies["VWAP_PCR"] = VWAPPCRStrategy(self.config, self.data_manager)
            self.strategies["Supertrend_OI"] = SupertrendOIStrategy(self.config, self.data_manager)
            
            # Initialize risk manager
            self.risk_manager = RiskManager(self.config)
            
            # Initialize confidence scorer
            self.confidence_scorer = ConfidenceScorer(self.config)
            
            # Initialize regime detector
            self.regime_detector = RegimeDetector(self.config)
            
            # Initialize live trading detector
            self.live_detector = LiveTradingDetector(self.config)
            
            # Initialize engines based on mode
            if mode == "backtest":
                self.backtest_engine = BacktestEngine(self.config)
            elif mode == "paper":
                self.paper_engine = PaperTradingEngine(self.config, self.data_manager, self.risk_manager)
            elif mode == "live":
                self.execution_engine = ExecutionEngine(self.config, self.data_manager, self.risk_manager)
            
            # Initialize analytics
            self.analytics = PerformanceAnalytics(self.config)
            
            # Initialize self-learning
            self.learning_engine = SelfLearningEngine(self.config)
            
            self.logger.info("JARVIS Omega initialization completed")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize JARVIS Omega: {e}")
            return False
    
    def _register_signals(self) -> None:
        """Register all signal generators."""
        try:
            # Register signals
            self.signal_manager.register_signal("orb_breakout", ORBSignal(self.config, self.data_manager))
            self.signal_manager.register_signal("oi_direction_confirm", OIDirectionSignal(self.config, self.data_manager))
            self.signal_manager.register_signal("vwap_bounce", VWAPBounceSignal(self.config, self.data_manager))
            self.signal_manager.register_signal("supertrend_flip", SupertrendFlipSignal(self.config, self.data_manager))
            self.signal_manager.register_signal("pcr_support", PCRSignal(self.config, self.data_manager))
            self.signal_manager.register_signal("global_correlation", GlobalCorrelationSignal(self.config, self.data_manager))
            
            self.logger.info("Signal generators registered")
            
        except Exception as e:
            self.logger.error(f"Failed to register signals: {e}")
            return
    
    def _initialize_strategies(self) -> None:
        """Initialize all trading strategies."""
        try:
            # Initialize live trading detector
            if hasattr(self, 'live_detector'):
                self.live_detector = LiveTradingDetector(self.config)
            
            # Initialize strategies
            self.strategies["ORB_OI"] = ORBOIStrategy(self.config, self.data_manager)
            self.strategies["VWAP_PCR"] = VWAPPCRStrategy(self.config, self.data_manager)
            self.strategies["Supertrend_OI"] = SupertrendOIStrategy(self.config, self.data_manager)
            
            self.logger.info("Trading strategies initialized")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize strategies: {e}")
    
    def start(self) -> int:
        """Start JARVIS Omega application."""
        try:
            if not self.is_running:
                self.is_running = True
                self.logger.info("Starting JARVIS Omega...")
                
                # Start based on mode
                if self.mode == "backtest":
                    return self._run_backtest()
                elif self.mode == "paper":
                    return self._run_paper_trading()
                elif self.mode == "live":
                    return self._run_live_trading()
                else:
                    self.logger.error(f"Unknown mode: {self.mode}")
                    return 1
            else:
                self.logger.warning("JARVIS Omega already running")
                return 0
                
        except Exception as e:
            self.logger.error(f"Failed to start JARVIS Omega: {e}")
            return 1
    
    def _run_live_trading(self) -> int:
        """Run live trading mode."""
        try:
            self.logger.info("Starting LIVE TRADING mode")
            
            # Start live trading detector
            if self.live_detector and self.live_detector.initialize(
                self.data_manager, self.signal_manager, self.strategies,
                self.risk_manager, self.confidence_scorer, self.regime_detector
            ):
                self.live_detector.start_detection()
                
                # Main trading loop
                import time
                while self.is_running:
                    try:
                        # Get current opportunities
                        opportunities = self.live_detector.get_recent_opportunities(limit=5)
                        
                        # Process opportunities
                        for opportunity in opportunities:
                            self.logger.info(f"[LIVE TRADE] Executing: {opportunity['strategy']} {opportunity['direction']} {opportunity['option_type']} @ {opportunity['strike']}")
                        
                            # Execute trade through execution engine
                            if self.execution_engine:
                                # Convert opportunity to trade setup
                                trade_setup = {
                                    'strategy': opportunity['strategy'],
                                    'direction': opportunity['direction'],
                                    'option_type': opportunity['option_type'],
                                    'strike': opportunity['strike'],
                                    'entry_price': opportunity['entry_price'],
                                    'quantity': opportunity['quantity'],
                                    'stop_loss': opportunity['stop_loss'],
                                    'targets': opportunity['targets'],
                                    'confidence_score': opportunity['confidence_score']
                                }
                                
                                # Validate and execute
                                validation = self.risk_manager.validate_trade(trade_setup)
                                if validation.get('valid', False):
                                    self.logger.warning(f"Trade validation failed: {validation.get('reason', 'Unknown')}")
                                else:
                                    # Execute live trade
                                    order_result = self.execution_engine.place_order(trade_setup)
                                    if order_result.get('success', False):
                                        self.logger.info(f"[LIVE TRADE] Order placed: {order_result.get('order_id', 'Unknown')}")
                                    else:
                                        self.logger.error(f"[LIVE TRADE] Order failed: {order_result.get('error', 'Unknown')}")
                        
                        # Sleep before next iteration
                        time.sleep(5)
                        
                    except KeyboardInterrupt:
                        self.logger.info("Live trading stopped by user")
                        break
                    except Exception as e:
                        self.logger.error(f"Error in live trading loop: {e}")
                        time.sleep(10)
                
                # Stop detection
                self.live_detector.stop_detection()
                
            else:
                self.logger.error("Live trading detector not initialized")
                return 1
                
        except Exception as e:
            self.logger.error(f"Failed to run live trading: {e}")
            return 1
    
    def stop(self) -> None:
        """Stop the trading system."""
        try:
            self.is_running = False
            
            if self.paper_engine:
                self.paper_engine.stop_paper_trading()
            
            self.logger.info("JARVIS Omega stopped")
            
        except Exception as e:
            self.logger.error(f"Failed to stop JARVIS Omega: {e}")
    
    def _run_backtest(self) -> bool:
        """Run backtesting mode."""
        try:
            self.logger.info("Running backtest mode")
            
            # Get backtest parameters
            start_date = datetime(2024, 1, 1)
            end_date = datetime(2024, 12, 31)
            
            # Run backtest
            result = self.backtest_engine.run_backtest(start_date, end_date, {})
            
            # Generate report
            report = self.analytics.generate_performance_report([
                {
                    'pnl': trade.pnl,
                    'entry_time': trade.entry_time,
                    'exit_time': trade.exit_time,
                    'strategy': trade.strategy,
                    'direction': trade.direction,
                    'confidence_score': trade.confidence_score
                }
                for trade in result.trades
            ])
            
            # Save report
            self.analytics.save_performance_report(report)
            
            self.logger.info(f"Backtest completed. Total return: {result.total_return_pct:.2f}%")
            return True
            
        except Exception as e:
            self.logger.error(f"Backtest failed: {e}")
            return False
    
    def _run_paper_trading(self) -> bool:
        """Run paper trading mode."""
        try:
            self.logger.info("Running paper trading mode")
            
            # Start paper trading
            if not self.paper_engine.start_paper_trading():
                return False
            
            # Main trading loop
            import time
            
            while self.is_running:
                try:
                    # Update market data
                    self.paper_engine.update_market_data()
                    
                    # Sleep for update interval
                    time.sleep(30)
                    
                except KeyboardInterrupt:
                    self.logger.info("Keyboard interrupt received")
                    break
                except Exception as e:
                    self.logger.error(f"Error in trading loop: {e}")
                    time.sleep(5)
            
            # Stop paper trading
            self.paper_engine.stop_paper_trading()
            
            # Generate performance report
            summary = self.paper_engine.get_paper_trading_summary()
            self.logger.info(f"Paper trading completed. Total P&L: {summary['portfolio']['total_pnl']:.2f}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Paper trading failed: {e}")
            return False
    
    def _run_live_trading(self) -> bool:
        """Run live trading mode."""
        try:
            self.logger.warning("Live trading mode is blocked by default")
            self.logger.info("Use paper trading mode for testing")
            return False
            
        except Exception as e:
            self.logger.error(f"Live trading setup failed: {e}")
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """Get current system status."""
        try:
            status = {
                'is_running': self.is_running,
                'mode': self.mode,
                'components': {
                    'data_manager': self.data_manager is not None,
                    'signal_manager': self.signal_manager is not None,
                    'risk_manager': self.risk_manager is not None,
                    'execution_engine': self.execution_engine is not None,
                    'confidence_scorer': self.confidence_scorer is not None,
                    'regime_detector': self.regime_detector is not None,
                    'backtest_engine': self.backtest_engine is not None,
                    'paper_engine': self.paper_engine is not None,
                    'analytics': self.analytics is not None,
                    'learning_engine': self.learning_engine is not None,
                    'live_detector': self.live_detector is not None
                },
                'strategies': list(self.strategies.keys()) if self.strategies else []
            }
            
            # Add live detector status
            if hasattr(self, 'live_detector') and self.live_detector:
                detector_stats = self.live_detector.get_detection_stats()
                status['live_trading'] = {
                    'enabled': self.live_detector.live_trading_enabled,
                    'detection_running': self.live_detector.is_running,
                    'opportunities_today': detector_stats.get('opportunities_today', 0),
                    'total_opportunities': detector_stats.get('total_opportunities', 0),
                    'high_confidence_opportunities': detector_stats.get('high_confidence_opportunities', 0)
                }
                status['risk_metrics'] = self.risk_manager.get_risk_summary()
            
            return status
            
        except Exception as e:
            self.logger.error(f"Failed to get status: {e}")
            return {}


def main() -> int:
    """Main entry point with live trading integration."""
    try:
        # Parse command line arguments
        parser = argparse.ArgumentParser(description="JARVIS Nifty 50 Options AI")
        parser.add_argument("--mode", choices=["backtest", "paper", "live"], 
                          default="paper", help="Trading mode")
        parser.add_argument("--config", help="Configuration file path")
        parser.add_argument("--status", action="store_true", help="Show system status")
        parser.add_argument("--enable-live", action="store_true", help="Enable live trading with REAL MONEY")
        
        args = parser.parse_args()
        
        # Create and run JARVIS Omega
        jarvis = JARVISOmega()
        
        if args.status:
            # Just show status and exit
            if jarvis.initialize():
                status = jarvis.get_status()
                print("JARVIS Omega Status:")
                print(f"  Running: {status['is_running']}")
                print(f"  Mode: {status['mode']}")
                print(f"  Components: {sum(status['components'].values())}/{len(status['components'])}")
                print(f"  Strategies: {', '.join(status['strategies'])}")
                return 0
            else:
                print("Failed to initialize JARVIS Omega")
                return 1
        
        # Enable live trading if requested
        if args.enable_live:
            print("⚠️  LIVE TRADING ENABLED - REAL MONEY WILL BE USED  ⚠️")
            print("This will execute real trades with actual capital!")
            print("Press Ctrl+C to stop immediately if needed")
            
            # Initialize with live trading enabled
            if jarvis.initialize():
                # Enable live trading in detector
                if hasattr(jarvis, 'live_detector'):
                    jarvis.live_detector.enable_live_trading(True)
                    jarvis.live_detector.set_trading_mode(TradingMode.LIVE)
                
                # Start system
                if args.mode == "live":
                    return jarvis.start()
                else:
                    # Run in requested mode but with live trading enabled
                    return jarvis.start()
            else:
                print("Failed to initialize JARVIS Omega")
                return 1
        
        # Run normal system (live trading disabled by default)
        if jarvis.initialize():
            return jarvis.start()
        else:
            print("Failed to initialize JARVIS Omega")
            return 1
            
    except KeyboardInterrupt:
        print("\nShutdown requested by user")
        return 0
    except Exception as e:
        print(f"Fatal error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
