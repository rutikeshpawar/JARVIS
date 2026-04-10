"""
Notification utility for JARVIS Nifty 50 Options AI.

Handles Telegram/Discord alerts for trades and important events.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Optional, Dict, Any, List
import json

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


class Notifier:
    """Centralized notification system."""
    
    def __init__(self) -> None:
        self.config = config.notifications
        self.enabled = self.config.get('enabled', False)
        self.telegram_enabled = False
        self._init_telegram()
    
    def _init_telegram(self) -> None:
        """Initialize Telegram bot if configured."""
        try:
            import telegram
            from telegram.ext import Application
            
            bot_token = self.config.get('telegram_bot_token', '')
            chat_id = self.config.get('telegram_chat_id', '')
            
            if bot_token and chat_id and not bot_token.startswith('${'):
                self.telegram_bot = telegram.Bot(token=bot_token)
                self.telegram_chat_id = chat_id
                self.telegram_enabled = True
                logger.info("Telegram notifications enabled")
            else:
                logger.warning("Telegram not configured or using placeholder values")
                self.telegram_enabled = False
                
        except ImportError:
            logger.warning("python-telegram-bot not installed - Telegram notifications disabled")
            self.telegram_enabled = False
        except Exception as e:
            logger.error(f"Failed to initialize Telegram: {e}")
            self.telegram_enabled = False
    
    async def send_telegram_async(self, message: str, parse_mode: str = 'Markdown') -> bool:
        """Send message via Telegram asynchronously."""
        if not self.telegram_enabled:
            return False
        
        try:
            await self.telegram_bot.send_message(
                chat_id=self.telegram_chat_id,
                text=message,
                parse_mode=parse_mode
            )
            return True
        except Exception as e:
            logger.error(f"Failed to send Telegram message: {e}")
            return False
    
    def send_telegram(self, message: str, parse_mode: str = 'Markdown') -> bool:
        """Send message via Telegram (synchronous wrapper)."""
        if not self.telegram_enabled:
            return False
        
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        return loop.run_until_complete(self.send_telegram_async(message, parse_mode))
    
    def format_trade_entry(self, trade_data: Dict[str, Any]) -> str:
        """Format trade entry notification."""
        direction_emoji = "📈" if trade_data['direction'] == 'bullish' else "📉"
        option_type = trade_data.get('option_type', 'CE')
        
        message = f"""
{direction_emoji} *TRADE ENTRY*

📊 **Strategy**: {trade_data.get('strategy', 'Unknown')}
🎯 **Direction**: {trade_data['direction'].upper()}
📋 **Option**: {option_type} {trade_data.get('strike', 'N/A')}
💰 **Entry**: ₹{trade_data.get('entry_price', 'N/A')}
📈 **Target**: ₹{trade_data.get('target_price', 'N/A')}
🛑 **SL**: ₹{trade_data.get('sl_price', 'N/A')}
📊 **Lots**: {trade_data.get('lots', 'N/A')}
🔥 **Confidence**: {trade_data.get('confidence', 'N/A')}%

⏰ {datetime.now().strftime('%H:%M:%S')}
        """.strip()
        
        return message
    
    def format_trade_exit(self, trade_data: Dict[str, Any]) -> str:
        """Format trade exit notification."""
        pnl = trade_data.get('pnl', 0)
        pnl_emoji = "✅" if pnl > 0 else "❌"
        pnl_text = f"+₹{pnl:.2f}" if pnl > 0 else f"-₹{abs(pnl):.2f}"
        
        message = f"""
{pnl_emoji} *TRADE EXIT*

📊 **Strategy**: {trade_data.get('strategy', 'Unknown')}
🎯 **Direction**: {trade_data.get('direction', 'Unknown').upper()}
💰 **Exit**: ₹{trade_data.get('exit_price', 'N/A')}
💵 **P&L**: {pnl_text}
📊 **Reason**: {trade_data.get('exit_reason', 'Unknown')}
⏱️ **Duration**: {trade_data.get('duration', 'N/A')} min

