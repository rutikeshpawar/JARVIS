"""
Unified data manager for JARVIS Nifty 50 Options AI.

Single interface for all market data with automatic failover between sources.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import pandas as pd

from utils.logger import get_logger
from utils.config_loader import config
from data.angelone_feed import AngelOneFeed
from data.upstox_feed import UpstoxFeed
from data.nse_scraper import NSEDataFetcher
from data.global_feed import GlobalFeed
from data.news_sentiment import NewsSentiment

logger = get_logger(__name__)


class DataManager:
    """Unified data manager with failover capabilities."""
    
    def __init__(self) -> None:
        self.config = config
        
        # Initialize data sources
        self._init_primary_feeds()
        self._init_supplementary_feeds()
        
        # Cache for performance
        self.cache = {}
        self.cache_timeout = 60  # 1 minute for real-time data
        
    def _init_primary_feeds(self) -> None:
        """Initialize primary broker feeds."""
        broker_config = self.config.get('broker_config', {})
        instruments = broker_config.get('instruments', {})
        
        # Initialize AngelOne (primary)
        try:
            angelone_config = {
                'api_key': broker_config.get('angelone', {}).get('api_key', ''),
                'client_id': broker_config.get('angelone', {}).get('client_id', ''),
                'password': broker_config.get('angelone', {}).get('password', ''),
                'totp_secret': broker_config.get('angelone', {}).get('totp_secret', ''),
                'rate_limit_per_second': broker_config.get('angelone', {}).get('rate_limit_per_second', 3),
                'timeout_seconds': broker_config.get('angelone', {}).get('timeout_seconds', 30),
                'max_retries': broker_config.get('angelone', {}).get('max_retries', 3)
            }
            self.angelone_feed = AngelOneFeed(angelone_config)
            logger.info("AngelOne feed initialized")
        except Exception as e:
            logger.error(f"Failed to initialize AngelOne feed: {e}")
            self.angelone_feed = None
        
        # Initialize Upstox (backup)
        try:
            upstox_config = {
                'api_key': broker_config.get('upstox', {}).get('api_key', ''),
                'api_secret': broker_config.get('upstox', {}).get('api_secret', ''),
                'redirect_uri': broker_config.get('upstox', {}).get('redirect_uri', ''),
                'access_token': broker_config.get('upstox', {}).get('access_token', ''),
                'refresh_token': broker_config.get('upstox', {}).get('refresh_token', ''),
                'rate_limit_per_second': broker_config.get('upstox', {}).get('rate_limit_per_second', 3),
                'timeout_seconds': broker_config.get('upstox', {}).get('timeout_seconds', 30),
                'max_retries': broker_config.get('upstox', {}).get('max_retries', 3),
                'instruments': instruments
            }
            self.upstox_feed = UpstoxFeed(upstox_config)
            logger.info("Upstox feed initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Upstox feed: {e}")
            self.upstox_feed = None
    
    def _init_supplementary_feeds(self) -> None:
        """Initialize supplementary data feeds."""
        try:
            self.nse_fetcher = NSEDataFetcher()
            logger.info("NSE scraper initialized")
        except Exception as e:
            logger.error(f"Failed to initialize NSE scraper: {e}")
            self.nse_fetcher = None
        
        try:
            self.global_feed = GlobalFeed()
            logger.info("Global feed initialized")
        except Exception as e:
            logger.error(f"Failed to initialize global feed: {e}")
            self.global_feed = None
        
        try:
            self.news_sentiment = NewsSentiment()
            logger.info("News sentiment engine initialized")
        except Exception as e:
            logger.error(f"Failed to initialize news sentiment: {e}")
            self.news_sentiment = None
    
    def get_nifty_spot(self) -> float:
        """Get current Nifty 50 spot price with failover."""
        cache_key = 'nifty_spot'
        current_time = datetime.now()
        
        # Check cache
        if cache_key in self.cache:
            cached_value, cached_time = self.cache[cache_key]
            if (current_time - cached_time).total_seconds() < self.cache_timeout:
                return cached_value
        
        # Try primary feed first
        if self.angelone_feed:
            try:
                spot = self.angelone_feed.get_nifty_spot()
                self.cache[cache_key] = (spot, current_time)
                logger.debug(f"Nifty spot from AngelOne: {spot}")
                return spot
            except Exception as e:
                logger.warning(f"AngelOne spot failed: {e}")
        
        # Try backup feed
        if self.upstox_feed:
            try:
                spot = self.upstox_feed.get_nifty_spot()
                self.cache[cache_key] = (spot, current_time)
                logger.debug(f"Nifty spot from Upstox: {spot}")
                return spot
            except Exception as e:
                logger.warning(f"Upstox spot failed: {e}")
        
        raise ConnectionError("All data sources failed for Nifty spot")
    
    def get_option_chain(self) -> Dict[str, Any]:
        """Get normalized option chain with failover."""
        cache_key = 'option_chain'
        current_time = datetime.now()
        
        # Check cache
        if cache_key in self.cache:
            cached_value, cached_time = self.cache[cache_key]
            if (current_time - cached_time).total_seconds() < self.cache_timeout:
                return cached_value
        
        # Try primary feed first
        if self.angelone_feed:
            try:
                chain = self.angelone_feed.get_option_chain()
                self.cache[cache_key] = (chain, current_time)
                logger.debug("Option chain from AngelOne")
                return chain
            except Exception as e:
                logger.warning(f"AngelOne option chain failed: {e}")
        
        # Try backup feed
        if self.upstox_feed:
            try:
                chain = self.upstox_feed.get_option_chain()
                self.cache[cache_key] = (chain, current_time)
                logger.debug("Option chain from Upstox")
                return chain
            except Exception as e:
                logger.warning(f"Upstox option chain failed: {e}")
        
        # Try NSE as last resort
        if self.nse_fetcher:
            try:
                chain = self.nse_fetcher.get_option_chain_nse()
                self.cache[cache_key] = (chain, current_time)
                logger.debug("Option chain from NSE")
                return chain
            except Exception as e:
                logger.warning(f"NSE option chain failed: {e}")
        
        raise ConnectionError("All data sources failed for option chain")
    
    def get_candles(self, interval: str = "5minute", lookback: int = 100) -> pd.DataFrame:
        """Get OHLCV candles with all indicators."""
        cache_key = f'candles_{interval}_{lookback}'
        current_time = datetime.now()
        
        # Check cache
        if cache_key in self.cache:
            cached_value, cached_time = self.cache[cache_key]
            if (current_time - cached_time).total_seconds() < self.cache_timeout:
                return cached_value
        
        # Get historical data from primary feed
        if self.angelone_feed:
            try:
                # Calculate date range
                end_date = datetime.now()
                start_date = end_date - timedelta(days=lookback // 75)  # Approximate
                
                # Get Nifty spot data
                nifty_token = "99926000"  # Default Nifty token
                df = self.angelone_feed.get_historical_candles(
                    "NIFTY 50", nifty_token, interval, start_date, end_date
                )
                
                # Calculate indicators
                df = self._calculate_indicators(df)
                
                self.cache[cache_key] = (df, current_time)
                logger.debug(f"Candles from AngelOne: {len(df)} rows")
                return df
                
            except Exception as e:
                logger.warning(f"AngelOne candles failed: {e}")
        
        # Try backup feed
        if self.upstox_feed:
            try:
                # Similar implementation for Upstox
                end_date = datetime.now()
                start_date = end_date - timedelta(days=lookback // 75)
                
                nifty_token = self.config.get('broker_config', {}).get('instruments', {}).get('nifty', {}).get('upstox_token', '')
                df = self.upstox_feed.get_historical_candles(
                    "NIFTY 50", nifty_token, interval, start_date, end_date
                )
                
                df = self._calculate_indicators(df)
                
                self.cache[cache_key] = (df, current_time)
                logger.debug(f"Candles from Upstox: {len(df)} rows")
                return df
                
            except Exception as e:
                logger.warning(f"Upstox candles failed: {e}")
        
        raise ConnectionError("All data sources failed for candles")
    
    def _calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """Calculate all technical indicators."""
        try:
            # Import indicators (will be implemented later)
            from indicators.technical import calculate_all_indicators
            
            return calculate_all_indicators(df, self.config)
            
        except ImportError:
            logger.warning("Indicators module not available, returning raw data")
            return df
        except Exception as e:
            logger.error(f"Failed to calculate indicators: {e}")
            return df
    
    def get_pcr(self) -> float:
        """Get Put-Call Ratio."""
        cache_key = 'pcr'
        current_time = datetime.now()
        
        if cache_key in self.cache:
            cached_value, cached_time = self.cache[cache_key]
            if (current_time - cached_time).total_seconds() < self.cache_timeout:
                return cached_value
        
        try:
            option_chain = self.get_option_chain()
            pcr = self.nse_fetcher.compute_pcr(option_chain) if self.nse_fetcher else 1.0
            
            self.cache[cache_key] = (pcr, current_time)
            return pcr
            
        except Exception as e:
            logger.error(f"Failed to get PCR: {e}")
            return 1.0
    
    def get_max_pain(self) -> float:
        """Get max pain strike."""
        cache_key = 'max_pain'
        current_time = datetime.now()
        
        if cache_key in self.cache:
            cached_value, cached_time = self.cache[cache_key]
            if (current_time - cached_time).total_seconds() < self.cache_timeout * 5:  # 5 min cache
                return cached_value
        
        try:
            option_chain = self.get_option_chain()
            max_pain = self.nse_fetcher.compute_max_pain(option_chain) if self.nse_fetcher else 0.0
            
            self.cache[cache_key] = (max_pain, current_time)
            return max_pain
            
        except Exception as e:
            logger.error(f"Failed to get max pain: {e}")
            return 0.0
    
    def get_india_vix(self) -> float:
        """Get India VIX value."""
        cache_key = 'vix'
        current_time = datetime.now()
        
        if cache_key in self.cache:
            cached_value, cached_time = self.cache[cache_key]
            if (current_time - cached_time).total_seconds() < self.cache_timeout * 5:  # 5 min cache
                return cached_value
        
        try:
            if self.nse_fetcher:
                vix_data = self.nse_fetcher.get_india_vix()
                vix = vix_data.get('value', 15.0)
                
                self.cache[cache_key] = (vix, current_time)
                return vix
            
            return 15.0  # Default
            
        except Exception as e:
            logger.error(f"Failed to get VIX: {e}")
            return 15.0
    
    def get_fii_dii(self) -> Dict[str, Any]:
        """Get FII/DII data."""
        cache_key = 'fii_dii'
        current_time = datetime.now()
        
        if cache_key in self.cache:
            cached_value, cached_time = self.cache[cache_key]
            if (current_time - cached_time).total_seconds() < 3600:  # 1 hour cache
                return cached_value
        
        try:
            if self.nse_fetcher:
                fii_dii = self.nse_fetcher.get_fii_dii_data()
                self.cache[cache_key] = (fii_dii, current_time)
                return fii_dii
            
            return {}
            
        except Exception as e:
            logger.error(f"Failed to get FII/DII: {e}")
            return {}
    
    def get_global_signals(self) -> Dict[str, Any]:
        """Get global correlation signals."""
        try:
            if self.global_feed:
                return self.global_feed.get_pre_market_signals()
            return {}
            
        except Exception as e:
            logger.error(f"Failed to get global signals: {e}")
            return {}
    
    def get_sentiment(self) -> Dict[str, Any]:
        """Get news sentiment data."""
        try:
            if self.news_sentiment:
                return self.news_sentiment.get_sentiment_score()
            return {}
            
        except Exception as e:
            logger.error(f"Failed to get sentiment: {e}")
            return {}
    
    def get_cpr_levels(self) -> Dict[str, Any]:
        """Get CPR levels."""
        try:
            # This will be implemented in indicators module
            from indicators.cpr import calculate_cpr
            
            # Get previous day data
            df = self.get_candles('ONE_DAY', 5)
            if len(df) >= 2:
                prev_high = df.iloc[-2]['high']
                prev_low = df.iloc[-2]['low']
                prev_close = df.iloc[-2]['close']
                
                return calculate_cpr(prev_high, prev_low, prev_close)
            
            return {}
            
        except Exception as e:
            logger.error(f"Failed to get CPR levels: {e}")
            return {}
    
    def get_iv_vs_rv_spread(self) -> float:
        """Get IV vs RV spread."""
        try:
            # This will be implemented in indicators module
            from indicators.iv_analysis import calculate_iv_vs_rv_spread
            
            # Get option chain for IV
            option_chain = self.get_option_chain()
            
            # Get historical data for RV
            df = self.get_candles('ONE_DAY', 30)
            
            return calculate_iv_vs_rv_spread(option_chain, df)
            
        except Exception as e:
            logger.error(f"Failed to get IV vs RV spread: {e}")
            return 0.0
    
    def load_historical(self, start_date: datetime, end_date: datetime) -> Dict[str, Any]:
        """Load all historical data for backtesting."""
        try:
            # Load from nifty_data folder
            import os
            base_path = os.path.join(os.path.dirname(__file__), 'nifty_data')
            
            historical_data = {
                'candles': self._load_candles_from_files(start_date, end_date, base_path),
                'option_chains': self._load_option_chains_from_files(start_date, end_date, base_path),
                'vix_data': self._load_vix_from_files(start_date, end_date, base_path),
                'fii_dii_data': {},  # Would need to load from stored data
                'global_signals': {},  # Would need to load from stored data
            }
            
            logger.info(f"Loaded historical data from {start_date} to {end_date}")
            return historical_data
            
        except Exception as e:
            logger.error(f"Failed to load historical data: {e}")
            return {}
    
    def _load_candles_from_files(self, start_date: datetime, end_date: datetime, base_path: str) -> pd.DataFrame:
        """Load candle data from nifty_data folder."""
        try:
            import pandas as pd
            import os
            from datetime import timedelta
            
            candles = []
            current_date = start_date
            
            while current_date <= end_date:
                year = current_date.year
                month = current_date.month
                
                # Try to load from nifty_spot folder
                spot_path = os.path.join(base_path, 'nifty_spot', str(year), f"{month}")
                if os.path.exists(spot_path):
                    for file in os.listdir(spot_path):
                        if file.endswith('.csv'):
                            df = pd.read_csv(os.path.join(spot_path, file))
                            candles.extend(df.to_dict('records'))
                
                current_date += timedelta(days=1)
            
            if candles:
                return pd.DataFrame(candles)
            else:
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Failed to load candles from files: {e}")
            return pd.DataFrame()
    
    def _load_option_chains_from_files(self, start_date: datetime, end_date: datetime, base_path: str) -> Dict[str, Any]:
        """Load option chain data from nifty_data folder."""
        try:
            import pandas as pd
            import os
            from datetime import timedelta
            
            option_chains = {}
            current_date = start_date
            
            while current_date <= end_date:
                year = current_date.year
                month = current_date.month
                
                # Try to load from nifty_options folder
                options_path = os.path.join(base_path, 'nifty_options', str(year), f"{month}")
                if os.path.exists(options_path):
                    for file in os.listdir(options_path):
                        if file.endswith('.csv'):
                            df = pd.read_csv(os.path.join(options_path, file))
                            date_key = current_date.strftime('%Y-%m-%d')
                            option_chains[date_key] = df.to_dict('records')
                
                current_date += timedelta(days=1)
            
            return option_chains
                
        except Exception as e:
            logger.error(f"Failed to load option chains from files: {e}")
            return {}
    
    def _load_vix_from_files(self, start_date: datetime, end_date: datetime, base_path: str) -> Dict[str, Any]:
        """Load VIX data from files."""
        try:
            # For now, return default VIX values
            vix_data = {}
            current_date = start_date
            
            while current_date <= end_date:
                date_key = current_date.strftime('%Y-%m-%d')
                vix_data[date_key] = {'value': 15.0}  # Default VIX
                current_date += timedelta(days=1)
            
            return vix_data
                
        except Exception as e:
            logger.error(f"Failed to load VIX from files: {e}")
            return {}
    
    def get_data_health(self) -> Dict[str, Any]:
        """Get health status of all data sources."""
        health = {
            'angelone': False,
            'upstox': False,
            'nse': False,
            'global_feed': False,
            'news_sentiment': False,
            'overall_health': 'unknown'
        }
        
        # Test each data source
        try:
            if self.angelone_feed:
                self.angelone_feed.get_nifty_spot()
                health['angelone'] = True
        except:
            pass
        
        try:
            if self.upstox_feed:
                self.upstox_feed.get_nifty_spot()
                health['upstox'] = True
        except:
            pass
        
        try:
            if self.nse_fetcher:
                self.nse_fetcher.get_india_vix()
                health['nse'] = True
        except:
            pass
        
        try:
            if self.global_feed:
                self.global_feed.get_pre_market_signals()
                health['global_feed'] = True
        except:
            pass
        
        try:
            if self.news_sentiment:
                self.news_sentiment.get_sentiment_score()
                health['news_sentiment'] = True
        except:
            pass
        
        # Calculate overall health
        healthy_sources = sum(health.values())
        total_sources = len(health) - 1  # Exclude overall_health
        
        if healthy_sources >= total_sources * 0.8:
            health['overall_health'] = 'excellent'
        elif healthy_sources >= total_sources * 0.6:
            health['overall_health'] = 'good'
        elif healthy_sources >= total_sources * 0.4:
            health['overall_health'] = 'fair'
        else:
            health['overall_health'] = 'poor'
        
        return health
