"""
Time utilities for JARVIS Nifty 50 Options AI.

Handles IST timezone, market hours, holidays, and trading time windows.
"""
from __future__ import annotations

import datetime as dt
from datetime import datetime, time, date
from typing import Optional, List, Tuple
import pytz

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


class MarketTime:
    """Market time utilities for Indian markets (IST)."""
    
    IST = pytz.timezone('Asia/Kolkata')
    
    def __init__(self) -> None:
        self.trading_hours = config.trading_hours
        self._holidays_cache: Optional[List[date]] = None
    
    def now_ist(self) -> datetime:
        """Get current time in IST."""
        return datetime.now(self.IST)
    
    def parse_time(self, time_str: str) -> time:
        """Parse time string like '09:15' to time object."""
        hour, minute = map(int, time_str.split(':'))
        return time(hour, minute)
    
    def is_market_open(self, current_time: Optional[datetime] = None) -> bool:
        """Check if market is currently open."""
        if current_time is None:
            current_time = self.now_ist()
        
        if current_time.weekday() >= 5:  # Weekend
            return False
        
        if self.is_holiday(current_time.date()):
            return False
        
        market_open = self.parse_time(self.trading_hours['market_open'])
        market_close = self.parse_time(self.trading_hours['market_close'])
        
        current_time_only = current_time.time()
        return market_open <= current_time_only <= market_close
    
    def is_trading_allowed(self, current_time: Optional[datetime] = None) -> bool:
        """Check if new trades are allowed (excludes dead zones)."""
        if not self.is_market_open(current_time):
            return False
        
        if current_time is None:
            current_time = self.now_ist()
        
        current_time_only = current_time.time()
        
        # Check no-trade-before time
        no_trade_before = self.parse_time(self.trading_hours['no_trade_before'])
        if current_time_only < no_trade_before:
            return False
        
        # Check no-new-trade-after time
        no_new_trade_after = self.parse_time(self.trading_hours['no_new_trade_after'])
        if current_time_only > no_new_trade_after:
            return False
        
        # Check lunch dead zone
        lunch_start = self.parse_time(self.trading_hours['lunch_dead_zone_start'])
        lunch_end = self.parse_time(self.trading_hours['lunch_dead_zone_end'])
        if lunch_start <= current_time_only <= lunch_end:
            return False
        
        return True
    
    def is_force_close_time(self, current_time: Optional[datetime] = None) -> bool:
        """Check if it's time to force close all positions."""
        if current_time is None:
            current_time = self.now_ist()
        
        force_close_by = self.parse_time(self.trading_hours['force_close_by'])
        return current_time.time() >= force_close_by
    
    def is_strategy_window_active(self, strategy_name: str, current_time: Optional[datetime] = None) -> bool:
        """Check if strategy's time window is active."""
        if current_time is None:
            current_time = self.now_ist()
        
        if not self.is_trading_allowed(current_time):
            return False
        
        # Get strategy time window from config
        strategies_config = config.get('strategies', {})
        strategy_config = strategies_config.get(strategy_name, {})
        time_window = strategy_config.get('time_window')
        
        if not time_window or len(time_window) != 2:
            logger.warning(f"No time window configured for strategy: {strategy_name}")
            return False
        
        window_start = self.parse_time(time_window[0])
        window_end = self.parse_time(time_window[1])
        current_time_only = current_time.time()
        
        return window_start <= current_time_only <= window_end
    
    def get_time_weight(self, current_time: Optional[datetime] = None) -> float:
        """Get time-of-day weight for confidence scoring."""
        if current_time is None:
            current_time = self.now_ist()
        
        if not self.is_trading_allowed(current_time):
            return 0.0
        
        current_time_only = current_time.time()
        
        # Define time windows with weights
        orb_start = self.parse_time(self.trading_hours['orb_window_start'])
        orb_end = self.parse_time(self.trading_hours['orb_window_end'])
        vwap_start = self.parse_time(self.trading_hours['vwap_window_start'])
        vwap_end = self.parse_time(self.trading_hours['vwap_window_end'])
        lunch_start = self.parse_time(self.trading_hours['lunch_dead_zone_start'])
        lunch_end = self.parse_time(self.trading_hours['lunch_dead_zone_end'])
        no_new_trade_after = self.parse_time(self.trading_hours['no_new_trade_after'])
        
        # High weight periods
        if orb_start <= current_time_only <= orb_end:
            return 1.0
        elif vwap_start <= current_time_only <= lunch_start:
            return 1.0
        
        # Lunch dead zone
        elif lunch_start <= current_time_only <= lunch_end:
            return 0.0
        
        # Afternoon period
        elif lunch_end <= current_time_only <= no_new_trade_after:
            # Gradual decrease in afternoon
            if current_time_only < time(14, 0):
                return 0.8
            elif current_time_only < time(14, 45):
                return 0.7
            else:
                return 0.0
        
        return 0.0
    
    def minutes_to_market_close(self, current_time: Optional[datetime] = None) -> int:
        """Get minutes remaining until market close."""
        if current_time is None:
            current_time = self.now_ist()
        
        market_close = self.parse_time(self.trading_hours['market_close'])
        close_time = current_time.replace(
            hour=market_close.hour,
            minute=market_close.minute,
            second=0,
            microsecond=0
        )
        
        if current_time >= close_time:
            return 0
        
        delta = close_time - current_time
        return int(delta.total_seconds() / 60)
    
    def is_expiry_day(self, current_time: Optional[datetime] = None) -> bool:
        """Check if today is expiry day (simplified - weekly Thursday)."""
        if current_time is None:
            current_time = self.now_ist()
        
        # For Nifty, weekly expiry is typically Thursday
        # This is simplified - in reality, need to check holiday calendar
        return current_time.weekday() == 3  # Thursday
    
    def get_trading_session(self, current_time: Optional[datetime] = None) -> str:
        """Get current trading session."""
        if current_time is None:
            current_time = self.now_ist()
        
        if not self.is_market_open(current_time):
            return "CLOSED"
        
        current_time_only = current_time.time()
        
        # Define session boundaries
        market_open = self.parse_time(self.trading_hours['market_open'])
        lunch_start = self.parse_time(self.trading_hours['lunch_dead_zone_start'])
        lunch_end = self.parse_time(self.trading_hours['lunch_dead_zone_end'])
        
        if market_open <= current_time_only < lunch_start:
            return "MORNING"
        elif lunch_start <= current_time_only < lunch_end:
            return "LUNCH"
        elif lunch_end <= current_time_only:
            return "AFTERNOON"
        
        return "UNKNOWN"
    
    def is_holiday(self, check_date: date) -> bool:
        """Check if given date is a trading holiday."""
        # This is a simplified implementation
        # In production, should load from NSE holiday calendar
        
        # Check weekends
        if check_date.weekday() >= 5:
            return True
        
        # Check cached holidays
        if self._holidays_cache is None:
            self._load_holidays()
        
        if self._holidays_cache and check_date in self._holidays_cache:
            return True
        
        return False
    
    def _load_holidays(self) -> None:
        """Load trading holidays from NSE calendar."""
        # This should fetch from NSE holiday API or config file
        # For now, return empty list
        self._holidays_cache = []
        logger.info("Holiday loading not implemented - using empty list")
    
    def get_next_trading_day(self, current_date: Optional[date] = None) -> date:
        """Get next trading day after current date."""
        if current_date is None:
            current_date = self.now_ist().date()
        
        next_day = current_date + dt.timedelta(days=1)
        
        # Skip weekends and holidays
        while self.is_holiday(next_day):
            next_day += dt.timedelta(days=1)
        
        return next_day
    
    def format_time_ist(self, dt_obj: datetime) -> str:
        """Format datetime in IST format."""
        if dt_obj.tzinfo is None:
            dt_obj = self.IST.localize(dt_obj)
        else:
            dt_obj = dt_obj.astimezone(self.IST)
        
        return dt_obj.strftime('%Y-%m-%d %H:%M:%S IST')


# Global market time instance
market_time = MarketTime()
