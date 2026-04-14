"""
AngelOne data feed for JARVIS Nifty 50 Options AI.

Enhanced with comprehensive error handling, TOTP support, and WebSocket functionality.
"""
from __future__ import annotations

import time as time_module
import threading
import re
from datetime import datetime, time as dt_time
from typing import Dict, Any, Optional, List
import pandas as pd
import pyotp
from zoneinfo import ZoneInfo

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)
_IST = ZoneInfo("Asia/Kolkata")

try:
    from SmartApi import SmartConnect
    from SmartApi.smartExceptions import DataException
    SmartExceptions = None
except ImportError as e:
    print(f"Import error: {e}")
    SmartConnect = None
    SmartExceptions = None
    DataException = None

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


class AngelOneFeed:
    """AngelOne SmartAPI data feed implementation."""
    
    def __init__(self, config_data: Dict[str, Any]) -> None:
        if SmartConnect is None:
            raise ImportError("smartapi-python not installed. Run: pip install smartapi-python pyotp")
        
        self.config = config_data
        self.api_key = self.config.get('api_key', '')
        self.client_id = self.config.get('client_id', '')
        self.password = self.config.get('password', '')
        self.totp_secret = (self.config.get('totp_secret', '') or os.getenv('ANGEL_TOTP_SECRET', '')).strip()
        
        self.smart_api: Optional[SmartConnect] = None
        self.session_token: Optional[str] = None
        self.refresh_token: Optional[str] = None
        self.last_login_time: Optional[datetime] = None
        
        self.rate_limit_delay = 1.0 / self.config.get('rate_limit_per_second', 3)
        self.timeout = self.config.get('timeout_seconds', 30)
        self.max_retries = self.config.get('max_retries', 3)
        
        # Instrument tokens cache
        self.instrument_cache: Dict[str, str] = {}
        
    def login(self) -> bool:
        """Login to AngelOne SmartAPI using TOTP."""
        try:
            import pyotp
            
            # Generate TOTP
            totp = pyotp.TOTP(self.totp_secret)
            totp_code = totp.now()
            
            # Initialize SmartAPI
            self.smart_api = SmartConnect(api_key=self.api_key)
            
            # Login attempt
            login_data = self.smart_api.generateSession(
                self.client_id,
                self.password,
                totp_code
            )
            
            if login_data['status']:
                self.session_token = login_data['data']['jwtToken']
                self.refresh_token = login_data['data']['refreshToken']
                self.last_login_time = datetime.now()
                
                # Load instrument master
                self._load_instruments()
                
                logger.info("AngelOne login successful")
                return True
            else:
                logger.error(f"AngelOne login failed: {login_data.get('message', 'Unknown error')}")
                return False
                
        except Exception as e:
            logger.error(f"AngelOne login error: {e}")
            return False
    
    def _load_instruments(self) -> None:
        """Load instrument master for token mapping."""
        try:
            instruments = self.smart_api.searchInstrument('NIFTY')
            
            for instrument in instruments:
                symbol = instrument.get('symbol', '')
                token = instrument.get('token', '')
                exchange = instrument.get('exch_seg', '')
                
                if exchange == 'NFO' and 'NIFTY' in symbol:
                    self.instrument_cache[symbol] = token
            
            logger.info(f"Loaded {len(self.instrument_cache)} NIFTY instruments")
            
        except Exception as e:
            logger.error(f"Failed to load instruments: {e}")
    
    def _ensure_login(self) -> bool:
        """Ensure we have a valid login session."""
        if not self.smart_api:
            return self.login()
        
        # Check if session is expired (typically 24 hours)
        if self.last_login_time:
            hours_since_login = (datetime.now() - self.last_login_time).total_seconds() / 3600
            if hours_since_login > 23:
                logger.info("AngelOne session expired, re-logging in...")
                return self.login()
        
        return True
    
    def _retry_api_call(self, func, *args, **kwargs) -> Any:
        """Retry API call with exponential backoff and rate limit handling."""
        for attempt in range(self.max_retries):
            try:
                # Base delay + rate limiting
                time_module.sleep(self.rate_limit_delay)
                return func(*args, **kwargs)
            except Exception as e:
                if attempt == self.max_retries - 1:
                    raise
                
                # Check for rate limit errors
                error_str = str(e).lower()
                if 'access denied' in error_str or 'rate' in error_str or 'exceeding' in error_str:
                    wait_time = 5 + (2 ** attempt)  # Longer wait for rate limits
                    logger.warning(f"Rate limit hit, waiting {wait_time}s: {e}")
                else:
                    wait_time = 2 ** attempt
                    logger.warning(f"API call failed, retrying in {wait_time}s: {e}")
                
                time_module.sleep(wait_time)
    
    def get_nifty_spot(self) -> float:
        """Get current Nifty 50 spot price."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to AngelOne")
        
        try:
            # Use LTP data for spot
            token = self.instrument_cache.get('NIFTY 50')
            if not token:
                raise ValueError("NIFTY 50 token not found")
            
            ltp_data = self._retry_api_call(
                self.smart_api.ltpData,
                exchange='NSE',
                tradingsymbol='NIFTY 50',
                symboltoken=token
            )
            
            if ltp_data['status']:
                ltp = ltp_data['data']['ltp']
                logger.debug(f"Nifty spot: {ltp}")
                return float(ltp)
            else:
                raise ValueError(f"LTP data error: {ltp_data.get('message')}")
                
        except Exception as e:
            logger.error(f"Failed to get Nifty spot: {e}")
            raise
    
    def get_option_chain(self) -> Dict[str, Any]:
        """Get full option chain for current expiry."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to AngelOne")
        
        try:
            # Get option chain for NIFTY
            option_chain = self._retry_api_call(
                self.smart_api.optionChain,
                exchange='NFO',
                tradingsymbol='NIFTY',
                strikecount=50
            )
            
            if option_chain['status']:
                return self._normalize_option_chain(option_chain['data'])
            else:
                raise ValueError(f"Option chain error: {option_chain.get('message')}")
                
        except Exception as e:
            logger.error(f"Failed to get option chain: {e}")
            raise
    
    def _normalize_option_chain(self, raw_data: List[Dict]) -> Dict[str, Any]:
        """Normalize option chain data to standard format."""
        normalized = {
            'spot': raw_data[0].get('underlyingValue', 0) if raw_data else 0,
            'timestamp': datetime.now().isoformat(),
            'expiries': [],
            'strikes': {}
        }
        
        # Group by expiry
        expiries = {}
        for item in raw_data:
            expiry_date = item.get('expiryDate', '')
            if expiry_date not in expiries:
                expiries[expiry_date] = []
            expiries[expiry_date].append(item)
        
        normalized['expiries'] = list(expiries.keys())
        
        # Process current expiry (first one)
        current_expiry = list(expiries.keys())[0] if expiries else ''
        current_expiry_data = expiries.get(current_expiry, [])
        
        for item in current_expiry_data:
            strike = item.get('strikePrice', 0)
            
            if strike not in normalized['strikes']:
                normalized['strikes'][strike] = {}
            
            option_type = 'CE' if 'CE' in item.get('tradingSymbol', '') else 'PE'
            
            normalized['strikes'][strike][option_type] = {
                'symbol': item.get('tradingSymbol', ''),
                'token': item.get('symboltoken', ''),
                'ltp': item.get('lastPrice', 0),
                'bid': item.get('bidprice', 0),
                'ask': item.get('askprice', 0),
                'oi': item.get('openInterest', 0),
                'change_oi': item.get('changeinOpenInterest', 0),
                'volume': item.get('totalTradedVolume', 0),
                'iv': item.get('impliedVolatility', 0),
                'delta': item.get('delta', 0),
                'gamma': item.get('gamma', 0),
                'theta': item.get('theta', 0),
                'vega': item.get('vega', 0)
            }
        
        return normalized
    
    def get_historical_candles(self, symbol: str, token: str, interval: str, 
                             from_date: datetime, to_date: datetime) -> pd.DataFrame:
        """Get historical candle data."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to AngelOne")
        
        try:
            # Convert interval to AngelOne format
            interval_map = {
                'ONE_MINUTE': 'ONE_MINUTE',
                'FIVE_MINUTE': 'FIVE_MINUTE',
                'FIFTEEN_MINUTE': 'FIFTEEN_MINUTE',
                'THIRTY_MINUTE': 'THIRTY_MINUTE',
                'ONE_HOUR': 'ONE_HOUR',
                'ONE_DAY': 'ONE_DAY'
            }
            
            angel_interval = interval_map.get(interval, interval)
            
            # Format dates
            from_str = from_date.strftime('%Y-%m-%d %H:%M')
            to_str = to_date.strftime('%Y-%m-%d %H:%M')
            
            # Create historic data params
            historic_params = {
                "exchange": "NSE",
                "symboltoken": token,
                "interval": angel_interval,
                "fromdate": from_str,
                "todate": to_str
            }
            
            candles_data = self._retry_api_call(
                self.smart_api.getCandleData,
                historicDataParams=historic_params
            )
            
            if candles_data['status']:
                df = pd.DataFrame(candles_data['data'], columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df.set_index('timestamp', inplace=True)
                return df
            else:
                raise ValueError(f"Historical data error: {candles_data.get('message')}")
                
        except Exception as e:
            logger.error(f"Failed to get historical candles: {e}")
            raise
    
    def get_option_greeks(self, strike: int, option_type: str, expiry: str) -> Dict[str, float]:
        """Get option Greeks (if available from broker)."""
        # This would be implemented if AngelOne provides Greeks API
        # For now, return empty dict to trigger calculation
        return {}
    
    def get_market_depth(self, symbol: str, token: str) -> Dict[str, Any]:
        """Get market depth (Level 2 data)."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to AngelOne")
        
        try:
            depth_data = self._retry_api_call(
                self.smart_api.depth,
                exchange='NSE' if symbol == 'NIFTY 50' else 'NFO',
                symboltoken=token,
                tradingsymbol=symbol
            )
            
            if depth_data['status']:
                return depth_data['data']
            else:
                raise ValueError(f"Market depth error: {depth_data.get('message')}")
                
        except Exception as e:
            logger.error(f"Failed to get market depth: {e}")
            raise
    
    def place_order(self, order_params: Dict[str, Any]) -> Dict[str, Any]:
        """Place order through AngelOne."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to AngelOne")
        
        try:
            order_result = self._retry_api_call(
                self.smart_api.placeOrder,
                order_params
            )
            
            if order_result['status']:
                return {
                    'order_id': order_result['data'].get('orderid', ''),
                    'status': 'SUCCESS',
                    'message': 'Order placed successfully'
                }
            else:
                return {
                    'order_id': '',
                    'status': 'FAILED',
                    'message': order_result.get('message', 'Order failed')
                }
                
        except Exception as e:
            logger.error(f"Failed to place order: {e}")
            return {
                'order_id': '',
                'status': 'ERROR',
                'message': str(e)
            }
    
    def get_positions(self) -> List[Dict[str, Any]]:
        """Get current open positions."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to AngelOne")
        
        try:
            positions_data = self._retry_api_call(self.smart_api.position)
            
            if positions_data['status']:
                return positions_data['data']
            else:
                raise ValueError(f"Positions error: {positions_data.get('message')}")
                
        except Exception as e:
            logger.error(f"Failed to get positions: {e}")
            raise
    
    def get_order_book(self) -> List[Dict[str, Any]]:
        """Get order book (all orders for today)."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to AngelOne")
        
        try:
            order_book = self._retry_api_call(self.smart_api.orderBook)
            
            if order_book['status']:
                return order_book['data']
            else:
                raise ValueError(f"Order book error: {order_book.get('message')}")
                
        except Exception as e:
            logger.error(f"Failed to get order book: {e}")
            raise
    
    def subscribe_websocket(self, tokens: List[str], callback) -> bool:
        """Real WebSocket for live Nifty data"""
        try:
            from SmartApi.smartWebSocketV2 import SmartWebSocketV2
            import json
            import time as time_module
            
            self.ws = SmartWebSocketV2(
                self.auth_token,
                self.api_key,
                self.client_id,
                self.feed_token
            )
            
            def on_data(wsapp, message):
                """Process live tick data"""
                try:
                    data = {
                        'token': message.get('token'),
                        'ltp': float(message.get('last_traded_price', 0)) / 100,
                        'volume': message.get('volume_trade_for_the_day', 0),
                        'oi': message.get('open_interest', 0),
                        'timestamp': datetime.now()
                    }
                    callback(data)
                except Exception as e:
                    self.logger.error(f"WebSocket data error: {e}")
            
            def on_open(wsapp):
                print("[WS] Connected to Angel One")
                # Subscribe to Nifty spot + options
                subscribe_data = {
                    "action": 1,
                    "params": {
                        "mode": "FULL",
                        "tokenList": [
                            {"exchangeType": 1, "tokens": tokens}
                        ]
                    }
                }
                wsapp.send(json.dumps(subscribe_data))
            
            def on_error(wsapp, error):
                print(f"[WS] Error: {error}")
                self._ws_reconnect(tokens, callback)
            
            def on_close(wsapp, close_status, close_message):
                print("[WS] Disconnected - reconnecting...")
                time_module.sleep(5)
                self._ws_reconnect(tokens, callback)
            
            self.ws.on_open = on_open
            self.ws.on_message = on_data
            self.ws.on_error = on_error
            self.ws.on_close = on_close
            self.ws.connect()
            return True
            
        except Exception as e:
            self.logger.error(f"WebSocket failed: {e}")
            return False
    
    def _ws_reconnect(self, tokens: List[str], callback) -> None:
        """Auto-reconnect WebSocket"""
        try:
            self.login()
            self.subscribe_websocket(tokens, callback)
        except Exception as e:
            print(f"[WS] Reconnect failed: {e}")
