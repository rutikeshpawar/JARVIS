"""
Paper trading engine for JARVIS Nifty 50 Options AI.

Simulates live trading without real capital deployment.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
import pandas as pd

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import market_time
from risk.risk_manager import RiskManager
from indicators.technical import ema, supertrend, vwap, adx, rsi

# AngelOne imports
from dotenv import load_dotenv
load_dotenv()
try:
    from SmartApi import SmartConnect
    import pyotp
except ImportError:
    print("WARNING: AngelOne SDK not installed. Run: pip install smartapi-python pyotp")
    SmartConnect = None
    pyotp = None

logger = get_logger(__name__)


@dataclass
class PaperTrade:
    """Paper trade record."""
    trade_id: str
    timestamp: datetime
    strategy: str
    direction: str
    option_type: str
    strike: int
    entry_price: float
    quantity: int
    confidence_score: int
    signals_used: List[str]
    regime: str
    status: str  # "OPEN", "CLOSED", "PARTIALLY_CLOSED"
    entry_time: datetime
    exit_time: Optional[datetime] = None
    exit_price: Optional[float] = None
    exit_reason: Optional[str] = None
    pnl: float = 0.0
    pnl_pct: float = 0.0
    commissions: float = 0.0
    max_unrealized: float = 0.0
    min_unrealized: float = 0.0


@dataclass
class PaperPortfolio:
    """Paper trading portfolio state."""
    cash: float
    initial_cash: float
    total_pnl: float
    open_positions_value: float
    total_value: float
    daily_pnl: float
    max_drawdown: float
    current_drawdown: float
    peak_value: float
    trades_count: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    avg_trade: float
    sharpe_ratio: float
    equity_curve: List[Dict[str, Any]] = field(default_factory=list)


class PaperTradingEngine:
    """Paper trading engine for strategy testing."""
    
    def __init__(self, config_obj, data_manager, risk_manager: RiskManager) -> None:
        self.config = config_obj
        self.data_manager = data_manager
        self.risk_manager = risk_manager
        self.logger = get_logger(__name__)
        
        # AngelOne API initialization
        self.smart_api = None
        self._initialize_angelone()
        
        # Portfolio state
        initial_capital = self.config.get('capital', {}).get('initial', 30000)
        self.portfolio = PaperPortfolio(
            cash=initial_capital,
            initial_cash=initial_capital,
            total_pnl=0.0,
            open_positions_value=0.0,
            total_value=initial_capital,
            daily_pnl=0.0,
            max_drawdown=0.0,
            current_drawdown=0.0,
            peak_value=initial_capital,
            trades_count=0,
            winning_trades=0,
            losing_trades=0,
            win_rate=0.0,
            avg_trade=0.0,
            sharpe_ratio=0.0
        )
        
        # Active trades
        self.active_trades: Dict[str, PaperTrade] = {}
        self.trade_history: List[PaperTrade] = []
        
        # State tracking
        self.is_running = False
        self.start_time: Optional[datetime] = None
        self.last_update_time: Optional[datetime] = None
        self.daily_reset_date = datetime.now().date()
        
        # Performance tracking
        self.daily_returns: List[float] = []
        self.trade_signals: List[Dict[str, Any]] = []
        
        # Configuration
        self.update_interval = self.config.get('paper_trading', {}).get('update_interval_seconds', 300)  # 5 minutes
        self.save_interval = self.config.get('paper_trading', {}).get('save_interval_minutes', 5)
        self.max_positions = self.config.get('paper_trading', {}).get('max_positions', 3)
        
        # Cost simulation
        self.costs = self.config.get('costs', {})
        self.brokerage_per_order = self.costs.get('brokerage_per_order', 20)
        self.stt_sell_pct = self.costs.get('stt_sell_pct', 0.0625) / 100
        self.exchange_charges_pct = self.costs.get('exchange_charges_pct', 0.053) / 100
        self.gst_pct = self.costs.get('gst_pct', 18) / 100
        self.stamp_duty_buy_pct = self.costs.get('stamp_duty_buy_pct', 0.003) / 100
    
    def _initialize_angelone(self) -> None:
        """Initialize AngelOne SmartAPI connection."""
        for attempt in range(3):
            try:
                if SmartConnect is None or pyotp is None:
                    self.logger.warning("AngelOne SDK not available")
                    return False
                
                api_key = os.getenv('ANGELONE_API_KEY')
                client_id = os.getenv('ANGELONE_CLIENT_ID')
                password = os.getenv('ANGELONE_PASSWORD')
                totp_secret = (os.getenv('ANGELONE_TOTP_SECRET') or 
                               os.getenv('ANGEL_TOTP_SECRET', '')).strip()
                
                if not all([api_key, client_id, password, totp_secret]):
                    self.logger.warning("AngelOne credentials not found in .env")
                    return False
                
                totp = pyotp.TOTP(totp_secret).now()
                self.smart_api = SmartConnect(api_key=api_key)
                session = self.smart_api.generateSession(client_id, password, totp)
                
                if session.get('status'):
                    self.logger.info('AngelOne connected for paper trading')
                    return True
                else:
                    self.logger.error(f'AngelOne login failed: {session}')
                    self.smart_api = None
                    return False
                    
            except Exception as e:
                print(f"Login attempt {attempt+1} failed: {e}")
                if attempt < 2:
                    import time
                    time.sleep(5)
        return False
    
    def get_live_nifty_price(self) -> Optional[float]:
        """Get live Nifty 50 price from WebSocket first, then API fallback."""
        # Check WebSocket first
        if hasattr(self, '_ws_price') and self._ws_price:
            return self._ws_price  # Real-time, no API call
        
        # Fallback to API
        try:
            if not self.smart_api:
                return None
            
            ltp = self.smart_api.ltpData('NSE', 'NIFTY', '99926000')
            if ltp and ltp.get('data'):
                return float(ltp['data']['ltp'])
            return None
            
        except Exception as e:
            self.logger.error(f'Failed to get live Nifty price: {e}')
            return None
    
    def _start_websocket_feed(self):
        """Start WebSocket for real-time Nifty price"""
        import threading
        from data.angelone_feed import AngelOneFeed
        
        self._ws_price = None
        self._ws_oi_data = {}
        
        def ws_callback(data):
            token = str(data.get('token', ''))
            ltp = data.get('ltp', 0)
            
            if token == '99926000':  # Nifty spot
                self._ws_price = ltp
            else:  # Options
                self._ws_oi_data[token] = {
                    'ltp': ltp,
                    'oi': data.get('oi', 0),
                    'volume': data.get('volume', 0)
                }
        
        tokens = ['99926000']  # Start with Nifty spot
        
        def run_ws():
            try:
                # Create AngelOne feed instance
                broker_config = self.config.get('broker_config', {})
                angelone_config = {
                    'api_key': broker_config.get('angelone', {}).get('api_key', ''),
                    'client_id': broker_config.get('angelone', {}).get('client_id', ''),
                    'password': broker_config.get('angelone', {}).get('password', ''),
                    'totp_secret': (broker_config.get('angelone', {}).get('totp_secret', '')).strip(),
                    'rate_limit_per_second': 3,
                    'timeout_seconds': 30,
                    'max_retries': 3
                }
                angel_feed = AngelOneFeed(angelone_config)
                angel_feed.login()
                angel_feed.subscribe_websocket(tokens, ws_callback)
            except Exception as e:
                print(f"[WS] Feed error: {e}")
        
        ws_thread = threading.Thread(target=run_ws, daemon=True)
        ws_thread.start()
        print("[WS] WebSocket feed started")
    
    def get_live_option_chain(self, spot_price: float):
        """
        Smart option chain with 3-level fallback:
        1. Cache (if < 3 min old)
        2. Angel One API (with rate limiting)
        3. NSE direct scraper
        """
        now = datetime.now()
        
        # Level 1: Check cache
        if hasattr(self, '_oc_cache') and self._oc_cache:
            age = (now - self._oc_cache['time']).total_seconds()
            if age < 180:  # 3 minutes cache
                return self._oc_cache['data']
        
        # Level 2: Angel One API (rate limited)
        if not hasattr(self, '_last_oc_call'):
            self._last_oc_call = datetime.min
        
        seconds_since = (now - self._last_oc_call).total_seconds()
        
        if seconds_since >= 180:  # 3 min minimum
            try:
                data = self._fetch_angel_option_chain(spot_price)
                if data:
                    self._oc_cache = {'data': data, 'time': now}
                    self._last_oc_call = now
                    self._oc_source = 'angel_one'
                    return data
            except Exception as e:
                if 'exceeding access rate' in str(e).lower():
                    print(f"[OC] Rate limited - using NSE fallback")
                else:
                    print(f"[OC] Angel One error: {e}")
        
        # Level 3: NSE direct scraper
        try:
            data = self._fetch_nse_option_chain(spot_price)
            if data:
                self._oc_cache = {'data': data, 'time': now}
                self._oc_source = 'nse_direct'
                print("[OC] Using NSE direct data")
                return data
        except Exception as e:
            print(f"[OC] NSE fallback failed: {e}")
        
        # Level 4: Return cached even if old
        if hasattr(self, '_oc_cache') and self._oc_cache:
            print("[OC] Using stale cache - no fresh data available")
            return self._oc_cache['data']
        
        return None
    
    def _fetch_angel_option_chain(self, spot_price: float) -> Optional[Dict[str, Any]]:
        """Fetch option chain from AngelOne with rate limiting"""
        try:
            if not self.smart_api:
                return None
            
            # Search for NIFTY options
            atm = round(spot_price / 50) * 50
            chain = {'strikes': {}, 'pcr': 1.0, 'spot': spot_price}
            
            for delta in range(-5, 6):
                strike = atm + delta * 50
                for otype in ['CE', 'PE']:
                    symbol = f'NIFTY{strike}{otype}'
                    # Search for instrument token
                    search = self.smart_api.searchScrip('NFO', f'NIFTY {strike} {otype}')
                    if search and search.get('data'):
                        token = search['data'][0]['symboltoken']
                        ltp = self.smart_api.ltpData('NFO', symbol, token)
                        if ltp and ltp.get('data'):
                            price = float(ltp['data']['ltp'])
                            if strike not in chain['strikes']:
                                chain['strikes'][strike] = {'ce_ltp':0,'pe_ltp':0,'ce_oi':0,'pe_oi':0}
                            chain['strikes'][strike][f'{otype.lower()}_ltp'] = price
            
            return chain if chain['strikes'] else None
            
        except Exception as e:
            self.logger.error(f'Failed to get AngelOne option chain: {e}')
            raise
    
    def _fetch_nse_option_chain(self, spot_price: float):
        """Fetch option chain from NSE directly"""
        import requests
        headers = {
            'User-Agent': 'Mozilla/5.0',
            'Accept': 'application/json',
            'Accept-Language': 'en-US,en;q=0.9',
            'Referer': 'https://www.nseindia.com'
        }
        session = requests.Session()
        # Get cookies first
        session.get('https://www.nseindia.com', headers=headers, timeout=5)
        
        url = 'https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY'
        resp = session.get(url, headers=headers, timeout=10)
        
        if resp.status_code == 200:
            raw = resp.json()
            return self._parse_nse_option_chain(raw, spot_price)
        return None
    
    def _parse_nse_option_chain(self, raw_data, spot_price):
        """Parse NSE option chain to standard format"""
        try:
            records = raw_data['records']['data']
            atm = round(spot_price / 50) * 50
            
            strikes = {}
            total_ce_oi = 0
            total_pe_oi = 0
            
            for record in records:
                strike = record['strikePrice']
                
                ce = record.get('CE', {})
                pe = record.get('PE', {})
                
                strikes[strike] = {
                    'ce_ltp': ce.get('lastPrice', 0),
                    'pe_ltp': pe.get('lastPrice', 0),
                    'ce_oi': ce.get('openInterest', 0),
                    'pe_oi': pe.get('openInterest', 0),
                    'ce_volume': ce.get('totalTradedVolume', 0),
                    'pe_volume': pe.get('totalTradedVolume', 0),
                    'ce_iv': ce.get('impliedVolatility', 0),
                    'pe_iv': pe.get('impliedVolatility', 0),
                }
                total_ce_oi += ce.get('openInterest', 0)
                total_pe_oi += pe.get('openInterest', 0)
            
            pcr = total_pe_oi / max(total_ce_oi, 1)
            
            return {
                'spot': spot_price,
                'atm_strike': atm,
                'strikes': strikes,
                'pcr': round(pcr, 4),
                'total_ce_oi': total_ce_oi,
                'total_pe_oi': total_pe_oi,
                'source': 'nse_direct',
                'timestamp': datetime.now().isoformat()
            }
        except Exception as e:
            print(f"[NSE] Parse error: {e}")
            return None
    
    def start_paper_trading(self) -> bool:
        """Start paper trading session."""
        try:
            if self.is_running:
                self.logger.warning("Paper trading already running")
                return False
            
            # Check AngelOne connection
            if not self.smart_api:
                self.logger.error("AngelOne not connected - cannot start paper trading")
                return False
            
            # Start WebSocket feed for real-time prices
            self._start_websocket_feed()
            
            # Reset daily state if new day
            self._check_daily_reset()
            
            self.is_running = True
            self.start_time = datetime.now()
            self.last_update_time = datetime.now()
            
            self.logger.info(f"Paper trading started at {self.start_time}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start paper trading: {e}")
            return False
    
    def stop_paper_trading(self) -> bool:
        """Stop paper trading session."""
        try:
            if not self.is_running:
                self.logger.warning("Paper trading not running")
                return False
            
            self.is_running = False
            
            # Close all open positions
            self._close_all_positions("session_end")
            
            # Save final state
            self._save_state()
            
            self.logger.info(f"Paper trading stopped. Final P&L: {self.portfolio.total_pnl:.2f}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to stop paper trading: {e}")
            return False
    
    def stop(self) -> bool:
        """Stop paper trading session (alias for stop_paper_trading)."""
        return self.stop_paper_trading()
    
    def _save_state_to_file(self):
        """Write current state to JSON for dashboard"""
        import json, os
        from datetime import datetime
        
        os.makedirs('output/decisions', exist_ok=True)
        
        # Serialize open positions
        open_positions = []
        for tid, trade in self.active_trades.items():
            open_positions.append({
                'trade_id': tid,
                'strategy': trade.strategy,
                'direction': trade.direction,
                'option_type': trade.option_type,
                'strike': trade.strike,
                'entry_price': round(trade.entry_price, 2),
                'quantity': trade.quantity,
                'lots': trade.quantity // 65,
                'entry_time': str(trade.entry_time),
                'confidence': trade.confidence_score,
                'unrealized_pnl': round(trade.max_unrealized, 2)
            })
        
        # Serialize closed trades
        closed_trades = []
        for trade in getattr(self, 'trade_history', [])[-20:]:  # Last 20
            closed_trades.append({
                'trade_id': trade.trade_id,
                'strategy': trade.strategy,
                'direction': trade.direction,
                'option_type': trade.option_type,
                'strike': trade.strike,
                'entry_price': round(trade.entry_price, 2),
                'exit_price': round(trade.exit_price or 0, 2),
                'entry_time': str(trade.entry_time),
                'exit_time': str(trade.exit_time),
                'pnl': round(trade.pnl, 2),
                'pnl_pct': round(trade.pnl_pct, 2),
                'exit_reason': trade.exit_reason,
                'status': 'WIN' if trade.pnl > 0 else 'LOSS'
            })
        
        # Serialize signals
        signals = []
        for sig in getattr(self, 'signals_today', [])[-10:]:
            signals.append({
                'time': str(sig.get('time', '')),
                'strategy': sig.get('strategy', ''),
                'direction': sig.get('direction', ''),
                'strength': sig.get('confidence', 0),
                'signals': sig.get('signals_used', [])
            })
        
        state = {
            'nifty_spot': round(getattr(self, 'nifty_spot', 0), 2),
            'vix': round(getattr(self, 'current_vix', 15.0), 2),
            'pcr': round(getattr(self, 'current_pcr', 1.0), 2),
            'open_positions': open_positions,
            'today_pnl': round(self.portfolio.daily_pnl, 2),
            'total_pnl': round(self.portfolio.total_pnl, 2),
            'capital': round(self.portfolio.cash, 2),
            'total_value': round(self.portfolio.total_value, 2),
            'win_rate': round(self.portfolio.win_rate, 1),
            'trades_count': self.portfolio.trades_count,
            'winning_trades': self.portfolio.winning_trades,
            'losing_trades': self.portfolio.losing_trades,
            'max_drawdown': round(self.portfolio.max_drawdown, 2),
            'profit_factor': round(
                self.portfolio.winning_trades / 
                max(self.portfolio.losing_trades, 1), 2
            ),
            'signals_today': signals,
            'trades': closed_trades,
            'mode': 'PAPER',
            'status': 'ACTIVE',
            'last_update': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'strategy_status': {
                'ORB_OI': 'ACTIVE',
                'VWAP_PCR': 'ACTIVE',
                'Supertrend_OI': 'ACTIVE'
            }
        }
        
        try:
            with open('output/decisions/paper_trading_state.json', 'w') as f:
                json.dump(state, f, indent=2, default=str)
        except Exception as e:
            print(f"[STATE] Save error: {e}")
    
    def _log_signal(self, signal_data):
        """Log signal to JSONL file for dashboard"""
        import json, os
        from datetime import datetime
        
        os.makedirs('output/decisions', exist_ok=True)
        
        entry = {
            'timestamp': datetime.now().strftime('%H:%M:%S'),
            'strategy': signal_data.get('strategy', ''),
            'direction': signal_data.get('direction', ''),
            'confidence': signal_data.get('confidence', 0),
            'signal_type': signal_data.get('strategy', ''),
            'spot': getattr(self, 'nifty_spot', 0)
        }
        
        try:
            with open('output/decisions/jarvis_decisions.jsonl', 'a') as f:
                f.write(json.dumps(entry) + '\n')
        except Exception as e:
            pass
    
    def update_market_data(self) -> None:
        """Update market data and check positions."""
        try:
            if not self.is_running:
                return
            
            current_time = datetime.now()
            
            # Check if enough time has passed for update
            if self.last_update_time:
                time_since_update = (current_time - self.last_update_time).total_seconds()
                if time_since_update < self.update_interval:
                    return
            
            self.last_update_time = current_time
            
            # Get current market data
            market_data = self._get_current_market_data()
            if not market_data:
                return
            
            # Update active positions
            self._update_positions(market_data)
            
            # Check for new trade opportunities
            self._check_trade_opportunities(market_data)
            
            # Update portfolio metrics
            self._update_portfolio_metrics()
            
            # Check for circuit breakers
            self._check_circuit_breakers()
            
            # Save state periodically
            self._check_save_state()
            
        except Exception as e:
            self.logger.error(f"Failed to update market data: {e}")
    
    def _get_current_market_data(self) -> Optional[Dict[str, Any]]:
        """Get current market data using AngelOne live data."""
        try:
            # Get spot price from AngelOne
            spot = self.get_live_nifty_price()
            if not spot:
                return None
            
            # Get option chain from AngelOne
            option_chain = self.get_live_option_chain(spot)
            if not option_chain:
                return None
            
            # Get candles with indicators (fallback to data manager)
            candles = self.data_manager.get_candles('FIVE_MINUTE', 20)
            if candles.empty:
                return None
            
            # Get other data (fallback to data manager)
            vix = self.data_manager.get_india_vix()
            pcr = self.data_manager.get_pcr()
            
            # Get regime
            regime = self._get_current_regime()
            
            # Get sentiment
            sentiment = self.data_manager.get_sentiment()
            
            return {
                'spot': spot,
                'option_chain': option_chain,
                'candles': candles,
                'vix': vix,
                'pcr': pcr,
                'regime': regime,
                'sentiment': sentiment,
                'timestamp': datetime.now()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get market data: {e}")
            return None
    
    def _get_current_regime(self) -> str:
        """Get current market regime."""
        try:
            # This would use the regime detector
            # For now, return a simple regime based on VIX
            vix = self.data_manager.get_india_vix()
            
            if vix > 25:
                return 'crisis'
            elif vix > 20:
                return 'momentum_down'
            elif vix < 12:
                return 'low_vol_squeeze'
            else:
                return 'mean_reversion'
                
        except Exception as e:
            self.logger.error(f"Failed to get regime: {e}")
            return 'unknown'
    
    def _update_positions(self, market_data: Dict[str, Any]) -> None:
        """Update active positions with current market data."""
        try:
            option_chain = market_data['option_chain']
            trades_to_close = []
            
            for trade_id, trade in self.active_trades.items():
                # Get current option price
                strikes_data = option_chain.get('strikes', {})
                if trade.strike not in strikes_data or trade.option_type not in strikes_data[trade.strike]:
                    continue
                
                option_data = strikes_data[trade.strike][trade.option_type]
                current_price = option_data.get('ltp', 0)
                
                if current_price == 0:
                    continue
                
                # Calculate unrealized P&L
                unrealized_pnl = self._calculate_unrealized_pnl(trade, current_price)
                unrealized_pct = ((current_price - trade.entry_price) / trade.entry_price) * 100
                if trade.direction == 'bearish':
                    unrealized_pct = -unrealized_pct
                
                # Update max/min unrealized
                trade.max_unrealized = max(trade.max_unrealized, unrealized_pnl)
                trade.min_unrealized = min(trade.min_unrealized, unrealized_pnl)
                
                # Check exit conditions
                exit_reason = self._check_exit_conditions(trade, market_data, current_price)
                
                if exit_reason:
                    self._close_trade(trade_id, current_price, exit_reason)
                    trades_to_close.append(trade_id)
            
            # Remove closed trades from active list
            for trade_id in trades_to_close:
                del self.active_trades[trade_id]
            
        except Exception as e:
            self.logger.error(f"Failed to update positions: {e}")
    
    def _calculate_unrealized_pnl(self, trade: PaperTrade, current_price: float) -> float:
        """Calculate unrealized P&L for a trade."""
        try:
            if trade.direction == 'bullish':
                return (current_price - trade.entry_price) * trade.quantity
            else:
                return (trade.entry_price - current_price) * trade.quantity
                
        except Exception as e:
            self.logger.error(f"Failed to calculate unrealized P&L: {e}")
            return 0.0
    
    def _check_exit_conditions(self, trade: PaperTrade, market_data: Dict[str, Any], 
                             current_price: float) -> Optional[str]:
        """Check if trade should be closed."""
        try:
            # Get strategy-specific exit conditions
            strategy_name = trade.strategy.lower()
            
            # Calculate unrealized P&L percentage
            unrealized_pct = ((current_price - trade.entry_price) / trade.entry_price) * 100
            if trade.direction == 'bearish':
                unrealized_pct = -unrealized_pct
            
            # Check stop loss (would be calculated from strategy)
            stop_loss_pct = 25  # Default 25% SL
            if unrealized_pct <= -stop_loss_pct:
                return 'stop_loss'
            
            # Check targets (would be calculated from strategy)
            target_pct = 60  # Default 60% target
            if unrealized_pct >= target_pct:
                return 'target_hit'
            
            # Check time exit
            current_time = datetime.now().time()
            force_close_time = market_time.parse_time('15:15')
            if current_time >= force_close_time:
                return 'time_exit'
            
            # Check circuit breaker
            if self.risk_manager.circuit_breaker_active:
                return 'circuit_breaker'
            
            # Strategy-specific exits
            if strategy_name == 'orb_oi':
                return self._check_orb_exit(trade, market_data, current_price)
            elif strategy_name == 'vwap_pcr':
                return self._check_vwap_exit(trade, market_data, current_price)
            elif strategy_name == 'supertrend_oi':
                return self._check_supertrend_exit(trade, market_data, current_price)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check exit conditions: {e}")
            return None
    
    def _check_orb_exit(self, trade: PaperTrade, market_data: Dict[str, Any], 
                       current_price: float) -> Optional[str]:
        """Check ORB strategy specific exit conditions."""
        try:
            # ORB exit: price re-enters OR range
            # This would need the original OR range data
            # For now, implement a simplified version
            
            # If price has moved significantly against position, close
            unrealized_pct = ((current_price - trade.entry_price) / trade.entry_price) * 100
            if trade.direction == 'bearish':
                unrealized_pct = -unrealized_pct
            
            if unrealized_pct < -15:  # 15% adverse move
                return 'orb_re_entry'
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check ORB exit: {e}")
            return None
    
    def _check_vwap_exit(self, trade: PaperTrade, market_data: Dict[str, Any], 
                        current_price: float) -> Optional[str]:
        """Check VWAP strategy specific exit conditions."""
        try:
            # VWAP exit: candle close below/above VWAP
            candles = market_data.get('candles')
            if candles is None or len(candles) < 2:
                return None
            
            latest_candle = candles.iloc[-1]
            vwap = latest_candle.get('vwap', 0)
            
            if vwap == 0:
                return None
            
            if trade.direction == 'bullish' and latest_candle['close'] < vwap:
                return 'vwap_cross'
            elif trade.direction == 'bearish' and latest_candle['close'] > vwap:
                return 'vwap_cross'
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check VWAP exit: {e}")
            return None
    
    def _check_supertrend_exit(self, trade: PaperTrade, market_data: Dict[str, Any], 
                             current_price: float) -> Optional[str]:
        """Check Supertrend strategy specific exit conditions."""
        try:
            # Supertrend exit: Supertrend flips opposite direction
            candles = market_data.get('candles')
            if candles is None or len(candles) < 2:
                return None
            
            latest_candle = candles.iloc[-1]
            supertrend_direction = latest_candle.get('supertrend_direction', 0)
            
            if trade.direction == 'bullish' and supertrend_direction == -1:
                return 'supertrend_flip'
            elif trade.direction == 'bearish' and supertrend_direction == 1:
                return 'supertrend_flip'
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to check Supertrend exit: {e}")
            return None
    
    def _close_trade(self, trade_id: str, exit_price: float, exit_reason: str) -> None:
        """Close a paper trade."""
        try:
            if trade_id not in self.active_trades:
                return
            
            trade = self.active_trades[trade_id]
            
            # Calculate realized P&L
            realized_pnl = self._calculate_realized_pnl(trade, exit_price)
            realized_pct = ((exit_price - trade.entry_price) / trade.entry_price) * 100
            if trade.direction == 'bearish':
                realized_pct = -realized_pct
            
            # Calculate commissions
            commissions = self._calculate_trade_commissions(trade.entry_price, exit_price, trade.quantity)
            
            # Update trade
            trade.exit_time = datetime.now()
            trade.exit_price = exit_price
            trade.exit_reason = exit_reason
            trade.pnl = realized_pnl - commissions
            trade.pnl_pct = realized_pct
            trade.commissions = commissions
            trade.status = 'CLOSED'
            
            # Update portfolio
            self.portfolio.total_pnl += trade.pnl
            self.portfolio.cash += exit_price * trade.quantity - commissions
            
            # Update statistics
            self.portfolio.trades_count += 1
            if trade.pnl > 0:
                self.portfolio.winning_trades += 1
            else:
                self.portfolio.losing_trades += 1
            
            # Move to history
            self.trade_history.append(trade)
            
            self.logger.info(f"Paper trade closed: {trade_id} P&L={trade.pnl:.2f} Reason={exit_reason}")
            
        except Exception as e:
            self.logger.error(f"Failed to close trade: {e}")
    
    def _calculate_realized_pnl(self, trade: PaperTrade, exit_price: float) -> float:
        """Calculate realized P&L for closed trade."""
        try:
            if trade.direction == 'bullish':
                return (exit_price - trade.entry_price) * trade.quantity
            else:
                return (trade.entry_price - exit_price) * trade.quantity
                
        except Exception as e:
            self.logger.error(f"Failed to calculate realized P&L: {e}")
            return 0.0
    
    def _calculate_trade_commissions(self, entry_price: float, exit_price: float, quantity: int) -> float:
        """Calculate total commissions for a trade."""
        try:
            # Entry commissions
            entry_value = entry_price * quantity
            entry_brokerage = self.brokerage_per_order
            entry_exchange = entry_value * self.exchange_charges_pct
            entry_gst = (entry_brokerage + entry_exchange) * self.gst_pct
            entry_stamp = entry_value * self.stamp_duty_buy_pct
            entry_total = entry_brokerage + entry_exchange + entry_gst + entry_stamp
            
            # Exit commissions
            exit_value = exit_price * quantity
            exit_brokerage = self.brokerage_per_order
            exit_exchange = exit_value * self.exchange_charges_pct
            exit_gst = (exit_brokerage + exit_exchange) * self.gst_pct
            exit_stt = exit_value * self.stt_sell_pct
            exit_total = exit_brokerage + exit_exchange + exit_gst + exit_stt
            
            return entry_total + exit_total
            
        except Exception as e:
            self.logger.error(f"Failed to calculate commissions: {e}")
            return 0.0
    
    def _check_trade_opportunities(self, market_data: Dict[str, Any]) -> None:
        """Check for new trade opportunities using unified signal logic."""
        try:
            # Check if we can take new positions
            if len(self.active_trades) >= self.max_positions:
                return
            
            # Get spot price
            spot = market_data['spot']
            if spot is None:
                return
            
            # Store price history
            if not hasattr(self, 'price_history'):
                self.price_history = []
            self.price_history.append(spot)
            
            # Get option chain
            option_chain = market_data['option_chain']
            
            # Evaluate signals using SAME logic as backtest
            strat, direction, conf, sigs, extra = self.evaluate_signals(
                spot, self.price_history, option_chain, market_data['timestamp']
            )
            
            if strat and direction:
                sig_names = [s[0] for s in sigs]
                self.logger.info(f"SIGNAL: {strat} {direction} conf={conf} sigs={sig_names}")
                
                # Get premium
                if option_chain and option_chain.get('strikes'):
                    otype = 'CE' if direction == 'bullish' else 'PE'
                    atm = round(spot / 50) * 50
                    key = f'{otype.lower()}_ltp'
                    best_s, best_p = None, 0
                    for delta in range(-5, 6):
                        s = atm + delta * 50
                        sd = option_chain['strikes'].get(s, {})
                        p = float(sd.get(key, 0))
                        if 10 < p < 400 and (best_s is None or abs(s-atm) < abs(best_s-atm)):
                            best_s, best_p = s, p
                    
                    if best_s and best_p > 10:
                        self.logger.info(f"PAPER TRADE: {strat} {direction} {otype} {best_s} @{best_p:.2f} conf={conf}")
                        # Log to decisions file
                        self._log_decision({
                            'time': str(market_data['timestamp']),
                            'strategy': strat,
                            'direction': direction,
                            'option_type': otype,
                            'strike': best_s,
                            'premium': best_p,
                            'confidence': conf,
                            'signals': sig_names,
                            'spot': spot,
                            'action': 'PAPER_ENTRY'
                        })
                        
                        # Execute paper trade
                        setup = {
                            'strategy': strat,
                            'direction': direction,
                            'confidence_score': conf,
                            'signals_used': sig_names,
                            'timestamp': market_data['timestamp']
                        }
                        self._execute_paper_trade(setup, market_data)
                    
        except Exception as e:
            self.logger.error(f"Failed to check trade opportunities: {e}")
    
    def _generate_paper_signals(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Generate trading signals for paper trading."""
        try:
            # This would use the actual signal generators
            # For now, implement simplified signal generation
            signals = {}
            
            # Generate ORB signal
            if self._is_orb_window(market_data['timestamp']):
                direction = 'bullish' if market_data['spot'] > 20000 else 'bearish'
                signals['orb_breakout'] = {
                    'direction': direction,
                    'strength': 75,
                    'metadata': {}
                }
            
            # Generate OI signal
            pcr = market_data.get('pcr', 1.0)
            if pcr > 1.2:
                signals['oi_direction_confirm'] = {
                    'direction': 'bullish',
                    'strength': 70,
                    'metadata': {'pe_ce_ratio': pcr}
                }
            elif pcr < 0.8:
                signals['oi_direction_confirm'] = {
                    'direction': 'bearish',
                    'strength': 70,
                    'metadata': {'pe_ce_ratio': pcr}
                }
            
            return signals
            
        except Exception as e:
            self.logger.error(f"Failed to generate signals: {e}")
            return {}
    
    def _is_orb_window(self, timestamp: datetime) -> bool:
        """Check if current time is in ORB window."""
        try:
            current_time = timestamp.time()
            orb_start = market_time.parse_time('09:20')
            orb_end = market_time.parse_time('10:30')
            
            return orb_start <= current_time <= orb_end
            
        except Exception as e:
            self.logger.error(f"Failed to check ORB window: {e}")
            return False
    
    def _generate_paper_setups(self, signals: Dict[str, Any], market_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate trade setups for paper trading."""
        try:
            setups = []
            
            # ORB + OI setup
            if 'orb_breakout' in signals and 'oi_direction_confirm' in signals:
                orb_signal = signals['orb_breakout']
                oi_signal = signals['oi_direction_confirm']
                
                if orb_signal['direction'] == oi_signal['direction']:
                    setup = {
                        'strategy': 'ORB_OI',
                        'direction': orb_signal['direction'],
                        'confidence_score': int((orb_signal['strength'] + oi_signal['strength']) / 2),
                        'signals_used': ['orb_breakout', 'oi_direction_confirm'],
                        'timestamp': market_data['timestamp']
                    }
                    setups.append(setup)
            
            return setups
            
        except Exception as e:
            self.logger.error(f"Failed to generate setups: {e}")
            return []
    
    def _should_take_paper_trade(self, setup: Dict[str, Any]) -> bool:
        """Check if paper trade should be taken."""
        try:
            # Check confidence score
            if setup['confidence_score'] < 65:
                return False
            
            # Check risk manager validation
            trade_params = {
                'entry_price': 100,  # Would be calculated from setup
                'stop_loss_price': 75,
                'lots': 1
            }
            
            validation = self.risk_manager.validate_trade(trade_params)
            if not validation['valid']:
                return False
            
            # Check available capital
            if self.portfolio.cash < 10000:  # Minimum capital
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to evaluate paper trade: {e}")
            return False
    
    def _execute_paper_trade(self, setup: Dict[str, Any], market_data: Dict[str, Any]) -> None:
        """Execute a paper trade."""
        try:
            # SAFETY: Paper trading only. Real money disabled.
            assert not getattr(self, 'live_trading_enabled', False), \
                  "SAFETY: Live trading not allowed"
            # Generate trade ID
            trade_id = f"paper_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            # Select strike and option type
            spot = market_data['spot']
            option_type = 'CE' if setup['direction'] == 'bullish' else 'PE'
            strike = self._select_strike(setup['direction'], market_data['option_chain'], spot)
            
            # Get option price
            option_chain = market_data['option_chain']['strikes']
            if strike not in option_chain or option_type not in option_chain[strike]:
                return
            
            entry_price = option_chain[strike][option_type]['ltp']
            
            # Calculate position size
            lots = 1  # Simplified
            quantity = lots * 65  # Nifty lot size
            
            # Calculate entry cost
            entry_cost = self._calculate_trade_commissions(entry_price, entry_price, quantity)
            
            # Create trade
            trade = PaperTrade(
                trade_id=trade_id,
                timestamp=setup['timestamp'],
                strategy=setup['strategy'],
                direction=setup['direction'],
                option_type=option_type,
                strike=strike,
                entry_price=entry_price,
                quantity=quantity,
                confidence_score=setup['confidence_score'],
                signals_used=setup['signals_used'],
                regime=market_data.get('regime', 'unknown'),
                status='OPEN',
                entry_time=setup['timestamp'],
                commissions=entry_cost
            )
            
            # Add to active trades
            self.active_trades[trade_id] = trade
            
            # Update portfolio
            total_cost = entry_price * quantity + entry_cost
            self.portfolio.cash -= total_cost
            
            self.logger.info(f"Paper trade executed: {trade_id} {setup['strategy']} {setup['direction']} {strike} @ {entry_price}")
            
            print(f"""
╔════════════════════════════════════╗
║         JARVIS PAPER TRADE           ║
╠════════════════════════════════════╣
║ Time:     {trade.entry_time}
║ Strategy: {trade.strategy}
║ Direction:{trade.direction}
║ Strike:   {trade.strike} {trade.option_type}
║ Premium:  ₹{trade.entry_price:.2f}
║ Quantity: {trade.quantity} ({trade.quantity//65} lot)
║ Capital:  ₹{self.portfolio.cash:,.0f}
║ Confidence: {trade.confidence_score:.0f}%
╚════════════════════════════════════╝
""")
            
        except Exception as e:
            self.logger.error(f"Failed to execute paper trade: {e}")
    
    def _select_strike(self, direction: str, option_chain: Dict[str, Any], spot: float) -> int:
        """Select strike price for paper trade."""
        try:
            strikes = list(option_chain['strikes'].keys())
            strikes.sort()
            
            if direction == 'bullish':
                # For CE, select ATM or 1 strike ITM
                atm_strikes = [s for s in strikes if s <= spot]
                if atm_strikes:
                    return max(atm_strikes)
            else:
                # For PE, select ATM or 1 strike ITM
                atm_strikes = [s for s in strikes if s >= spot]
                if atm_strikes:
                    return min(atm_strikes)
            
            # Fallback to nearest strike
            return min(strikes, key=lambda s: abs(s - spot))
            
        except Exception as e:
            self.logger.error(f"Failed to select strike: {e}")
            return int(spot / 50) * 50
    
    def _update_portfolio_metrics(self) -> None:
        """Update portfolio performance metrics."""
        try:
            # Calculate open positions value
            open_positions_value = 0.0
            for trade in self.active_trades.values():
                # This would use current option prices
                # For now, use entry price as placeholder
                open_positions_value += trade.entry_price * trade.quantity
            
            self.portfolio.open_positions_value = open_positions_value
            self.portfolio.total_value = self.portfolio.cash + open_positions_value
            
            # Update drawdown
            if self.portfolio.total_value > self.portfolio.peak_value:
                self.portfolio.peak_value = self.portfolio.total_value
                self.portfolio.current_drawdown = 0.0
            else:
                self.portfolio.current_drawdown = (self.portfolio.peak_value - self.portfolio.total_value) / self.portfolio.peak_value
                self.portfolio.max_drawdown = max(self.portfolio.max_drawdown, self.portfolio.current_drawdown)
            
            # Update statistics
            if self.portfolio.trades_count > 0:
                self.portfolio.win_rate = (self.portfolio.winning_trades / self.portfolio.trades_count) * 100
                self.portfolio.avg_trade = self.portfolio.total_pnl / self.portfolio.trades_count
            
            # Add to equity curve
            self.portfolio.equity_curve.append({
                'timestamp': datetime.now(),
                'total_value': self.portfolio.total_value,
                'cash': self.portfolio.cash,
                'open_positions': open_positions_value,
                'drawdown': self.portfolio.current_drawdown
            })
            
        except Exception as e:
            self.logger.error(f"Failed to update portfolio metrics: {e}")
    
    def _check_circuit_breakers(self) -> None:
        """Check and handle circuit breakers."""
        try:
            # Check daily loss limit
            daily_loss = max(0, -self.portfolio.daily_pnl)
            max_daily_loss = self.config.get('capital', {}).get('max_daily_loss', 4000)
            
            if daily_loss >= max_daily_loss:
                self.logger.critical(f"Daily loss limit reached: {daily_loss}")
                self._close_all_positions("circuit_breaker")
                return
            
            # Check consecutive losses
            consecutive_losses = self.risk_manager.consecutive_losses
            max_consecutive = self.config.get('capital', {}).get('max_consecutive_losses', 2)
            
            if consecutive_losses >= max_consecutive:
                self.logger.critical(f"Max consecutive losses: {consecutive_losses}")
                self._close_all_positions("circuit_breaker")
                return
            
        except Exception as e:
            self.logger.error(f"Failed to check circuit breakers: {e}")
    
    def _close_all_positions(self, reason: str) -> None:
        """Close all active positions."""
        try:
            market_data = self._get_current_market_data()
            if not market_data:
                return
            
            option_chain = market_data['option_chain']['strikes']
            
            for trade_id, trade in list(self.active_trades.items()):
                # Get current price
                if trade.strike in option_chain and trade.option_type in option_chain[trade.strike]:
                    current_price = option_chain[trade.strike][trade.option_type]['ltp']
                    self._close_trade(trade_id, current_price, reason)
            
            self.active_trades.clear()
            
        except Exception as e:
            self.logger.error(f"Failed to close all positions: {e}")
    
    def _check_daily_reset(self) -> None:
        """Check if daily reset is needed."""
        try:
            current_date = datetime.now().date()
            
            if current_date > self.daily_reset_date:
                self._reset_daily_metrics()
                self.daily_reset_date = current_date
                
        except Exception as e:
            self.logger.error(f"Failed to check daily reset: {e}")
    
    def _reset_daily_metrics(self) -> None:
        """Reset daily metrics."""
        try:
            self.portfolio.daily_pnl = 0.0
            
            # Reset risk manager daily metrics
            self.risk_manager.reset_daily_metrics()
            
            self.logger.info("Daily metrics reset")
            
        except Exception as e:
            self.logger.error(f"Failed to reset daily metrics: {e}")
    
    def run_paper_trading_loop(self) -> None:
        """Main paper trading loop that runs every 5 minutes during market hours."""
        try:
            import time
            from datetime import date
            
            # Holiday check
            HOLIDAYS_2025 = [
                date(2025,1,26), date(2025,3,14),
                date(2025,4,14), date(2025,4,18),
                date(2025,5,1), date(2025,8,15),
                date(2025,10,2), date(2025,10,24),
                date(2025,11,5), date(2025,12,25)
            ]
            if date.today() in HOLIDAYS_2025:
                print("[HOLIDAY] Market closed today")
                return
            
            self.logger.info("Starting paper trading main loop")
            
            # Initialize price history
            if not hasattr(self, 'price_history'):
                self.price_history = []
            
            # Initialize daily trades list
            if not hasattr(self, 'today_trades'):
                self.today_trades = []
            
            # Initialize signals list
            if not hasattr(self, 'signals_today'):
                self.signals_today = []
            
            # Initialize state save timer
            last_state_save = 0
            
            # Save initial state immediately
            self._save_state_to_file()
            
            while self.is_running:
                current_time = datetime.now()
                current_time_only = current_time.time()
                
                # Check if within market hours (9:15-15:30)
                market_start = market_time.parse_time('09:15')
                market_end = market_time.parse_time('15:30')
                
                if market_start <= current_time_only <= market_end:
                    # Get live Nifty spot price
                    spot = self.get_live_nifty_price()
                    if spot is None:
                        self.logger.warning("Failed to get live Nifty price")
                        time.sleep(60)  # Wait 1 minute and retry
                        continue
                    
                    # Store in price history
                    self.price_history.append(spot)
                    
                    # Get live option chain
                    option_chain = self.get_live_option_chain(spot)
                    
                    # If len(price_history) >= 22: evaluate signals
                    if len(self.price_history) >= 22:
                        strat, direction, conf, sigs, extra = self.evaluate_signals(
                            spot, self.price_history, option_chain, current_time
                        )
                        
                        if strat and direction:
                            sig_names = [s[0] for s in sigs]
                            self.logger.info(f"SIGNAL: {strat} {direction} conf={conf} sigs={sig_names}")
                            
                            # Get premium
                            if option_chain and option_chain.get('strikes'):
                                otype = 'CE' if direction == 'bullish' else 'PE'
                                atm = round(spot / 50) * 50
                                key = f'{otype.lower()}_ltp'
                                best_s, best_p = None, 0
                                for delta in range(-5, 6):
                                    s = atm + delta * 50
                                    sd = option_chain['strikes'].get(s, {})
                                    p = float(sd.get(key, 0))
                                    if 10 < p < 400 and (best_s is None or abs(s-atm) < abs(best_s-atm)):
                                        best_s, best_p = s, p
                                
                                if best_s and best_p > 10:
                                    self.logger.info(f"PAPER TRADE: {strat} {direction} {otype} {best_s} @{best_p:.2f} conf={conf}")
                                    
                                    # Log to decisions file
                                    self._log_decision({
                                        'time': str(current_time),
                                        'strategy': strat,
                                        'direction': direction,
                                        'option_type': otype,
                                        'strike': best_s,
                                        'premium': best_p,
                                        'confidence': conf,
                                        'signals': sig_names,
                                        'spot': spot,
                                        'action': 'PAPER_ENTRY'
                                    })
                                    
                                    # Execute paper trade
                                    setup = {
                                        'strategy': strat,
                                        'direction': direction,
                                        'confidence_score': conf,
                                        'signals_used': sig_names,
                                        'timestamp': current_time
                                    }
                                    self._execute_paper_trade(setup, {'spot': spot, 'option_chain': option_chain})
                    
                    # Check exits on open paper positions
                    self.update_market_data()
                    
                    # Save state to file every 5 seconds
                    if time.time() - last_state_save > 5:
                        self._save_state_to_file()
                        last_state_save = time.time()
                    
                    # Write current state to output/decisions/paper_trading_state.json
                    self._write_paper_trading_state(current_time, spot)
                    
                else:
                    self.logger.info(f"Outside market hours: {current_time_only}")
                    
                    # Save state to file every 5 seconds even outside market hours
                    if time.time() - last_state_save > 5:
                        self._save_state_to_file()
                        last_state_save = time.time()
                
                # Wait for 5 minutes
                time.sleep(300)  # 300 seconds = 5 minutes
                
        except KeyboardInterrupt:
            self.logger.info("Paper trading loop interrupted by user")
        except Exception as e:
            self.logger.error(f"Error in paper trading loop: {e}")
        finally:
            self.stop_paper_trading()
    
    def _log_decision(self, decision_data: dict) -> None:
        """Log trading decisions to output/decisions/jarvis_decisions.jsonl."""
        try:
            from pathlib import Path
            
            # Create decisions directory if not exists
            decisions_dir = Path("output/decisions")
            decisions_dir.mkdir(parents=True, exist_ok=True)
            
            # Create log file for streaming decisions
            log_file = decisions_dir / "jarvis_decisions.jsonl"
            
            # Write decision as JSON line
            with open(log_file, 'a') as f:
                f.write(json.dumps(decision_data) + '\n')
                
        except Exception as e:
            self.logger.error(f"Failed to log decision: {e}")
    
    def _write_paper_trading_state(self, timestamp: datetime, spot: float) -> None:
        """Write current paper trading state to JSON."""
        try:
            from pathlib import Path
            
            # Create decisions directory if not exists
            decisions_dir = Path("output/decisions")
            decisions_dir.mkdir(parents=True, exist_ok=True)
            
            # Prepare state data
            state_data = {
                "last_update": timestamp.strftime('%Y-%m-%d %H:%M:%S'),
                "nifty_spot": spot,
                "open_positions": [
                    {
                        "trade_id": trade.trade_id,
                        "strategy": trade.strategy,
                        "direction": trade.direction,
                        "option_type": trade.option_type,
                        "strike": trade.strike,
                        "entry_price": trade.entry_price,
                        "pnl": trade.pnl,
                        "status": trade.status
                    }
                    for trade in self.active_trades.values()
                ],
                "today_trades": self.today_trades,
                "today_pnl": sum(trade.get('pnl', 0) for trade in self.today_trades),
                "signals_today": self.signals_today
            }
            
            # Write state to file
            state_file = decisions_dir / "paper_trading_state.json"
            with open(state_file, 'w') as f:
                json.dump(state_data, f, indent=2)
                
        except Exception as e:
            self.logger.error(f"Failed to write paper trading state: {e}")
    
    def evaluate_signals(self, spot, candles_history, option_chain, current_time):
        """Unified signal evaluation - IDENTICAL to backtest engine."""
        import pandas as pd
        ct = pd.Timestamp(current_time)
        hm = ct.hour * 60 + ct.minute
        
        if hm < 560 or hm > 885:
            return None, None, 0, [], {}
        
        if len(candles_history) < 22:
            return None, None, 0, [], {}
        
        closes = [float(c) for c in candles_history]
        e9 = ema(pd.Series(closes), 9).tolist()
        e21 = ema(pd.Series(closes), 21).tolist()
        
        # EMA crossover
        cross_dir = None
        if e9[-2] <= e21[-2] and e9[-1] > e21[-1]: cross_dir = 'bullish'
        elif e9[-2] >= e21[-2] and e9[-1] < e21[-1]: cross_dir = 'bearish'
        
        # EMA trend
        ema_trend = None
        if e9[-1] > e21[-1] and e9[-2] > e21[-2]: ema_trend = 'bullish'
        elif e9[-1] < e21[-1] and e9[-2] < e21[-2]: ema_trend = 'bearish'
        
        # OI direction
        oi_dir = None
        if option_chain and option_chain.get('strikes'):
            pe_chg = sum(float(v.get('pe_change_oi',0)) for v in option_chain['strikes'].values() if float(v.get('pe_change_oi',0))>0)
            ce_chg = sum(float(v.get('ce_change_oi',0)) for v in option_chain['strikes'].values() if float(v.get('ce_change_oi',0))>0)
            if ce_chg > 0 and pe_chg/ce_chg > 1.2: oi_dir = 'bullish'
            elif pe_chg > 0 and ce_chg/pe_chg > 1.2: oi_dir = 'bearish'
        
        # PCR
        pcr_dir = None
        if option_chain:
            pcr_val = float(option_chain.get('pcr', 1.0))
            if pcr_val > 1.2: pcr_dir = 'bullish'
            elif pcr_val < 0.8: pcr_dir = 'bearish'
        
        # VWAP bounce (10:30-14:00)
        vwap_dir = None
        vwap_val = 0
        if 630 <= hm <= 840:
            cum_tp = sum((float(closes[i]) + float(closes[i])) / 2 for i in range(len(closes)))
            vwap_val = cum_tp / len(closes) if closes else 0
            if vwap_val > 0:
                dist_pct = abs(spot - vwap_val) / vwap_val * 100
                if dist_pct < 0.2:
                    vwap_dir = 'bullish' if spot > vwap_val else 'bearish'
        
        # Strategy matching
        strat = None
        direction = None
        conf = 0
        sigs = []
        extra = {}
        min_sigs = 2
        
        # VWAP + confirmation (10:30-14:00)
        if vwap_dir and 630 <= hm <= 840:
            sigs = [('VWAP', vwap_dir)]
            if pcr_dir == vwap_dir: sigs.append(('PCR', pcr_dir))
            if oi_dir == vwap_dir: sigs.append(('OI', oi_dir))
            if cross_dir == vwap_dir: sigs.append(('EMA', cross_dir))
            conf = min(50 + len(sigs) * 12, 95)
            if len(sigs) >= min_sigs and conf >= 65:
                direction = vwap_dir
                strat = 'VWAP_PCR'
                extra = {'vwap_at_entry': vwap_val}
        
        # Trend + OI (9:30-14:30)
        if strat is None and (cross_dir or ema_trend) and oi_dir and 570 <= hm <= 870:
            trend = cross_dir or ema_trend
            if trend == oi_dir:
                sigs = [('TREND', trend), ('OI', oi_dir)]
                if cross_dir == trend: sigs.append(('CROSS', cross_dir))
                if pcr_dir == trend: sigs.append(('PCR', pcr_dir))
                conf = min(50 + len(sigs) * 12, 95)
                if cross_dir: conf += 10
                conf = min(conf, 95)
                if len(sigs) >= min_sigs and conf >= 65:
                    direction = trend
                    strat = 'Supertrend_OI'
                    extra = {}
        
        return strat, direction, conf, sigs, extra

    def _check_save_state(self) -> None:
        """Check if state should be saved."""
        try:
            current_time = datetime.now()
            
            # Save every 30 minutes
            if not self.last_save_time or (current_time - self.last_save_time).total_seconds() > 1800:
                self._save_state()
                self.last_save_time = current_time
                
        except Exception as e:
            self.logger.error(f"Failed to check save state: {e}")
    
    def _save_state(self) -> None:
        """Save paper trading state to file."""
        try:
            state = {
                'portfolio': {
                    'cash': self.portfolio.cash,
                    'total_pnl': self.portfolio.total_pnl,
                    'trades_count': self.portfolio.trades_count,
                    'winning_trades': self.portfolio.winning_trades,
                    'losing_trades': self.portfolio.losing_trades,
                    'max_drawdown': self.portfolio.max_drawdown,
                    'peak_value': self.portfolio.peak_value
                },
                'active_trades': {
                    trade_id: {
                        'strategy': trade.strategy,
                        'direction': trade.direction,
                        'option_type': trade.option_type,
                        'strike': trade.strike,
                        'entry_price': trade.entry_price,
                        'quantity': trade.quantity,
                        'entry_time': trade.entry_time.isoformat(),
                        'confidence_score': trade.confidence_score
                    }
                    for trade_id, trade in self.active_trades.items()
                },
                'last_save': datetime.now().isoformat()
            }
            
            # Save to file
            output_dir = self.config.get('output', {}).get('decisions', 'output/decisions')
            filename = f"{output_dir}/paper_trading_state.json"
            
            with open(filename, 'w') as f:
                json.dump(state, f, indent=2, default=str)
            
            self.logger.debug(f"Paper trading state saved to {filename}")
            
        except Exception as e:
            self.logger.error(f"Failed to save state: {e}")
    
    def get_paper_trading_summary(self) -> Dict[str, Any]:
        """Get comprehensive paper trading summary."""
        try:
            return {
                'is_running': self.is_running,
                'start_time': self.start_time,
                'portfolio': {
                    'cash': self.portfolio.cash,
                    'total_value': self.portfolio.total_value,
                    'total_pnl': self.portfolio.total_pnl,
                    'pnl_pct': (self.portfolio.total_pnl / self.portfolio.initial_cash) * 100,
                    'open_positions': len(self.active_trades),
                    'open_positions_value': self.portfolio.open_positions_value,
                    'max_drawdown_pct': self.portfolio.max_drawdown * 100,
                    'current_drawdown_pct': self.portfolio.current_drawdown * 100
                },
                'performance': {
                    'total_trades': self.portfolio.trades_count,
                    'winning_trades': self.portfolio.winning_trades,
                    'losing_trades': self.portfolio.losing_trades,
                    'win_rate': self.portfolio.win_rate,
                    'avg_trade': self.portfolio.avg_trade,
                    'sharpe_ratio': self.portfolio.sharpe_ratio
                },
                'active_trades': [
                    {
                        'trade_id': trade.trade_id,
                        'strategy': trade.strategy,
                        'direction': trade.direction,
                        'option_type': trade.option_type,
                        'strike': trade.strike,
                        'entry_price': trade.entry_price,
                        'quantity': trade.quantity,
                        'confidence_score': trade.confidence_score,
                        'entry_time': trade.entry_time,
                        'max_unrealized': trade.max_unrealized,
                        'min_unrealized': trade.min_unrealized
                    }
                    for trade in self.active_trades.values()
                ]
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get paper trading summary: {e}")
            return {}
    
    def _send_eod_report(self):
        """Generate and save daily end-of-day report at 3:31 PM."""
        from datetime import datetime, time as dt_time
        
        current_time = datetime.now().time()
        target_time = dt_time(15, 31)  # 3:31 PM
        
        if current_time >= target_time:
            report = f"""
╔════════════════════════════════╗
║     JARVIS DAILY REPORT          ║
╠════════════════════════════════╣
║ Date: {datetime.now().strftime('%d-%b-%Y')}
║ Trades: {self.portfolio.trades_count}
║ Wins: {self.portfolio.winning_trades}
║ Losses: {self.portfolio.losing_trades}
║ Win Rate: {self.portfolio.win_rate:.1f}%
║ Daily P&L: Rs{self.portfolio.daily_pnl:,.0f}
║ Capital: Rs{self.portfolio.cash:,.0f}
╚════════════════════════════════╝
"""
            print(report)
            with open(f'output/daily_report_{datetime.now().strftime("%Y%m%d")}.txt','w') as f:
                f.write(report)
