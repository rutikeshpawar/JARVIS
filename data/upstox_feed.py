"""
Upstox API v2 data feed for JARVIS Nifty 50 Options AI.

Backup data source with identical interface to AngelOne feed.
"""
from __future__ import annotations

import time
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import pandas as pd

try:
    import upstox_client
    from upstox_client import Upstox, SessionExpiryError
except ImportError:
    try:
        # Try alternative import
        import upstox_api
        from upstox_api import Upstox, SessionExpiryError
    except ImportError:
        try:
            # Try another alternative
            from upstox_python_sdk import Upstox, SessionExpiryError
        except ImportError:
            Upstox = None
            SessionExpiryError = None

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


class UpstoxFeed:
    """Upstox API v2 data feed implementation."""
    
    def __init__(self, config_data: Dict[str, Any]) -> None:
        if Upstox is None:
            raise ImportError("upstox-python-sdk not installed. Run: pip install upstox-python-sdk")
        
        self.config = config_data
        self.api_key = self.config.get('api_key', '')
        self.api_secret = self.config.get('api_secret', '')
        self.redirect_uri = self.config.get('redirect_uri', '')
        self.access_token = self.config.get('access_token', '')
        self.refresh_token = self.config.get('refresh_token', '')
        
        self.upstox: Optional[Upstox] = None
        self.last_login_time: Optional[datetime] = None
        
        self.rate_limit_delay = 1.0 / self.config.get('rate_limit_per_second', 3)
        self.timeout = self.config.get('timeout_seconds', 30)
        self.max_retries = self.config.get('max_retries', 3)
        
        # Instrument tokens cache
        self.instrument_cache: Dict[str, str] = {}
        
    def login(self) -> bool:
        """Login to Upstox API using OAuth2."""
        try:
            # Initialize Upstox client
            self.upstox = Upstox(
                api_key=self.api_key,
                api_secret=self.api_secret,
                redirect_uri=self.redirect_uri,
                access_token=self.access_token,
                refresh_token=self.refresh_token
            )
            
            # Test connection
            profile = self.upstox.get_profile()
            if profile:
                self.last_login_time = datetime.now()
                self._load_instruments()
                logger.info("Upstox login successful")
                return True
            else:
                logger.error("Upstox login failed: Invalid profile response")
                return False
                
        except Exception as e:
            logger.error(f"Upstox login error: {e}")
            return False
    
    def _load_instruments(self) -> None:
        """Load instrument master for token mapping."""
        try:
            # Get NIFTY instruments
            instruments = self.upstox.get_instruments(exchange='NSE')
            
            for instrument in instruments:
                symbol = instrument.get('trading_symbol', '')
                token = instrument.get('instrument_token', '')
                
                if 'NIFTY' in symbol and 'OPT' not in symbol:
                    self.instrument_cache[symbol] = token
            
            # Get F&O instruments
            fno_instruments = self.upstox.get_instruments(exchange='NFO')
            
            for instrument in fno_instruments:
                symbol = instrument.get('trading_symbol', '')
                token = instrument.get('instrument_token', '')
                
                if 'NIFTY' in symbol and 'OPT' in symbol:
                    self.instrument_cache[symbol] = token
            
            logger.info(f"Loaded {len(self.instrument_cache)} NIFTY instruments")
            
        except Exception as e:
            logger.error(f"Failed to load instruments: {e}")
    
    def _ensure_login(self) -> bool:
        """Ensure we have a valid login session."""
        if not self.upstox:
            return self.login()
        
        # Check if session is expired (Upstox tokens expire daily)
        if self.last_login_time:
            hours_since_login = (datetime.now() - self.last_login_time).total_seconds() / 3600
            if hours_since_login > 23:
                logger.info("Upstox session expired, re-logging in...")
                return self.login()
        
        return True
    
    def _retry_api_call(self, func, *args, **kwargs) -> Any:
        """Retry API call with exponential backoff."""
        for attempt in range(self.max_retries):
            try:
                time.sleep(self.rate_limit_delay)
                return func(*args, **kwargs)
            except SessionExpiryError:
                logger.info("Upstox session expired, re-logging in...")
                self.login()
                continue
            except Exception as e:
                if attempt == self.max_retries - 1:
                    raise
                wait_time = 2 ** attempt
                logger.warning(f"API call failed, retrying in {wait_time}s: {e}")
                time.sleep(wait_time)
    
    def get_nifty_spot(self) -> float:
        """Get current Nifty 50 spot price."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to Upstox")
        
        try:
            # Use LTP data for spot
            token = self.config.get('instruments', {}).get('nifty', {}).get('upstox_token', '')
            if not token:
                raise ValueError("NIFTY token not found in config")
            
            ltp_data = self._retry_api_call(
                self.upstox.get_ltp,
                instrument_token=token
            )
            
            if ltp_data:
                ltp = ltp_data.get('last_price', 0)
                logger.debug(f"Nifty spot: {ltp}")
                return float(ltp)
            else:
                raise ValueError("Empty LTP data response")
                
        except Exception as e:
            logger.error(f"Failed to get Nifty spot: {e}")
            raise
    
    def get_option_chain(self) -> Dict[str, Any]:
        """Get full option chain for current expiry."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to Upstox")
        
        try:
            # Get option chain for NIFTY
            option_chain = self._retry_api_call(
                self.upstox.get_option_chain,
                exchange='NFO',
                trading_symbol='NIFTY'
            )
            
            if option_chain:
                return self._normalize_option_chain(option_chain)
            else:
                raise ValueError("Empty option chain response")
                
        except Exception as e:
            logger.error(f"Failed to get option chain: {e}")
            raise
    
    def _normalize_option_chain(self, raw_data: Dict) -> Dict[str, Any]:
        """Normalize option chain data to standard format."""
        normalized = {
            'spot': raw_data.get('underlying_value', 0),
            'timestamp': datetime.now().isoformat(),
            'expiries': [],
            'strikes': {}
        }
        
        # Extract expiries
        expiries = raw_data.get('expiry_dates', [])
        normalized['expiries'] = expiries
        
        # Process current expiry data
        current_expiry = expiries[0] if expiries else ''
        options_data = raw_data.get('data', [])
        
        for item in options_data:
            strike = item.get('strike_price', 0)
            
            if strike not in normalized['strikes']:
                normalized['strikes'][strike] = {}
            
            option_type = 'CE' if 'CE' in item.get('trading_symbol', '') else 'PE'
            
            normalized['strikes'][strike][option_type] = {
                'symbol': item.get('trading_symbol', ''),
                'token': item.get('instrument_token', ''),
                'ltp': item.get('last_price', 0),
                'bid': item.get('bid_price', 0),
                'ask': item.get('ask_price', 0),
                'oi': item.get('open_interest', 0),
                'change_oi': item.get('change_in_open_interest', 0),
                'volume': item.get('volume_traded', 0),
                'iv': item.get('implied_volatility', 0),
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
            raise ConnectionError("Failed to login to Upstox")
        
        try:
            # Convert interval to Upstox format
            interval_map = {
                'ONE_MINUTE': '1minute',
                'FIVE_MINUTE': '5minute',
                'FIFTEEN_MINUTE': '15minute',
                'THIRTY_MINUTE': '30minute',
                'ONE_HOUR': '1hour',
                'ONE_DAY': '1day'
            }
            
            upstox_interval = interval_map.get(interval, interval)
            
            # Format dates
            from_str = from_date.strftime('%Y-%m-%d %H:%M')
            to_str = to_date.strftime('%Y-%m-%d %H:%M')
            
            candles_data = self._retry_api_call(
                self.upstox.get_historical_data,
                instrument_token=token,
                interval=upstox_interval,
                from_date=from_str,
                to_date=to_str
            )
            
            if candles_data:
                # Convert to DataFrame
                df = pd.DataFrame(candles_data)
                df['timestamp'] = pd.to_datetime(df['timestamp'])
                df.set_index('timestamp', inplace=True)
                
                # Rename columns to standard format
                column_map = {
                    'open': 'open',
                    'high': 'high', 
                    'low': 'low',
                    'close': 'close',
                    'volume': 'volume'
                }
                df = df.rename(columns=column_map)
                
                return df
            else:
                raise ValueError("Empty historical data response")
                
        except Exception as e:
            logger.error(f"Failed to get historical candles: {e}")
            raise
    
    def get_option_greeks(self, strike: int, option_type: str, expiry: str) -> Dict[str, float]:
        """Get option Greeks (if available from broker)."""
        # This would be implemented if Upstox provides Greeks API
        # For now, return empty dict to trigger calculation
        return {}
    
    def get_market_depth(self, symbol: str, token: str) -> Dict[str, Any]:
        """Get market depth (Level 2 data)."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to Upstox")
        
        try:
            depth_data = self._retry_api_call(
                self.upstox.get_market_depth,
                instrument_token=token
            )
            
            if depth_data:
                return depth_data
            else:
                raise ValueError("Empty market depth response")
                
        except Exception as e:
            logger.error(f"Failed to get market depth: {e}")
            raise
    
    def place_order(self, order_params: Dict[str, Any]) -> Dict[str, Any]:
        """Place order through Upstox."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to Upstox")
        
        try:
            order_result = self._retry_api_call(
                self.upstox.place_order,
                **order_params
            )
            
            if order_result:
                return {
                    'order_id': order_result.get('order_id', ''),
                    'status': 'SUCCESS',
                    'message': 'Order placed successfully'
                }
            else:
                return {
                    'order_id': '',
                    'status': 'FAILED',
                    'message': 'Order failed'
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
            raise ConnectionError("Failed to login to Upstox")
        
        try:
            positions_data = self._retry_api_call(self.upstox.get_positions)
            
            if positions_data:
                return positions_data
            else:
                raise ValueError("Empty positions response")
                
        except Exception as e:
            logger.error(f"Failed to get positions: {e}")
            raise
    
    def get_order_book(self) -> List[Dict[str, Any]]:
        """Get order book (all orders for today)."""
        if not self._ensure_login():
            raise ConnectionError("Failed to login to Upstox")
        
        try:
            order_book = self._retry_api_call(self.upstox.get_order_book)
            
            if order_book:
                return order_book
            else:
                raise ValueError("Empty order book response")
                
        except Exception as e:
            logger.error(f"Failed to get order book: {e}")
            raise
    
    def subscribe_websocket(self, tokens: List[str], callback) -> bool:
        """Subscribe to real-time websocket data."""
        # WebSocket implementation would go here
        # For now, return False to indicate not implemented
        logger.warning("WebSocket subscription not implemented in Upstox feed")
        return False
