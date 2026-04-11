"""
NSE data scraper for JARVIS Nifty 50 Options AI.

Free supplementary data source for OI, FII/DII, VIX, and option chains.
"""
from __future__ import annotations

import time
import requests
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import pandas as pd
from bs4 import BeautifulSoup

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


class NSEDataFetcher:
    """NSE website scraper for supplementary market data."""
    
    def __init__(self) -> None:
        self.config = config.data_config
        self.session = requests.Session()
        
        # Setup headers to mimic browser
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        
        self.cache = {}
        self.cache_timeout = 300  # 5 minutes
        
    def _make_request(self, url: str, max_retries: int = 3) -> Optional[Dict]:
        """Make HTTP request with retries and error handling."""
        for attempt in range(max_retries):
            try:
                response = self.session.get(url, timeout=30)
                response.raise_for_status()
                
                # Handle different response types
                if 'application/json' in response.headers.get('content-type', ''):
                    return response.json()
                else:
                    return {'html': response.text}
                    
            except requests.exceptions.RequestException as e:
                if attempt == max_retries - 1:
                    logger.error(f"Failed to fetch {url}: {e}")
                    return None
                
                wait_time = 2 ** attempt
                logger.warning(f"Request failed, retrying in {wait_time}s: {e}")
                time.sleep(wait_time)
        
        return None
    
    def get_option_chain_nse(self) -> Dict[str, Any]:
        """Scrape NSE option chain page."""
        cache_key = 'option_chain'
        current_time = time.time()
        
        # Check cache
        if cache_key in self.cache:
            cached_data, cached_time = self.cache[cache_key]
            if current_time - cached_time < self.cache_timeout:
                return cached_data
        
        url = self.config.get('option_chain_url', 
                            'https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY')
        
        try:
            data = self._make_request(url)
            if not data:
                return {}
            
            # Parse JSON response
            option_data = data.get('records', {}).get('data', [])
            underlying_value = data.get('records', {}).get('underlyingValue', 0)
            
            normalized = {
                'spot': underlying_value,
                'timestamp': datetime.now().isoformat(),
                'expiries': [],
                'strikes': {}
            }
            
            # Extract expiries
            expiry_dates = data.get('records', {}).get('expiryDates', [])
            normalized['expiries'] = expiry_dates
            
            # Process option data
            for item in option_data:
                strike = item.get('strikePrice', 0)
                
                if strike not in normalized['strikes']:
                    normalized['strikes'][strike] = {}
                
                # Process CE data
                if item.get('CE'):
                    ce_data = item['CE']
                    normalized['strikes'][strike]['CE'] = {
                        'symbol': ce_data.get('symbol', ''),
                        'ltp': ce_data.get('lastPrice', 0),
                        'bid': ce_data.get('bidprice', 0),
                        'ask': ce_data.get('askPrice', 0),
                        'oi': ce_data.get('openInterest', 0),
                        'change_oi': ce_data.get('changeinOpenInterest', 0),
                        'volume': ce_data.get('totalTradedVolume', 0),
                        'iv': ce_data.get('impliedVolatility', 0)
                    }
                
                # Process PE data
                if item.get('PE'):
                    pe_data = item['PE']
                    normalized['strikes'][strike]['PE'] = {
                        'symbol': pe_data.get('symbol', ''),
                        'ltp': pe_data.get('lastPrice', 0),
                        'bid': pe_data.get('bidprice', 0),
                        'ask': pe_data.get('askPrice', 0),
                        'oi': pe_data.get('openInterest', 0),
                        'change_oi': pe_data.get('changeinOpenInterest', 0),
                        'volume': pe_data.get('totalTradedVolume', 0),
                        'iv': pe_data.get('impliedVolatility', 0)
                    }
            
            # Cache the result
            self.cache[cache_key] = (normalized, current_time)
            return normalized
            
        except Exception as e:
            logger.error(f"Failed to parse option chain: {e}")
            return {}
    
    def get_fii_dii_data(self) -> Dict[str, Any]:
        """Get FII/DII buy/sell data."""
        cache_key = 'fii_dii'
        current_time = time.time()
        
        # Check cache (FII/DII updates daily, so longer cache)
        if cache_key in self.cache:
            cached_data, cached_time = self.cache[cache_key]
            if current_time - cached_time < 3600:  # 1 hour cache
                return cached_data
        
        url = self.config.get('fii_dii_url',
                            'https://www.nseindia.com/api/fiidiiActivity')
        
        try:
            data = self._make_request(url)
            if not data:
                return {}
            
            # Parse FII/DII data
            fii_data = data.get('0', {})  # Current day data
            dii_data = data.get('1', {})  # Previous day data
            
            result = {
                'date': fii_data.get('date', datetime.now().strftime('%d-%b-%Y')),
                'fii': {
                    'buy': fii_data.get('fiiBuy', 0),
                    'sell': fii_data.get('fiiSell', 0),
                    'net': fii_data.get('netFii', 0)
                },
                'dii': {
                    'buy': fii_data.get('diiBuy', 0),
                    'sell': fii_data.get('diiSell', 0),
                    'net': fii_data.get('netDii', 0)
                },
                'timestamp': datetime.now().isoformat()
            }
            
            # Cache the result
            self.cache[cache_key] = (result, current_time)
            return result
            
        except Exception as e:
            logger.error(f"Failed to parse FII/DII data: {e}")
            return {}
    
    def get_india_vix(self) -> Dict[str, Any]:
        """Get current India VIX value."""
        cache_key = 'vix'
        current_time = time.time()
        
        # Check cache
        if cache_key in self.cache:
            cached_data, cached_time = self.cache[cache_key]
            if current_time - cached_time < self.cache_timeout:
                return cached_data
        
        url = 'https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY'
        
        try:
            data = self._make_request(url)
            if not data:
                return {}
            
            # Extract VIX from option chain response
            records = data.get('records', {})
            vix_data = records.get('vixData', [])
            
            if vix_data:
                current_vix = vix_data[0].get('vix', 0)
                
                result = {
                    'value': current_vix,
                    'change': vix_data[0].get('change', 0),
                    'change_pct': vix_data[0].get('changePercentage', 0),
                    'timestamp': datetime.now().isoformat()
                }
                
                # Cache the result
                self.cache[cache_key] = (result, current_time)
                return result
            
            return {}
            
        except Exception as e:
            logger.error(f"Failed to parse VIX data: {e}")
            return {}
    
    def get_nse_holidays(self) -> List[str]:
        """Get trading holiday calendar."""
        cache_key = 'holidays'
        current_time = time.time()
        
        # Check cache (holidays change rarely)
        if cache_key in self.cache:
            cached_data, cached_time = self.cache[cache_key]
            if current_time - cached_time < 86400 * 30:  # 30 days cache
                return cached_data
        
        # This would typically fetch from NSE holiday API
        # For now, return common holidays
        common_holidays = [
            '26-Jan', '15-Aug', '02-Oct', '25-Dec'
        ]
        
        # Cache the result
        self.cache[cache_key] = (common_holidays, current_time)
        return common_holidays
    
    def get_bhavcopy_fo(self, date: datetime) -> pd.DataFrame:
        """Download F&O bhavcopy CSV from NSE archives."""
        try:
            # Format date for URL
            date_str = date.strftime('%d%b%Y').upper()
            
            # Construct URL
            url = f"https://nsearchives.nseindia.com/content/historical/DERIVATIVES/{date.strftime('%Y')}/{date.strftime('%b').upper()}/fo{date_str}bhav.csv.zip"
            
            # Download and extract
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            # For now, return empty DataFrame as zip extraction needs more handling
            logger.warning("Bhavcopy download not fully implemented")
            return pd.DataFrame()
            
        except Exception as e:
            logger.error(f"Failed to download bhavcopy: {e}")
            return pd.DataFrame()
    
    def compute_max_pain(self, option_chain: Dict[str, Any]) -> float:
        """Calculate max pain strike from OI data."""
        try:
            strikes_data = option_chain.get('strikes', {})
            if not strikes_data:
                return 0.0
            
            pain_values = {}
            spot = option_chain.get('spot', 0)
            
            for strike in strikes_data:
                ce_data = strikes_data[strike].get('CE', {})
                pe_data = strikes_data[strike].get('PE', {})
                
                ce_oi = ce_data.get('oi', 0)
                pe_oi = pe_data.get('oi', 0)
                ce_ltp = ce_data.get('ltp', 0)
                pe_ltp = pe_data.get('ltp', 0)
                
                # Calculate pain for this strike
                total_pain = 0
                
                # CE writers lose if spot > strike
                if spot > strike:
                    ce_loss = (spot - strike) * ce_oi
                    total_pain += ce_loss
                
                # PE writers lose if spot < strike
                if spot < strike:
                    pe_loss = (strike - spot) * pe_oi
                    total_pain += pe_loss
                
                pain_values[strike] = total_pain
            
            # Find strike with minimum pain
            if pain_values:
                max_pain_strike = min(pain_values, key=pain_values.get)
                return float(max_pain_strike)
            
            return 0.0
            
        except Exception as e:
            logger.error(f"Failed to calculate max pain: {e}")
            return 0.0
    
    def compute_pcr(self, option_chain: Dict[str, Any]) -> float:
        """Calculate Put-Call Ratio = total_PE_OI / total_CE_OI."""
        try:
            strikes_data = option_chain.get('strikes', {})
            if not strikes_data:
                return 1.0
            
            total_ce_oi = 0
            total_pe_oi = 0
            
            for strike in strikes_data:
                ce_data = strikes_data[strike].get('CE', {})
                pe_data = strikes_data[strike].get('PE', {})
                
                total_ce_oi += ce_data.get('oi', 0)
                total_pe_oi += pe_data.get('oi', 0)
            
            if total_ce_oi == 0:
                return float('inf') if total_pe_oi > 0 else 1.0
            
            return total_pe_oi / total_ce_oi
            
        except Exception as e:
            logger.error(f"Failed to calculate PCR: {e}")
            return 1.0
