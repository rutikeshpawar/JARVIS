"""DataManager for JARVIS Nifty 50 Options AI.

Unified interface for market data from multiple sources.
"""
from __future__ import annotations

import os
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from pathlib import Path

from utils.logger import get_logger
from utils.config_loader import config
from data.angelone_feed import AngelOneFeed

logger = get_logger(__name__)


class DataManager:
    """Unified data manager for market data from multiple sources."""
    
    def __init__(self, config_obj: Optional[Dict[str, Any]] = None) -> None:
        """Initialize DataManager with configuration."""
        self.config = config_obj or config
        self.cache = {}
        self.cache_ttl = {}
        
        # Initialize data sources
        self.angelone_feed = None
        self.upstox_feed = None
        self.nse_fetcher = None
        self.global_feed = None
        self.news_sentiment = None
        
        # Load configuration and initialize feeds
        self._init_primary_feeds()
        self._init_supplementary_feeds()
        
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
                'totp_secret': (broker_config.get('angelone', {}).get('totp_secret', '') or os.getenv('ANGEL_TOTP_SECRET', '')).strip(),
                'rate_limit_per_second': broker_config.get('angelone', {}).get('rate_limit_per_second', 3),
                'timeout_seconds': broker_config.get('angelone', {}).get('timeout_seconds', 30),
                'max_retries': broker_config.get('angelone', {}).get('max_retries', 3)
            }
            self.angelone_feed = AngelOneFeed(angelone_config)
            logger.info("AngelOne feed initialized")
        except Exception as e:
            logger.error(f"Failed to initialize AngelOne feed: {e}")
            self.angelone_feed = None
        
        # Initialize Upstox (backup) - temporarily disabled due to API structure changes
        logger.info("Upstox feed temporarily disabled - using AngelOne as primary")
        self.upstox_feed = None
        
    def _init_supplementary_feeds(self) -> None:
        """Initialize supplementary data feeds."""
        # Initialize NSE fetcher
        try:
            from data.nse_feed import NSEFeed
            self.nse_fetcher = NSEFeed(self.config)
            logger.info("NSE feed initialized")
        except Exception as e:
            logger.error(f"Failed to initialize NSE feed: {e}")
            self.nse_fetcher = None
        
        # Initialize global feed
        try:
            from data.global_feed import GlobalFeed
            self.global_feed = GlobalFeed(self.config)
            logger.info("Global feed initialized")
        except Exception as e:
            logger.error(f"Failed to initialize Global feed: {e}")
            self.global_feed = None
        
        # Initialize news sentiment
        try:
            from data.news_sentiment import NewsSentiment
            self.news_sentiment = NewsSentiment(self.config)
            logger.info("News sentiment initialized")
        except Exception as e:
            logger.error(f"Failed to initialize News sentiment: {e}")
            self.news_sentiment = None
