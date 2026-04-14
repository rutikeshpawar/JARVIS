import argparse
import sys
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
            
            # Initialize analytics
            self.analytics = PerformanceAnalytics(self.config)
            
            # Initialize learning engine
            self.learning_engine = SelfLearningEngine(self.config)
            
            # Initialize live detector
            self.live_detector = LiveTradingDetector(self.config)
            
            # Initialize execution engines
            if mode == "backtest":
                self.backtest_engine = BacktestEngine(self.config)
            elif mode == "paper":
                self.paper_engine = PaperTradingEngine(self.config, self.data_manager, self.risk_manager)
            elif mode == "live":
                self.execution_engine = ExecutionEngine(self.config)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Initialization failed: {e}")
            return False
    
    def get_status(self):
        """Get system status."""
        try:
            return {
                'is_running': self.is_running,
                'mode': self.mode,
                'components': {
                    'data_manager': self.data_manager is not None,
                    'signal_manager': self.signal_manager is not None,
                    'risk_manager': self.risk_manager is not None,
                    'confidence_scorer': self.confidence_scorer is not None,
                    'regime_detector': self.regime_detector is not None,
                    'analytics': self.analytics is not None,
                    'learning_engine': self.learning_engine is not None,
                    'live_detector': self.live_detector is not None,
                    'backtest_engine': self.backtest_engine is not None,
                    'paper_engine': self.paper_engine is not None,
                    'execution_engine': self.execution_engine is not None
                },
                'strategies': list(self.strategies.keys()) if self.strategies else []
            }
        except Exception as e:
            return {
                'is_running': False,
                'mode': 'error',
                'components': {},
                'strategies': []
            }
    
    def start(self):
        """Start the application."""
        try:
            self.is_running = True
            
            if self.mode == "backtest":
                self.backtest_engine.start()
            elif self.mode == "paper":
                self.paper_engine.start_paper_trading()
                # Run the main loop for paper trading
                self.paper_engine.run_paper_trading_loop()
            elif self.mode == "live":
                self.execution_engine.start()
            
            self.logger.info(f"JARVIS Omega started in {self.mode} mode")
            
        except Exception as e:
            self.logger.error(f"Failed to start: {e}")
    
    def stop(self):
        """Stop the application."""
        try:
            self.is_running = False
            
            if self.backtest_engine:
                self.backtest_engine.stop()
            if self.paper_engine:
                self.paper_engine.stop()
            if self.execution_engine:
                self.execution_engine.stop()
            
            self.logger.info("JARVIS Omega stopped")
            
        except Exception as e:
            self.logger.error(f"Failed to stop: {e}")
    
    def run_backtest(self, start_date: datetime, end_date: datetime, 
                  parameters: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        """Run backtest using backtest engine."""
        if self.backtest_engine:
            return self.backtest_engine.run_backtest(start_date, end_date, parameters)
        else:
            self.logger.error("Backtest engine not initialized")
            return None
    
    def run_paper_trading(self, parameters: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        """Run paper trading using paper engine."""
        if self.paper_engine:
            return self.paper_engine.run_paper_trading_loop()
        else:
            self.logger.error("Paper trading engine not initialized")
            return None
    
    def start_live_trading(self, parameters: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        """Start live trading using execution engine."""
        if self.execution_engine:
            return self.execution_engine.start_trading(parameters)
        else:
            self.logger.error("Execution engine not initialized")
            return None


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(description="JARVIS Nifty 50 Options AI")
    parser.add_argument("--mode", choices=["backtest", "paper", "live", "status"], 
                       default="backtest", help="Operating mode")
    parser.add_argument("--start-date", type=str, help="Start date for backtest (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str, help="End date for backtest (YYYY-MM-DD)")
    parser.add_argument("--status", action="store_true", help="Show system status")
    
    args = parser.parse_args()
    
    # Create application instance
    app = JARVISOmega()
    
    # Initialize application
    if not app.initialize(args.mode):
        print("Failed to initialize application")
        return 1
    
    # Start application
    app.start()
    
    # Keep running
    try:
        if args.mode == "backtest":
            # Run backtest
            parameters = {}
            if args.start_date and args.end_date:
                parameters['start_date'] = datetime.strptime(args.start_date, "%Y-%m-%d")
                parameters['end_date'] = datetime.strptime(args.end_date, "%Y-%m-%d")
            
            result = app.run_backtest(parameters.get('start_date'), parameters.get('end_date'), parameters)
            if result:
                print(f"Backtest completed. Return: {result.total_return_pct:.2f}%")
            else:
                print("Backtest failed")
        
        elif args.mode == "paper":
            from paper_trading.paper_engine import PaperTradingEngine
            from data.manager import DataManager
            from risk.risk_manager import RiskManager
            import schedule
            import time
            from datetime import datetime
            import pytz

            IST = pytz.timezone('Asia/Kolkata')

            def should_trade():
                now = datetime.now(IST)
                # Monday=0 to Friday=4
                if now.weekday() >= 5:
                    return False
                hour = now.hour
                minute = now.minute
                hm = hour * 100 + minute
                return 915 <= hm <= 1530

            def run_trading_session():
                now = datetime.now(IST)
                print(f"[{now.strftime('%H:%M:%S')}] Market session starting")
                pe.run_paper_trading_loop()
                print(f"[{now.strftime('%H:%M:%S')}] Session complete")

            dm = DataManager()
            rm = RiskManager(config)
            pe = PaperTradingEngine(config, dm, rm)

            # Schedule market hours only
            schedule.every().day.at("09:14").do(run_trading_session)

            print("JARVIS Paper Trading Scheduler Started")
            print("Auto-starts at 9:14 AM IST on weekdays")
            print("Press Ctrl+C to stop")

            while True:
                if should_trade():
                    schedule.run_pending()
                now = datetime.now(IST)
                print(f"[{now.strftime('%H:%M')}] Waiting... "
                      f"Next market: 09:15 IST", end='\r')
                time.sleep(30)
        
        elif args.mode == "live":
            # Start live trading
            result = app.start_live_trading()
            if result:
                print("Live trading started")
            else:
                print("Live trading failed")
        
        elif args.status:
            # Show system status
            status = app.get_status()
            print("\n=== JARVIS OMEGA SYSTEM STATUS ===")
            print(f"Mode: {status.get('mode', 'Unknown')}")
            print(f"Running: {status.get('is_running', False)}")
            print("\nComponents:")
            for component, active in status.get('components', {}).items():
                print(f"  {component}: {'✓' if active else '✗'}")
            print(f"\nStrategies: {', '.join(status.get('strategies', []))}")
            print("=====================================")
        else:
            print(f"Unknown mode: {args.mode}")
    
    except KeyboardInterrupt:
        print("\nShutting down...")
        app.stop()
        return 0
    
    except Exception as e:
        print(f"Error: {e}")
        return 1


if __name__ == "__main__":
    main()
