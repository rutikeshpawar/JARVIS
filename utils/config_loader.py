"""
Configuration loader for JARVIS Nifty 50 Options AI.

Loads all YAML configs, validates values, provides defaults,
and handles environment variable substitution.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Dict, Optional, Union
import yaml

import logging
logger = logging.getLogger(__name__)


class Config:
    """Singleton configuration manager."""
    
    _instance: Optional[Config] = None
    _config: Dict[str, Any] = {}
    
    def __new__(cls) -> Config:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self) -> None:
        if not hasattr(self, '_initialized'):
            self._initialized = True
            self._load_all_configs()
    
    def _load_all_configs(self) -> None:
        """Load all YAML configuration files."""
        config_dir = Path(__file__).parent.parent / "config"
        
        config_files = [
            "settings.yaml",
            "strategies.yaml", 
            "broker_config.yaml",
            "regime_params.yaml"
        ]
        
        for config_file in config_files:
            file_path = config_dir / config_file
            if file_path.exists():
                try:
                    with open(file_path, 'r') as f:
                        content = f.read()
                        # Substitute environment variables
                        content = self._substitute_env_vars(content)
                        config_data = yaml.safe_load(content)
                        
                        # Merge into main config
                        # Unwrap double nesting for all config files
                        # strategies.yaml has 'strategies:' as root key
                        # settings.yaml has 'settings:' as root key etc.
                        config_name = config_file.replace('.yaml', '')
                        if config_name in config_data:
                            self._config[config_name] = config_data[config_name]
                        else:
                            self._config[config_name] = config_data
                        
                        logger.info(f"Loaded config: {config_file}")
                except Exception as e:
                    logger.error(f"Failed to load {config_file}: {e}")
                    raise
            else:
                logger.warning(f"Config file not found: {file_path}")
    
    def _substitute_env_vars(self, content: str) -> str:
        """Replace ${VAR_NAME} with environment variables."""
        pattern = r'\$\{([^}]+)\}'
        
        def replace_var(match):
            var_name = match.group(1)
            return os.getenv(var_name, match.group(0))
        
        return re.sub(pattern, replace_var, content)
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get configuration value using dot notation."""
        keys = key.split('.')
        value = self._config
        
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        
        return value
    
    def set(self, key: str, value: Any) -> None:
        """Set configuration value using dot notation."""
        keys = key.split('.')
        config = self._config
        
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        
        config[keys[-1]] = value
    
    def validate(self) -> bool:
        """Validate all configuration values."""
        errors = []
        
        # Validate capital settings
        capital = self.get('capital', {})
        if not isinstance(capital.get('initial', 0), (int, float)) or capital.get('initial', 0) <= 0:
            errors.append("capital.initial must be a positive number")
        
        # Validate broker settings
        broker = self.get('broker', {})
        if broker.get('primary') not in ['angelone', 'upstox']:
            errors.append("broker.primary must be 'angelone' or 'upstox'")
        
        # Validate trading hours
        hours = self.get('trading_hours', {})
        required_times = ['market_open', 'market_close', 'no_trade_before', 'no_new_trade_after']
        for time_key in required_times:
            if not hours.get(time_key):
                errors.append(f"trading_hours.{time_key} is required")
        
        # Validate confidence weights sum to 100
        weights = self.get('confidence.weights', {})
        if weights:
            total_weight = sum(weights.values())
            if abs(total_weight - 100) > 0.1:
                errors.append(f"Confidence weights sum to {total_weight}, should be 100")
        
        if errors:
            logger.error("Configuration validation failed:")
            for error in errors:
                logger.error(f"  - {error}")
            return False
        
        logger.info("Configuration validation passed")
        return True
    
    def reload(self) -> None:
        """Hot-reload all configuration files."""
        logger.info("Reloading configuration...")
        self._config.clear()
        self._load_all_configs()
        self.validate()
    
    def to_dict(self) -> Dict[str, Any]:
        """Return full configuration as dictionary."""
        return self._config.copy()
    
    # Convenience properties for common sections
    @property
    def capital(self) -> Dict[str, Any]:
        return self.get('capital', {})
    
    @property
    def broker(self) -> Dict[str, Any]:
        return self.get('broker', {})
    
    @property
    def instrument(self) -> Dict[str, Any]:
        return self.get('instrument', {})
    
    @property
    def trading_hours(self) -> Dict[str, Any]:
        return self.get('trading_hours', {})
    
    @property
    def confidence(self) -> Dict[str, Any]:
        return self.get('confidence', {})
    
    @property
    def data_config(self) -> Dict[str, Any]:
        return self.get('data', {})
    
    @property
    def costs(self) -> Dict[str, Any]:
        return self.get('costs', {})
    
    @property
    def regime(self) -> Dict[str, Any]:
        return self.get('regime', {})
    
    @property
    def notifications(self) -> Dict[str, Any]:
        return self.get('notifications', {})
    
    @property
    def mode(self) -> str:
        return self.get('mode', 'backtest')
    
    @property
    def live_trading_blocked(self) -> bool:
        return self.get('live_trading_blocked', True)


# Global config instance
config = Config()
