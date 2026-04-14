"""
News sentiment engine for JARVIS Nifty 50 Options AI.

Analyzes news headlines for market sentiment and event-driven trading signals.
"""
from __future__ import annotations

import time
import requests
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import feedparser
import re

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


class NewsSentiment:
    """News sentiment analysis engine."""
    
    def __init__(self, config: Dict[str, Any] = None) -> None:
        self.config = config or {}
        self.cache = {}
        self.cache_timeout = 1800  # 30 minutes
        
        # Sentiment keywords
        self.bullish_keywords = [
            'rally', 'surge', 'bull', 'buy', 'support', 'rallying', 'soaring',
            'rbi holds', 'fii buying', 'record high', 'breakout', 'recovery',
            'gains', 'rises', 'jumps', 'climbs', 'advances', 'strength',
            'positive', 'optimistic', 'growth', 'expansion', 'boom'
        ]
        
        self.bearish_keywords = [
            'crash', 'fall', 'bear', 'sell', 'resistance', 'plunging',
            'rate hike', 'fii selling', 'inflation', 'global selloff', 'war',
            'crisis', 'recession', 'downturn', 'slump', 'decline',
            'drops', 'plummets', 'tumbles', 'weakness', 'negative',
            'pessimistic', 'contraction', 'slowdown'
        ]
        
        # Alert keywords for high-impact events
        self.alert_keywords = [
            'crash', 'war', 'crisis', 'emergency', 'black swan',
            'market collapse', 'major selloff', 'panic selling'
        ]
        
        # Event calendar (simplified)
        self.event_calendar = {
            'rbi_policy': ['First Wednesday of each month'],
            'us_fed': ['Second Wednesday of each month'],
            'monthly_expiry': ['Last Thursday of each month'],
            'quarterly_results': ['April', 'July', 'October', 'January']
        }
    
    def fetch_headlines(self) -> List[Dict[str, Any]]:
        """Fetch latest headlines from RSS feeds."""
        cache_key = 'headlines'
        current_time = time.time()
        
        # Check cache
        if cache_key in self.cache:
            cached_data, cached_time = self.cache[cache_key]
            if current_time - cached_time < self.cache_timeout:
                return cached_data
        
        headlines = []
        news_feeds = self.config.get('news_feeds', [])
        
        for feed_url in news_feeds:
            try:
                # Fetch RSS feed
                feed = feedparser.parse(feed_url)
                
                for entry in feed.entries[:10]:  # Limit to 10 per feed
                    headline = {
                        'title': entry.get('title', ''),
                        'source': feed.feed.get('title', 'Unknown'),
                        'timestamp': self._parse_timestamp(entry),
                        'url': entry.get('link', ''),
                        'summary': entry.get('summary', '')
                    }
                    headlines.append(headline)
                
                logger.debug(f"Fetched {len(feed.entries)} headlines from {feed_url}")
                
            except Exception as e:
                logger.error(f"Failed to fetch headlines from {feed_url}: {e}")
                continue
        
        # Sort by timestamp (most recent first)
        headlines.sort(key=lambda x: x['timestamp'], reverse=True)
        
        # Cache the result
        self.cache[cache_key] = (headlines, current_time)
        return headlines
    
    def _parse_timestamp(self, entry) -> datetime:
        """Parse timestamp from RSS entry."""
        try:
            if hasattr(entry, 'published'):
                return datetime.fromisoformat(entry.published.replace('Z', '+00:00'))
            elif hasattr(entry, 'updated'):
                return datetime.fromisoformat(entry.updated.replace('Z', '+00:00'))
            else:
                return datetime.now()
        except:
            return datetime.now()
    
    def classify_headline(self, headline: str) -> str:
        """Classify headline sentiment using keyword matching."""
        if not headline:
            return 'neutral'
        
        # Convert to lowercase for matching
        headline_lower = headline.lower()
        
        # Check for alert keywords first
        for keyword in self.alert_keywords:
            if keyword in headline_lower:
                return 'alert'
        
        # Count bullish and bearish keywords
        bullish_count = sum(1 for keyword in self.bullish_keywords if keyword in headline_lower)
        bearish_count = sum(1 for keyword in self.bearish_keywords if keyword in headline_lower)
        
        # Determine sentiment
        if bullish_count > bearish_count * 1.5:
            return 'bullish'
        elif bearish_count > bullish_count * 1.5:
            return 'bearish'
        elif bullish_count == bearish_count and bullish_count > 0:
            return 'mixed'
        else:
            return 'neutral'
    
    def get_sentiment_score(self) -> Dict[str, Any]:
        """Analyze headlines and return sentiment score."""
        try:
            headlines = self.fetch_headlines()
            
            if not headlines:
                return {
                    'overall': 'neutral',
                    'bullish_pct': 0.0,
                    'bearish_pct': 0.0,
                    'neutral_pct': 0.0,
                    'confidence_addition': 0,
                    'alert': False,
                    'top_headline': '',
                    'timestamp': datetime.now().isoformat()
                }
            
            # Classify each headline
            sentiments = []
            alert_triggered = False
            
            for headline in headlines[:20]:  # Analyze top 20
                sentiment = self.classify_headline(headline['title'])
                sentiments.append(sentiment)
                
                if sentiment == 'alert':
                    alert_triggered = True
            
            # Calculate percentages
            total_headlines = len(sentiments)
            bullish_count = sentiments.count('bullish')
            bearish_count = sentiments.count('bearish')
            neutral_count = sentiments.count('neutral')
            alert_count = sentiments.count('alert')
            
            bullish_pct = (bullish_count / total_headlines) * 100
            bearish_pct = (bearish_count / total_headlines) * 100
            neutral_pct = (neutral_count / total_headlines) * 100
            
            # Determine overall sentiment
            if alert_triggered:
                overall = 'alert'
                confidence_addition = -20
            elif bullish_pct > 60:
                overall = 'bullish'
                confidence_addition = 10
            elif bearish_pct > 60:
                overall = 'bearish'
                confidence_addition = -5
            elif bullish_pct > 40:
                overall = 'mildly_bullish'
                confidence_addition = 5
            elif bearish_pct > 40:
                overall = 'mildly_bearish'
                confidence_addition = -3
            else:
                overall = 'neutral'
                confidence_addition = 3
            
            # Get top headline
            top_headline = headlines[0]['title'] if headlines else ''
            
            result = {
                'overall': overall,
                'bullish_pct': bullish_pct,
                'bearish_pct': bearish_pct,
                'neutral_pct': neutral_pct,
                'alert_count': alert_count,
                'confidence_addition': confidence_addition,
                'alert': alert_triggered,
                'top_headline': top_headline,
                'analyzed_headlines': total_headlines,
                'timestamp': datetime.now().isoformat()
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to get sentiment score: {e}")
            return {
                'overall': 'neutral',
                'bullish_pct': 0.0,
                'bearish_pct': 0.0,
                'neutral_pct': 0.0,
                'confidence_addition': 0,
                'alert': False,
                'top_headline': '',
                'timestamp': datetime.now().isoformat()
            }
    
    def check_event_calendar(self, date: datetime) -> Dict[str, Any]:
        """Check for known events that affect Nifty."""
        try:
            # Check for RBI policy dates (simplified)
            if date.day <= 7 and date.weekday() == 2:  # First Wednesday
                return {
                    'is_event_day': True,
                    'event_name': 'RBI Policy Meeting',
                    'expected_impact': 'high',
                    'event_type': 'policy'
                }
            
            # Check for monthly expiry (last Thursday)
            last_day = (date.replace(day=28) + timedelta(days=4)).day
            if date.day == last_day - 3 and date.weekday() == 3:  # Last Thursday
                return {
                    'is_event_day': True,
                    'event_name': 'Monthly Expiry',
                    'expected_impact': 'high',
                    'event_type': 'expiry'
                }
            
            # Check for quarter end (results season)
            if date.month in [1, 4, 7, 10] and date.day <= 7:
                return {
                    'is_event_day': True,
                    'event_name': 'Quarterly Results Season',
                    'expected_impact': 'medium',
                    'event_type': 'earnings'
                }
            
            # No special event
            return {
                'is_event_day': False,
                'event_name': '',
                'expected_impact': 'low',
                'event_type': 'none'
            }
            
        except Exception as e:
            logger.error(f"Failed to check event calendar: {e}")
            return {
                'is_event_day': False,
                'event_name': '',
                'expected_impact': 'low',
                'event_type': 'error'
            }
    
    def get_market_sentiment_indicators(self) -> Dict[str, Any]:
        """Get comprehensive sentiment indicators."""
        try:
            sentiment_score = self.get_sentiment_score()
            event_info = self.check_event_calendar(datetime.now())
            
            # Additional sentiment indicators
            indicators = {
                'news_sentiment': sentiment_score,
                'event_calendar': event_info,
                'market_mood': self._calculate_market_mood(sentiment_score, event_info),
                'trading_bias': self._calculate_trading_bias(sentiment_score, event_info),
                'risk_level': self._assess_risk_level(sentiment_score, event_info),
                'timestamp': datetime.now().isoformat()
            }
            
            return indicators
            
        except Exception as e:
            logger.error(f"Failed to get sentiment indicators: {e}")
            return {
                'news_sentiment': {},
                'event_calendar': {},
                'market_mood': 'unknown',
                'trading_bias': 'neutral',
                'risk_level': 'medium',
                'timestamp': datetime.now().isoformat()
            }
    
    def _calculate_market_mood(self, sentiment_score: Dict, event_info: Dict) -> str:
        """Calculate overall market mood."""
        try:
            overall_sentiment = sentiment_score.get('overall', 'neutral')
            event_impact = event_info.get('expected_impact', 'low')
            
            # High impact events override sentiment
            if event_impact == 'high':
                if event_info.get('event_type') == 'expiry':
                    return 'expiry_volatility'
                elif event_info.get('event_type') == 'policy':
                    return 'policy_uncertainty'
                else:
                    return 'event_driven'
            
            # Base mood on sentiment
            if overall_sentiment == 'bullish':
                return 'optimistic'
            elif overall_sentiment == 'bearish':
                return 'pessimistic'
            elif overall_sentiment == 'alert':
                return 'risk_off'
            else:
                return 'neutral'
                
        except Exception as e:
            logger.error(f"Failed to calculate market mood: {e}")
            return 'unknown'
    
    def _calculate_trading_bias(self, sentiment_score: Dict, event_info: Dict) -> str:
        """Calculate trading bias based on sentiment."""
        try:
            overall_sentiment = sentiment_score.get('overall', 'neutral')
            bullish_pct = sentiment_score.get('bullish_pct', 0)
            bearish_pct = sentiment_score.get('bearish_pct', 0)
            
            # Strong directional bias
            if bullish_pct > 70:
                return 'strong_bullish'
            elif bearish_pct > 70:
                return 'strong_bearish'
            
            # Moderate bias
            elif bullish_pct > 50:
                return 'moderate_bullish'
            elif bearish_pct > 50:
                return 'moderate_bearish'
            
            # Mixed conditions
            elif abs(bullish_pct - bearish_pct) < 20:
                return 'sideways'
            else:
                return 'neutral'
                
        except Exception as e:
            logger.error(f"Failed to calculate trading bias: {e}")
            return 'neutral'
    
    def _assess_risk_level(self, sentiment_score: Dict, event_info: Dict) -> str:
        """Assess overall market risk level."""
        try:
            risk_factors = []
            
            # Check for alert conditions
            if sentiment_score.get('alert', False):
                risk_factors.append('alert')
            
            # Check for high impact events
            if event_info.get('expected_impact') == 'high':
                risk_factors.append('high_impact_event')
            
            # Check for mixed sentiment (uncertainty)
            bullish_pct = sentiment_score.get('bullish_pct', 0)
            bearish_pct = sentiment_score.get('bearish_pct', 0)
            neutral_pct = sentiment_score.get('neutral_pct', 0)
            
            if neutral_pct > 60:
                risk_factors.append('high_uncertainty')
            
            # Determine risk level
            if len(risk_factors) >= 2:
                return 'high'
            elif len(risk_factors) == 1:
                return 'medium'
            else:
                return 'low'
                
        except Exception as e:
            logger.error(f"Failed to assess risk level: {e}")
            return 'medium'
