"""
Regime detection system for JARVIS Nifty 50 Options AI.

Identifies market regimes and adjusts strategy parameters accordingly.
"""
from __future__ import annotations

import pickle
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple, Optional
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

from utils.logger import get_logger
from utils.config_loader import config
from utils.time_utils import market_time

logger = get_logger(__name__)


class RegimeDetector:
    """Market regime detection and parameter adjustment system."""
    
    def __init__(self, config_obj) -> None:
        self.config = config_obj
        self.logger = get_logger(__name__)
        
        # Load regime configuration
        self.regime_config = self.config.get('regime', {})
        self.model_type = self.regime_config.get('model_type', 'random_forest')
        self.retrain_interval = self.regime_config.get('retrain_every_n_days', 30)
        self.features = self.regime_config.get('features', [])
        
        # Model and scaler
        self.model: Optional[RandomForestClassifier] = None
        self.scaler: Optional[StandardScaler] = None
        self.last_trained: Optional[datetime] = None
        
        # Regime parameters
        self.regime_params = self.config.get('regime_params', {}).get('regimes', {})
        
        # Current regime
        self.current_regime = 'unknown'
        self.regime_history: List[Dict[str, Any]] = []
        
        # Initialize model
        self._initialize_model()
    
    def _initialize_model(self) -> None:
        """Initialize the regime detection model."""
        try:
            if self.model_type == 'random_forest':
                self.model = RandomForestClassifier(
                    n_estimators=100,
                    max_depth=10,
                    random_state=42,
                    n_jobs=-1
                )
            elif self.model_type == 'kmeans':
                self.model = KMeans(n_clusters=5, random_state=42)
            else:
                self.logger.warning(f"Unknown model type: {self.model_type}, using random_forest")
                self.model = RandomForestClassifier(
                    n_estimators=100,
                    max_depth=10,
                    random_state=42,
                    n_jobs=-1
                )
            
            self.scaler = StandardScaler()
            self.logger.info(f"Initialized {self.model_type} regime detector")
            
        except Exception as e:
            self.logger.error(f"Failed to initialize regime detector: {e}")
    
    def detect_regime(self, market_data: Dict[str, Any]) -> str:
        """
        Detect current market regime.
        
        Args:
            market_data: Current market data
        
        Returns:
            Detected regime name
        """
        try:
            # Extract features
            features = self._extract_features(market_data)
            
            if features is None:
                self.logger.warning("Failed to extract features for regime detection")
                return 'unknown'
            
            # Check if model needs retraining
            if self._should_retrain():
                self._retrain_model()
            
            # Predict regime
            if self.model and self.scaler:
                features_scaled = self.scaler.transform([features])
                regime_prediction = self.model.predict(features_scaled)[0]
                
                # Map prediction to regime name
                regime = self._map_prediction_to_regime(regime_prediction)
            else:
                # Fallback to rule-based detection
                regime = self._rule_based_detection(features)
            
            # Update current regime
            self.current_regime = regime
            
            # Record in history
            self.regime_history.append({
                'timestamp': datetime.now(),
                'regime': regime,
                'features': features,
                'confidence': self._calculate_regime_confidence(features, regime)
            })
            
            # Keep history manageable
            if len(self.regime_history) > 1000:
                self.regime_history = self.regime_history[-500:]
            
            self.logger.info(f"Detected regime: {regime}")
            return regime
            
        except Exception as e:
            self.logger.error(f"Failed to detect regime: {e}")
            return 'unknown'
    
    def _extract_features(self, market_data: Dict[str, Any]) -> Optional[List[float]]:
        """Extract features for regime detection."""
        try:
            features = []
            
            # VIX
            vix = market_data.get('vix', 15.0)
            features.append(vix)
            
            # ATR
            candle_data = market_data.get('candle_data', {})
            atr = candle_data.get('atr_14', 0)
            if atr > 0:
                features.append(atr)
            else:
                features.append(100.0)  # Default ATR
            
            # ADX
            adx = candle_data.get('adx_14', 0)
            features.append(adx)
            
            # Bollinger Band width
            bb_width = candle_data.get('bb_width', 0)
            features.append(bb_width)
            
            # OI ratio
            pcr = market_data.get('pcr', 1.0)
            features.append(pcr)
            
            # 5-day return (would need historical data)
            # For now, use recent price change
            price_change = candle_data.get('price_change', 0) * 100
            features.append(price_change)
            
            # Volume ratio
            current_volume = candle_data.get('volume', 0)
            volume_avg = candle_data.get('volume_sma_20', current_volume)
            volume_ratio = current_volume / volume_avg if volume_avg > 0 else 1.0
            features.append(volume_ratio)
            
            # RSI
            rsi = candle_data.get('rsi_14', 50)
            features.append(rsi)
            
            # Price position in range
            high_low_ratio = candle_data.get('high_low_ratio', 1.0)
            features.append(high_low_ratio)
            
            return features
            
        except Exception as e:
            self.logger.error(f"Failed to extract features: {e}")
            return None
    
    def _rule_based_detection(self, features: List[float]) -> str:
        """Fallback rule-based regime detection."""
        try:
            if len(features) < 7:
                return 'unknown'
            
            vix, atr, adx, bb_width, pcr, price_change, volume_ratio = features[:7]
            
            # Crisis mode: High VIX + high volatility
            if vix > 25 and atr > 200:
                return 'crisis'
            
            # Momentum up: High ADX + positive price change + volume
            elif adx > 25 and price_change > 0.5 and volume_ratio > 1.2:
                return 'momentum_up'
            
            # Momentum down: High ADX + negative price change + volume
            elif adx > 25 and price_change < -0.5 and volume_ratio > 1.2:
                return 'momentum_down'
            
            # Low vol squeeze: Low VIX + narrow Bollinger bands
            elif vix < 12 and bb_width < 1.0:
                return 'low_vol_squeeze'
            
            # Default to mean reversion
            else:
                return 'mean_reversion'
                
        except Exception as e:
            self.logger.error(f"Failed rule-based detection: {e}")
            return 'unknown'
    
    def _map_prediction_to_regime(self, prediction: int) -> str:
        """Map model prediction to regime name."""
        try:
            # This mapping would be learned during training
            # For now, use a simple mapping
            regime_mapping = {
                0: 'momentum_up',
                1: 'momentum_down',
                2: 'mean_reversion',
                3: 'low_vol_squeeze',
                4: 'crisis'
            }
            
            return regime_mapping.get(prediction, 'unknown')
            
        except Exception as e:
            self.logger.error(f"Failed to map prediction to regime: {e}")
            return 'unknown'
    
    def _calculate_regime_confidence(self, features: List[float], regime: str) -> float:
        """Calculate confidence in regime detection."""
        try:
            # Simple confidence calculation based on feature strength
            if self.model and hasattr(self.model, 'predict_proba'):
                features_scaled = self.scaler.transform([features])
                probabilities = self.model.predict_proba(features_scaled)[0]
                
                # Get probability for predicted regime
                regime_index = self._get_regime_index(regime)
                if regime_index < len(probabilities):
                    return float(probabilities[regime_index])
            
            # Fallback confidence based on rule consistency
            return 0.7  # Default confidence
            
        except Exception as e:
            self.logger.error(f"Failed to calculate regime confidence: {e}")
            return 0.5
    
    def _get_regime_index(self, regime: str) -> int:
        """Get index for regime in model output."""
        regime_to_index = {
            'momentum_up': 0,
            'momentum_down': 1,
            'mean_reversion': 2,
            'low_vol_squeeze': 3,
            'crisis': 4
        }
        return regime_to_index.get(regime, 0)
    
    def _should_retrain(self) -> bool:
        """Check if model should be retrained."""
        try:
            if self.last_trained is None:
                return True
            
            days_since_training = (datetime.now() - self.last_trained).days
            return days_since_training >= self.retrain_interval
            
        except Exception as e:
            self.logger.error(f"Failed to check retrain condition: {e}")
            return False
    
    def _retrain_model(self) -> None:
        """Retrain the regime detection model."""
        try:
            # This would load historical data and retrain
            # For now, just update the last trained time
            self.last_trained = datetime.now()
            self.logger.info("Model retraining completed (placeholder)")
            
        except Exception as e:
            self.logger.error(f"Failed to retrain model: {e}")
    
    def get_regime_parameters(self, regime: str) -> Dict[str, Any]:
        """
        Get regime-specific parameter overrides.
        
        Args:
            regime: Regime name
        
        Returns:
            Parameter overrides for the regime
        """
        try:
            return self.regime_params.get(regime, {})
            
        except Exception as e:
            self.logger.error(f"Failed to get regime parameters: {e}")
            return {}
    
    def adjust_strategy_parameters(self, base_params: Dict[str, Any], regime: str) -> Dict[str, Any]:
        """
        Adjust strategy parameters based on regime.
        
        Args:
            base_params: Base strategy parameters
            regime: Current regime
        
        Returns:
            Adjusted parameters
        """
        try:
            regime_overrides = self.get_regime_parameters(regime)
            
            if not regime_overrides:
                return base_params
            
            # Apply overrides
            adjusted_params = base_params.copy()
            
            # Confidence boost
            confidence_boost = regime_overrides.get('confidence_boost', 0)
            if confidence_boost != 0:
                # This would be applied by the confidence scorer
                adjusted_params['regime_confidence_boost'] = confidence_boost
            
            # Parameter overrides
            param_overrides = regime_overrides.get('parameter_overrides', {})
            for key, value in param_overrides.items():
                adjusted_params[key] = value
            
            # Strategy weights
            strategy_weights = regime_overrides.get('strategy_weights', {})
            if strategy_weights:
                adjusted_params['strategy_weights'] = strategy_weights
            
            # Position sizing
            max_lots = regime_overrides.get('max_lots', None)
            if max_lots is not None:
                adjusted_params['max_lots'] = max_lots
            
            # Filter adjustments
            vix_threshold = regime_overrides.get('vix_threshold', None)
            if vix_threshold is not None:
                adjusted_params['vix_threshold'] = vix_threshold
            
            return adjusted_params
            
        except Exception as e:
            self.logger.error(f"Failed to adjust strategy parameters: {e}")
            return base_params
    
    def get_regime_statistics(self) -> Dict[str, Any]:
        """Get statistics about regime detection."""
        try:
            if not self.regime_history:
                return {
                    'total_detections': 0,
                    'current_regime': self.current_regime,
                    'regime_distribution': {},
                    'avg_confidence': 0.0
                }
            
            # Calculate statistics
            total_detections = len(self.regime_history)
            regime_counts = {}
            total_confidence = 0.0
            
            for entry in self.regime_history:
                regime = entry.get('regime', 'unknown')
                confidence = entry.get('confidence', 0.0)
                
                regime_counts[regime] = regime_counts.get(regime, 0) + 1
                total_confidence += confidence
            
            avg_confidence = total_confidence / total_detections if total_detections > 0 else 0.0
            
            # Calculate percentages
            regime_distribution = {}
            for regime, count in regime_counts.items():
                regime_distribution[regime] = (count / total_detections) * 100
            
            return {
                'total_detections': total_detections,
                'current_regime': self.current_regime,
                'regime_distribution': regime_distribution,
                'avg_confidence': avg_confidence,
                'last_trained': self.last_trained,
                'model_type': self.model_type
            }
            
        except Exception as e:
            self.logger.error(f"Failed to get regime statistics: {e}")
            return {}
    
    def save_model(self, filepath: str) -> bool:
        """Save the trained model to file."""
        try:
            model_data = {
                'model': self.model,
                'scaler': self.scaler,
                'last_trained': self.last_trained,
                'model_type': self.model_type,
                'regime_history': self.regime_history[-100:]  # Save recent history
            }
            
            with open(filepath, 'wb') as f:
                pickle.dump(model_data, f)
            
            self.logger.info(f"Model saved to {filepath}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save model: {e}")
            return False
    
    def load_model(self, filepath: str) -> bool:
        """Load a trained model from file."""
        try:
            with open(filepath, 'rb') as f:
                model_data = pickle.load(f)
            
            self.model = model_data.get('model')
            self.scaler = model_data.get('scaler')
            self.last_trained = model_data.get('last_trained')
            self.model_type = model_data.get('model_type', 'random_forest')
            self.regime_history = model_data.get('regime_history', [])
            
            self.logger.info(f"Model loaded from {filepath}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to load model: {e}")
            return False
    
    def get_current_regime(self) -> str:
        """Get the current detected regime."""
        return self.current_regime
    
    def get_regime_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get recent regime detection history."""
        return self.regime_history[-limit:] if self.regime_history else []
