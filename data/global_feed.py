"""
Global correlation feed for JARVIS Nifty 50 Options AI.

Fetches pre-market global data (SGX, Dow, USD/INR, Crude) for correlation analysis.
"""
from __future__ import annotations

import time
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
import pandas as pd

try:
    import yfinance as yf
except ImportError:
    yf = None

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


class GlobalFeed:
    """Global market data feed for correlation analysis."""
    
    def __init__(self, config: Dict[str, Any] = None) -> None:
        if yf is None:
            raise ImportError("yfinance not installed. Run: pip install yfinance")
        
        self.config = config or {}
        self.cache = {}
        self.cache_timeout = 900  # 15 minutes
        
        # Global tickers from config
        self.tickers = self.config.get('global_tickers', {})
        
    def get_pre_market_signals(self) -> Dict[str, Any]:
        """Fetch pre-market global signals."""
        cache_key = 'pre_market'
        current_time = time.time()
        
        # Check cache
        if cache_key in self.cache:
            cached_data, cached_time = self.cache[cache_key]
            if current_time - cached_time < self.cache_timeout:
                return cached_data
        
        try:
            # Fetch data for all global tickers
            tickers = [
                self.tickers.get('sgx_symbol', '^NSEI'),
                self.tickers.get('dow_futures', 'YM=F'),
                self.tickers.get('usd_inr', 'USDINR=X'),
                self.tickers.get('crude_oil', 'CL=F')
            ]
            
            # Get last 2 days of data to calculate change
            end_date = datetime.now()
            start_date = end_date - timedelta(days=2)
            
            data = yf.download(
                tickers,
                start=start_date,
                end=end_date,
                interval='1h',
                progress=False
            )
            
            if data.empty:
                logger.warning("No global data received")
                return {}
            
            # Calculate changes
            signals = self._calculate_signals(data)
            
            # Cache the result
            self.cache[cache_key] = (signals, current_time)
            return signals
            
        except Exception as e:
            logger.error(f"Failed to fetch global signals: {e}")
            return {}
    
    def _calculate_signals(self, data: pd.DataFrame) -> Dict[str, Any]:
        """Calculate global signals from price data."""
        try:
            # Get latest and previous close prices
            latest_data = data.iloc[-1]
            previous_data = data.iloc[-2] if len(data) > 1 else data.iloc[-1]
            
            # Calculate percentage changes
            signals = {}
            
            # SGX Nifty
            sgx_ticker = self.tickers.get('sgx_symbol', '^NSEI')
            if ('Close', sgx_ticker) in data.columns:
                sgx_latest = latest_data[('Close', sgx_ticker)]
                sgx_previous = previous_data[('Close', sgx_ticker)]
                sgx_change_pct = ((sgx_latest - sgx_previous) / sgx_previous) * 100
                
                signals['sgx_latest'] = float(sgx_latest)
                signals['sgx_change_pct'] = float(sgx_change_pct)
                signals['sgx_direction'] = 'bullish' if sgx_change_pct > 0.5 else 'bearish' if sgx_change_pct < -0.5 else 'neutral'
            
            # Dow Futures
            dow_ticker = self.tickers.get('dow_futures', 'YM=F')
            if ('Close', dow_ticker) in data.columns:
                dow_latest = latest_data[('Close', dow_ticker)]
                dow_previous = previous_data[('Close', dow_ticker)]
                dow_change_pct = ((dow_latest - dow_previous) / dow_previous) * 100
                
                signals['dow_latest'] = float(dow_latest)
                signals['dow_change_pct'] = float(dow_change_pct)
                signals['dow_direction'] = 'bullish' if dow_change_pct > 0.3 else 'bearish' if dow_change_pct < -0.3 else 'neutral'
            
            # USD/INR
            usd_inr_ticker = self.tickers.get('usd_inr', 'USDINR=X')
            if ('Close', usd_inr_ticker) in data.columns:
                usd_inr_latest = latest_data[('Close', usd_inr_ticker)]
                usd_inr_previous = previous_data[('Close', usd_inr_ticker)]
                usd_inr_change_pct = ((usd_inr_latest - usd_inr_previous) / usd_inr_previous) * 100
                
                signals['usd_inr_latest'] = float(usd_inr_latest)
                signals['usd_inr_change_pct'] = float(usd_inr_change_pct)
                # For INR, higher USDINR = weaker rupee = bearish for Indian markets
                signals['usd_inr_direction'] = 'bearish' if usd_inr_change_pct > 0.2 else 'bullish' if usd_inr_change_pct < -0.2 else 'neutral'
            
            # Crude Oil
            crude_ticker = self.tickers.get('crude_oil', 'CL=F')
            if ('Close', crude_ticker) in data.columns:
                crude_latest = latest_data[('Close', crude_ticker)]
                crude_previous = previous_data[('Close', crude_ticker)]
                crude_change_pct = ((crude_latest - crude_previous) / crude_previous) * 100
                
                signals['crude_latest'] = float(crude_latest)
                signals['crude_change_pct'] = float(crude_change_pct)
                # Higher crude = inflationary pressure = bearish
                signals['crude_direction'] = 'bearish' if crude_change_pct > 1.0 else 'bullish' if crude_change_pct < -1.0 else 'neutral'
            
            # Calculate overall bias
            signals = self._calculate_global_bias(signals)
            
            signals['timestamp'] = datetime.now().isoformat()
            
            return signals
            
        except Exception as e:
            logger.error(f"Failed to calculate global signals: {e}")
            return {}
    
    def _calculate_global_bias(self, signals: Dict[str, Any]) -> Dict[str, Any]:
        """Calculate overall global bias and alignment count."""
        try:
            # Count bullish and bearish signals
            bullish_count = 0
            bearish_count = 0
            neutral_count = 0
            
            directions = [
                signals.get('sgx_direction', 'neutral'),
                signals.get('dow_direction', 'neutral'),
                signals.get('usd_inr_direction', 'neutral'),
                signals.get('crude_direction', 'neutral')
            ]
            
            for direction in directions:
                if direction == 'bullish':
                    bullish_count += 1
                elif direction == 'bearish':
                    bearish_count += 1
                else:
                    neutral_count += 1
            
            # Determine overall bias
            if bullish_count >= 3:
                global_bias = 'bullish'
            elif bearish_count >= 3:
                global_bias = 'bearish'
            elif bullish_count > bearish_count:
                global_bias = 'mildly_bullish'
            elif bearish_count > bullish_count:
                global_bias = 'mildly_bearish'
            else:
                global_bias = 'neutral'
            
            # Calculate alignment count (how many agree)
            alignment_count = max(bullish_count, bearish_count)
            
            signals['global_bias'] = global_bias
            signals['alignment_count'] = alignment_count
            signals['bullish_count'] = bullish_count
            signals['bearish_count'] = bearish_count
            signals['neutral_count'] = neutral_count
            
            return signals
            
        except Exception as e:
            logger.error(f"Failed to calculate global bias: {e}")
            return signals
    
    def get_global_correlation_score(self) -> int:
        """Returns 0-10 score for confidence scorer."""
        try:
            signals = self.get_pre_market_signals()
            
            alignment_count = signals.get('alignment_count', 0)
            global_bias = signals.get('global_bias', 'neutral')
            
            # Scoring logic
            if alignment_count >= 3:
                if global_bias in ['bullish', 'bearish']:
                    return 10  # Strong alignment
                else:
                    return 7   # Mixed bias
            elif alignment_count == 2:
                return 5   # Moderate alignment
            else:
                return 0   # No alignment
                
        except Exception as e:
            logger.error(f"Failed to calculate correlation score: {e}")
            return 0
    
    def get_risk_signals(self) -> Dict[str, Any]:
        """Get risk-related global signals."""
        try:
            signals = self.get_pre_market_signals()
            
            risk_signals = {
                'high_volatility_risk': False,
                'currency_risk': False,
                'commodity_risk': False,
                'overall_risk_level': 'low'
            }
            
            # Check for high volatility in global markets
            sgx_change = abs(signals.get('sgx_change_pct', 0))
            dow_change = abs(signals.get('dow_change_pct', 0))
            
            if sgx_change > 2.0 or dow_change > 2.0:
                risk_signals['high_volatility_risk'] = True
            
            # Check for currency risk (significant INR movement)
            usd_inr_change = abs(signals.get('usd_inr_change_pct', 0))
            if usd_inr_change > 0.5:
                risk_signals['currency_risk'] = True
            
            # Check for commodity risk (crude oil spike)
            crude_change = abs(signals.get('crude_change_pct', 0))
            if crude_change > 3.0:
                risk_signals['commodity_risk'] = True
            
            # Calculate overall risk level
            risk_count = sum([
                risk_signals['high_volatility_risk'],
                risk_signals['currency_risk'],
                risk_signals['commodity_risk']
            ])
            
            if risk_count >= 2:
                risk_signals['overall_risk_level'] = 'high'
            elif risk_count == 1:
                risk_signals['overall_risk_level'] = 'medium'
            else:
                risk_signals['overall_risk_level'] = 'low'
            
            return risk_signals
            
        except Exception as e:
            logger.error(f"Failed to get risk signals: {e}")
            return {'overall_risk_level': 'unknown'}
    
    def get_emerging_market_signals(self) -> Dict[str, Any]:
        """Get emerging market specific signals."""
        try:
            # This could include other Asian markets
            # For now, return basic implementation
            signals = self.get_pre_market_signals()
            
            em_signals = {
                'asian_bias': signals.get('global_bias', 'neutral'),
                'sgx_strength': signals.get('sgx_change_pct', 0),
                'currency_pressure': 'weak' if signals.get('usd_inr_direction') == 'bearish' else 'strong',
                'timestamp': datetime.now().isoformat()
            }
            
            return em_signals
            
        except Exception as e:
            logger.error(f"Failed to get emerging market signals: {e}")
            return {}
    
    def validate_global_data(self, signals: Dict[str, Any]) -> bool:
        """Validate global data for consistency."""
        try:
            required_fields = [
                'sgx_direction', 'dow_direction', 'usd_inr_direction',
                'crude_direction', 'global_bias', 'alignment_count'
            ]
            
            for field in required_fields:
                if field not in signals:
                    logger.warning(f"Missing global signal field: {field}")
                    return False
            
            # Check for reasonable values
            alignment_count = signals.get('alignment_count', 0)
            if not (0 <= alignment_count <= 4):
                logger.warning(f"Invalid alignment count: {alignment_count}")
                return False
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to validate global data: {e}")
            return False