⏰ {datetime.now().strftime('%H:%M:%S')}
        """.strip()
        
        return message
    
    def format_daily_summary(self, summary_data: Dict[str, Any]) -> str:
        """Format daily summary notification."""
        total_pnl = summary_data.get('total_pnl', 0)
        trades = summary_data.get('trades', [])
        wins = len([t for t in trades if t.get('pnl', 0) > 0])
        losses = len(trades) - wins
        win_rate = (wins / len(trades) * 100) if trades else 0
        
        pnl_emoji = "📈" if total_pnl > 0 else "📉"
        pnl_text = f"+₹{total_pnl:.2f}" if total_pnl > 0 else f"-₹{abs(total_pnl):.2f}"
        
        message = f"""
📊 *DAILY SUMMARY*

{pnl_emoji} **Total P&L**: {pnl_text}
📈 **Trades**: {len(trades)} (Wins: {wins}, Losses: {losses})
🎯 **Win Rate**: {win_rate:.1f}%
📊 **Max Drawdown**: ₹{summary_data.get('max_drawdown', 0):.2f}

🗓️ {datetime.now().strftime('%Y-%m-%d')}
        """.strip()
        
        return message
    
    def format_circuit_breaker(self, cb_data: Dict[str, Any]) -> str:
        """Format circuit breaker notification."""
        message = f"""
🚨 *CIRCUIT BREAKER TRIGGERED*

⛔ **Reason**: {cb_data.get('reason', 'Unknown')}
💰 **Daily Loss**: ₹{cb_data.get('daily_loss', 0):.2f}
📉 **Consecutive Losses**: {cb_data.get('consecutive_losses', 0)}
🔒 **Trading Status**: PAUSED

⏰ {datetime.now().strftime('%H:%M:%S')}
        """.strip()
        
        return message
    
    def format_error(self, error_data: Dict[str, Any]) -> str:
        """Format error notification."""
        message = f"""
❌ *SYSTEM ERROR*

🔧 **Module**: {error_data.get('module', 'Unknown')}
📝 **Error**: {error_data.get('error', 'Unknown')}
📍 **Context**: {error_data.get('context', 'N/A')}

⏰ {datetime.now().strftime('%H:%M:%S')}
        """.strip()
        
        return message
    
    def notify_trade_entry(self, trade_data: Dict[str, Any]) -> bool:
        """Send trade entry notification."""
        if not self._should_notify('trade_entry'):
            return False
        
        message = self.format_trade_entry(trade_data)
        return self.send_telegram(message)
    
    def notify_trade_exit(self, trade_data: Dict[str, Any]) -> bool:
        """Send trade exit notification."""
        if not self._should_notify('trade_exit'):
            return False
        
        message = self.format_trade_exit(trade_data)
        return self.send_telegram(message)
    
    def notify_daily_summary(self, summary_data: Dict[str, Any]) -> bool:
        """Send daily summary notification."""
        if not self._should_notify('daily_summary'):
            return False
        
        message = self.format_daily_summary(summary_data)
        return self.send_telegram(message)
    
    def notify_circuit_breaker(self, cb_data: Dict[str, Any]) -> bool:
        """Send circuit breaker notification."""
        if not self._should_notify('circuit_breaker'):
            return False
        
        message = self.format_circuit_breaker(cb_data)
        return self.send_telegram(message)
    
    def notify_error(self, error_data: Dict[str, Any]) -> bool:
        """Send error notification."""
        message = self.format_error(error_data)
        return self.send_telegram(message)
    
    def notify_custom(self, message: str, parse_mode: str = 'Markdown') -> bool:
        """Send custom notification."""
        if not self.enabled:
            return False
        
        return self.send_telegram(message, parse_mode)
    
    def _should_notify(self, event_type: str) -> bool:
        """Check if notification should be sent for this event type."""
        if not self.enabled:
            return False
        
        notify_on = self.config.get('notify_on', [])
        return event_type in notify_on
    
    def test_connection(self) -> bool:
        """Test notification connection."""
        if not self.telegram_enabled:
            return False
        
        test_message = f"""
🤖 *JARVIS TEST MESSAGE*

✅ Telegram notifications are working!
📊 System: JARVIS Nifty 50 Options AI
⏰ Test time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

This is a test message to confirm notifications are configured correctly.
        """.strip()
        
        return self.send_telegram(test_message)


# Global notifier instance
notifier = Notifier()
