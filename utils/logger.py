"""
Structured logging utility for JARVIS Nifty 50 Options AI.

Provides consistent logging format across all modules with proper log levels
and structured output for easy parsing.
"""
from __future__ import annotations

import logging
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional

import loguru


class JARVISLogger:
    """Centralized logger with structured output."""
    
    _instance: Optional[JARVISLogger] = None
    _initialized: bool = False
    
    def __new__(cls) -> JARVISLogger:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self) -> None:
        if not self._initialized:
            self._initialized = True
            self._setup_logging()
    
    def _setup_logging(self) -> None:
        """Setup structured logging with both file and console output."""
        # Remove default loguru handlers
        loguru.logger.remove()
        
        # Create logs directory
        logs_dir = Path("logs")
        logs_dir.mkdir(exist_ok=True)
        
        # Format for console output
        console_format = (
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        )
        
        # Format for file output
        file_format = (
            "{time:YYYY-MM-DD HH:mm:ss} | "
            "{level: <8} | "
            "{name}:{function}:{line} | "
            "{message}"
        )
        
        # Console handler with colors
        loguru.logger.add(
            sys.stdout,
            format=console_format,
            level="INFO",
            colorize=True,
            backtrace=True,
            diagnose=True
        )
        
        # File handler for daily logs
        log_file = logs_dir / f"jarvis_{datetime.now().strftime('%Y%m%d')}.log"
        loguru.logger.add(
            log_file,
            format=file_format,
            level="DEBUG",
            rotation="1 day",
            retention="30 days",
            compression="zip",
            backtrace=True,
            diagnose=True
        )
        
        # Error file for critical errors
        error_file = logs_dir / "jarvis_errors.log"
        loguru.logger.add(
            error_file,
            format=file_format,
            level="ERROR",
            rotation="10 MB",
            retention="90 days",
            backtrace=True,
            diagnose=True
        )
        
        # Trade log for all trading decisions
        trade_file = logs_dir / "jarvis_trades.log"
        loguru.logger.add(
            trade_file,
            format="{time:YYYY-MM-DD HH:mm:ss} | TRADE | {message}",
            level="INFO",
            rotation="1 day",
            retention="90 days",
            filter=lambda record: "TRADE" in record["extra"]
        )
        
        # Suppress noisy third-party loggers
        logging.getLogger("urllib3").setLevel(logging.WARNING)
        logging.getLogger("requests").setLevel(logging.WARNING)
        logging.getLogger("websocket").setLevel(logging.WARNING)
    
    def get_logger(self, name: str) -> loguru.Logger:
        """Get a logger instance for a specific module."""
        return loguru.logger.bind(name=name)
    
    def log_trade(self, message: str, **kwargs) -> None:
        """Log trading-specific messages to trade log."""
        loguru.logger.bind(TRADE=True).info(message, **kwargs)
    
    def log_decision(self, strategy: str, decision: str, reason: str, **kwargs) -> None:
        """Log trading decisions with structured format."""
        message = f"[DECISION] {strategy}: {decision} | {reason}"
        loguru.logger.bind(TRADE=True).info(message, **kwargs)
    
    def log_signal(self, signal_type: str, direction: str, strength: float, **kwargs) -> None:
        """Log signal generation."""
        message = f"[SIGNAL] {signal_type}: {direction} ({strength:.1f})"
        loguru.logger.info(message, **kwargs)
    
    def log_risk(self, event: str, details: str, **kwargs) -> None:
        """Log risk management events."""
        message = f"[RISK] {event}: {details}"
        loguru.logger.warning(message, **kwargs)
    
    def log_data(self, source: str, data_type: str, status: str, **kwargs) -> None:
        """Log data fetching events."""
        message = f"[DATA] {source}: {data_type} - {status}"
        loguru.logger.info(message, **kwargs)
    
    def log_error(self, error: Exception, context: str = "", **kwargs) -> None:
        """Log errors with context."""
        message = f"[ERROR] {context}: {str(error)}"
        loguru.logger.error(message, **kwargs)


# Global logger instance
jarvis_logger = JARVISLogger()


def get_logger(name: str) -> loguru.Logger:
    """Get logger instance for a module."""
    return jarvis_logger.get_logger(name)


# Convenience functions for structured logging
def log_trade(message: str, **kwargs) -> None:
    """Log trading message."""
    jarvis_logger.log_trade(message, **kwargs)


def log_decision(strategy: str, decision: str, reason: str, **kwargs) -> None:
    """Log trading decision."""
    jarvis_logger.log_decision(strategy, decision, reason, **kwargs)


def log_signal(signal_type: str, direction: str, strength: float, **kwargs) -> None:
    """Log signal."""
    jarvis_logger.log_signal(signal_type, direction, strength, **kwargs)


def log_risk(event: str, details: str, **kwargs) -> None:
    """Log risk event."""
    jarvis_logger.log_risk(event, details, **kwargs)


def log_data(source: str, data_type: str, status: str, **kwargs) -> None:
    """Log data event."""
    jarvis_logger.log_data(source, data_type, status, **kwargs)


def log_error(error: Exception, context: str = "", **kwargs) -> None:
    """Log error."""
    jarvis_logger.log_error(error, context, **kwargs)
