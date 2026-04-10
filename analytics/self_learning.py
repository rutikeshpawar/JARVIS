"""
Self-learning system for JARVIS Nifty 50 Options AI.

Adapts strategies based on performance feedback and market patterns.
"""
from __future__ import annotations

import json
import pickle
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, mean_squared_error

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


class SelfLearningEngine:
    """Self-learning engine for strategy optimization."""
    
    def __init__(self, config_obj) -> None:
        self.config = config_obj
        self.logger = get_logger(__name__)
        
        # Learning configuration
        self.learning_config = self.config.get('analytics', {}).get('self_learning', {})
        self.min_trades_for_learning = self.learning_config.get('min_trades_for_learning', 100)
        self.retrain_interval_days = self.learning_config.get('retrain_interval_days', 7)
        self.model_save_path = self.learning_config.get('model_save_path', 'models/')
        
        # Learning models
        self.strategy_selector: Optional[RandomForestClassifier] = None
        self.position_sizer: Optional[RandomForestRegressor] = None
        self.exit_predictor: Optional[RandomForestClassifier] = None
        self.scaler: Optional[StandardScaler] = None
        
        # Learning data
        self.historical_trades: List[Dict[str, Any]] = []
        self.performance_history: List[Dict[str, Any]] = []
        self.market_features: List[Dict[str, Any]] = []
        
        # Learning state
        self.last_trained: Optional[datetime] = None
        self.learning_active = True
        self.adaptation_history: List[Dict[str, Any]] = []
    
    def add_trade_result(self, trade: Dict[str, Any]) -> None:
        """Add completed trade to learning dataset."""
        try:
            # Add to historical trades
            self.historical_trades.append(trade)
            
            # Keep dataset manageable
            if len(self.historical_trades) > 10000:
                self.historical_trades = self.historical_trades[-5000:]
            
            # Check if retraining is needed
            if self._should_retrain():
                self._retrain_models()
            
        except Exception as e:
            self.logger.error(f"Failed to add trade result: {e}")
    
    def add_market_features(self, features: Dict[str, Any]) -> None:
        """Add market features for learning."""
        try:
            self.market_features.append(features)
            
            # Keep features manageable
            if len(self.market_features) > 10000:
                self.market_features = self.market_features[-5000:]
            
        except Exception as e:
            self.logger.error(f"Failed to add market features: {e}")
    
    def _should_retrain(self) -> bool:
        """Check if models should be retrained."""
        try:
            if not self.learning_active:
                return False
            
            if len(self.historical_trades) < self.min_trades_for_learning:
                return False
            
            if self.last_trained is None:
                return True
            
            days_since_training = (datetime.now() - self.last_trained).days
            return days_since_training >= self.retrain_interval_days
            
        except Exception as e:
            self.logger.error(f"Failed to check retrain condition: {e}")
            return False
    
    def _retrain_models(self) -> None:
        """Retrain learning models."""
        try:
            self.logger.info("Starting model retraining...")
            
            # Prepare training data
            training_data = self._prepare_training_data()
            
            if len(training_data) < 50:
                self.logger.warning("Insufficient data for training")
                return
            
            # Train strategy selector
            self._train_strategy_selector(training_data)
            
            # Train position sizer
            self._train_position_sizer(training_data)
            
            # Train exit predictor
            self._train_exit_predictor(training_data)
            
            # Update last trained time
            self.last_trained = datetime.now()
            
            # Save models
            self._save_models()
            
            self.logger.info("Model retraining completed")
            
        except Exception as e:
            self.logger.error(f"Failed to retrain models: {e}")
    
    def _prepare_training_data(self) -> List[Dict[str, Any]]:
        """Prepare training data from historical trades."""
        try:
            training_data = []
            
            for trade in self.historical_trades:
                # Extract features from trade
                features = self._extract_trade_features(trade)
                
                if features:
                    training_data.append(features)
            
            return training_data
            
        except Exception as e:
            self.logger.error(f"Failed to prepare training data: {e}")
            return []
    
    def _extract_trade_features(self, trade: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Extract features from a trade."""
        try:
            features = {}
            
            # Basic trade features
            features['strategy'] = trade.get('strategy', '')
            features['direction'] = trade.get('direction', '')
            features['option_type'] = trade.get('option_type', '')
            features['confidence_score'] = trade.get('confidence_score', 0)
            features['entry_price'] = trade.get('entry_price', 0)
            features['quantity'] = trade.get('quantity', 0)
            
            # Time features
            entry_time = trade.get('entry_time')
            if entry_time:
                entry_dt = pd.to_datetime(entry_time)
                features['hour'] = entry_dt.hour
                features['day_of_week'] = entry_dt.dayofweek
                features['month'] = entry_dt.month
            
            # Market features (if available)
            if 'market_data' in trade:
                market_data = trade['market_data']
                features.update({
                    'vix': market_data.get('vix', 15),
                    'pcr': market_data.get('pcr', 1.0),
                    'spot': market_data.get('spot', 20000),
                    'regime': market_data.get('regime', 'unknown')
                })
            
            # Signal features
            signals = trade.get('signals_used', [])
            features['signal_count'] = len(signals)
            features['has_orb'] = 'orb_breakout' in signals
            features['has_oi'] = 'oi_direction_confirm' in signals
            features['has_vwap'] = 'vwap_bounce' in signals
            features['has_supertrend'] = 'supertrend_flip' in signals
            
            # Target variables
            pnl = trade.get('pnl', 0)
            features['pnl'] = pnl
            features['is_profitable'] = pnl > 0
            features['pnl_pct'] = (pnl / trade.get('entry_price', 1)) * 100
            
            # Position size optimization target
            features['optimal_size'] = self._calculate_optimal_size(trade)
            
            # Exit prediction target
            features['exit_type'] = trade.get('exit_reason', 'unknown')
            features['exit_time_minutes'] = self._calculate_exit_time(trade)
            
            return features
            
        except Exception as e:
            self.logger.error(f"Failed to extract trade features: {e}")
            return None
    
    def _calculate_optimal_size(self, trade: Dict[str, Any]) -> int:
        """Calculate optimal position size based on trade outcome."""
        try:
            pnl = trade.get('pnl', 0)
            quantity = trade.get('quantity', 75)
            
            if quantity == 0:
                return 1
            
            # Simple optimization: if profitable, suggest same or larger size
            # if losing, suggest smaller size
            pnl_per_lot = pnl / (quantity // 75)
            
            if pnl_per_lot > 100:  # Profitable per lot
                return min(3, quantity // 75 + 1)  # Suggest larger size
            elif pnl_per_lot < -100:  # Loss per lot
                return max(1, quantity // 75 - 1)  # Suggest smaller size
            else:
                return quantity // 75  # Keep same size
                
        except Exception as e:
            self.logger.error(f"Failed to calculate optimal size: {e}")
            return 1
    
    def _calculate_exit_time(self, trade: Dict[str, Any]) -> int:
        """Calculate exit time in minutes."""
        try:
            entry_time = pd.to_datetime(trade.get('entry_time'))
            exit_time = pd.to_datetime(trade.get('exit_time'))
            
            if entry_time and exit_time:
                return int((exit_time - entry_time).total_seconds() / 60)
            
            return 60  # Default 1 hour
            
        except Exception as e:
            self.logger.error(f"Failed to calculate exit time: {e}")
            return 60
    
    def _train_strategy_selector(self, training_data: List[Dict[str, Any]]) -> None:
        """Train strategy selection model."""
        try:
            df = pd.DataFrame(training_data)
            
            # Prepare features
            feature_columns = [
                'hour', 'day_of_week', 'vix', 'pcr', 'regime',
                'signal_count', 'has_orb', 'has_oi', 'has_vwap', 'has_supertrend'
            ]
            
            # Encode categorical variables
            df_encoded = pd.get_dummies(df, columns=['strategy', 'direction', 'option_type', 'regime'])
            
            # Prepare X and y
            X = df_encoded.drop(columns=['is_profitable', 'pnl', 'pnl_pct', 'optimal_size', 'exit_type', 'exit_time_minutes'])
            y = df_encoded['is_profitable']
            
            # Split data
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            
            # Scale features
            self.scaler = StandardScaler()
            X_train_scaled = self.scaler.fit_transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # Train model
            self.strategy_selector = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42,
                n_jobs=-1
            )
            
            self.strategy_selector.fit(X_train_scaled, y_train)
            
            # Evaluate
            y_pred = self.strategy_selector.predict(X_test_scaled)
            accuracy = accuracy_score(y_test, y_pred)
            
            self.logger.info(f"Strategy selector trained with accuracy: {accuracy:.3f}")
            
        except Exception as e:
            self.logger.error(f"Failed to train strategy selector: {e}")
    
    def _train_position_sizer(self, training_data: List[Dict[str, Any]]) -> None:
        """Train position sizing model."""
        try:
            df = pd.DataFrame(training_data)
            
            # Prepare features
            feature_columns = [
                'confidence_score', 'vix', 'pcr', 'regime',
                'signal_count', 'has_orb', 'has_oi', 'has_vwap', 'has_supertrend'
            ]
            
            # Encode categorical variables
            df_encoded = pd.get_dummies(df, columns=['strategy', 'direction', 'option_type', 'regime'])
            
            # Prepare X and y
            X = df_encoded.drop(columns=['is_profitable', 'pnl', 'pnl_pct', 'optimal_size', 'exit_type', 'exit_time_minutes'])
            y = df_encoded['optimal_size']
            
            # Split data
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            
            # Scale features
            X_train_scaled = self.scaler.transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # Train model
            self.position_sizer = RandomForestRegressor(
                n_estimators=100,
                max_depth=10,
                random_state=42,
                n_jobs=-1
            )
            
            self.position_sizer.fit(X_train_scaled, y_train)
            
            # Evaluate
            y_pred = self.position_sizer.predict(X_test_scaled)
            mse = mean_squared_error(y_test, y_pred)
            
            self.logger.info(f"Position sizer trained with MSE: {mse:.3f}")
            
        except Exception as e:
            self.logger.error(f"Failed to train position sizer: {e}")
    
    def _train_exit_predictor(self, training_data: List[Dict[str, Any]]) -> None:
        """Train exit prediction model."""
        try:
            df = pd.DataFrame(training_data)
            
            # Prepare features
            feature_columns = [
                'hour', 'confidence_score', 'vix', 'pcr', 'regime',
                'signal_count', 'has_orb', 'has_oi', 'has_vwap', 'has_supertrend'
            ]
            
            # Encode categorical variables
            df_encoded = pd.get_dummies(df, columns=['strategy', 'direction', 'option_type', 'regime'])
            
            # Prepare X and y
            X = df_encoded.drop(columns=['is_profitable', 'pnl', 'pnl_pct', 'optimal_size', 'exit_type', 'exit_time_minutes'])
            y = df_encoded['exit_type']
            
            # Filter to common exit types
            common_exits = ['target_hit', 'stop_loss', 'time_exit']
            y = y[y.isin(common_exits)]
            X = X.loc[y.index]
            
            if len(X) < 50:
                self.logger.warning("Insufficient exit data for training")
                return
            
            # Split data
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            
            # Scale features
            X_train_scaled = self.scaler.transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # Train model
            self.exit_predictor = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42,
                n_jobs=-1
            )
            
            self.exit_predictor.fit(X_train_scaled, y_train)
            
            # Evaluate
            y_pred = self.exit_predictor.predict(X_test_scaled)
            accuracy = accuracy_score(y_test, y_pred)
            
            self.logger.info(f"Exit predictor trained with accuracy: {accuracy:.3f}")
            
        except Exception as e:
            self.logger.error(f"Failed to train exit predictor: {e}")
    
    def predict_best_strategy(self, market_data: Dict[str, Any], 
                            available_strategies: List[str]) -> Optional[str]:
        """Predict best strategy for current market conditions."""
        try:
            if not self.strategy_selector or not self.scaler:
                return None
            
            # Extract features
            features = self._extract_market_features(market_data)
            
            if not features:
                return None
            
            # Prepare features for prediction
            feature_df = pd.DataFrame([features])
            feature_encoded = pd.get_dummies(feature_df, columns=['regime'])
            
            # Align with training features
            expected_features = self.strategy_selector.feature_names_in_
            for feature in expected_features:
                if feature not in feature_encoded.columns:
                    feature_encoded[feature] = 0
            
            X = feature_encoded[expected_features]
            X_scaled = self.scaler.transform(X)
            
            # Predict
            probabilities = self.strategy_selector.predict_proba(X_scaled)[0]
            
            # Map to strategies
            strategy_scores = {}
            for i, strategy in enumerate(self.strategy_selector.classes_):
                if strategy in available_strategies:
                    strategy_scores[strategy] = probabilities[i]
            
            if strategy_scores:
                return max(strategy_scores, key=strategy_scores.get)
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to predict best strategy: {e}")
            return None
    
    def _extract_market_features(self, market_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Extract features from market data."""
        try:
            features = {}
            
            # Time features
            current_time = market_data.get('timestamp', datetime.now())
            features['hour'] = current_time.hour
            features['day_of_week'] = current_time.weekday()
            features['month'] = current_time.month
            
            # Market features
            features['vix'] = market_data.get('vix', 15)
            features['pcr'] = market_data.get('pcr', 1.0)
            features['spot'] = market_data.get('spot', 20000)
            features['regime'] = market_data.get('regime', 'unknown')
            
            # Signal features (would be extracted from actual signals)
            features['signal_count'] = 3  # Placeholder
            features['has_orb'] = True  # Placeholder
            features['has_oi'] = True  # Placeholder
            features['has_vwap'] = True  # Placeholder
            features['has_supertrend'] = True  # Placeholder
            
            return features
            
        except Exception as e:
            self.logger.error(f"Failed to extract market features: {e}")
            return None
    
    def predict_optimal_size(self, trade_setup: Dict[str, Any], market_data: Dict[str, Any]) -> int:
        """Predict optimal position size."""
        try:
            if not self.position_sizer or not self.scaler:
                return 1
            
            # Combine trade and market features
            features = self._extract_trade_features(trade_setup)
            market_features = self._extract_market_features(market_data)
            
            if not features or not market_features:
                return 1
            
            # Combine features
            combined_features = {**features, **market_features}
            
            # Prepare for prediction
            feature_df = pd.DataFrame([combined_features])
            feature_encoded = pd.get_dummies(feature_df, columns=['regime'])
            
            # Align with training features
            expected_features = self.position_sizer.feature_names_in_
            for feature in expected_features:
                if feature not in feature_encoded.columns:
                    feature_encoded[feature] = 0
            
            X = feature_encoded[expected_features]
            X_scaled = self.scaler.transform(X)
            
            # Predict
            predicted_size = self.position_sizer.predict(X_scaled)[0]
            
            # Ensure valid size (1-3 lots)
            optimal_size = max(1, min(3, int(round(predicted_size))))
            
            return optimal_size
            
        except Exception as e:
            self.logger.error(f"Failed to predict optimal size: {e}")
            return 1
    
    def predict_exit_type(self, trade: Dict[str, Any], market_data: Dict[str, Any]) -> Optional[str]:
        """Predict exit type for current position."""
        try:
            if not self.exit_predictor or not self.scaler:
                return None
            
            # Combine trade and market features
            features = self._extract_trade_features(trade)
            market_features = self._extract_market_features(market_data)
            
            if not features or not market_features:
                return None
            
            # Combine features
            combined_features = {**features, **market_features}
            
            # Prepare for prediction
            feature_df = pd.DataFrame([combined_features])
            feature_encoded = pd.get_dummies(feature_df, columns=['regime'])
            
            # Align with training features
            expected_features = self.exit_predictor.feature_names_in_
            for feature in expected_features:
                if feature not in feature_encoded.columns:
                    feature_encoded[feature] = 0
            
            X = feature_encoded[expected_features]
            X_scaled = self.scaler.transform(X)
            
            # Predict
            predicted_exit = self.exit_predictor.predict(X_scaled)[0]
            
            return predicted_exit
            
        except Exception as e:
            self.logger.error(f"Failed to predict exit type: {e}")
            return None
    
    def get_learning_insights(self) -> Dict[str, Any]:
        """Get insights from learning models."""
        try:
            insights = {
                'model_status': {
                    'strategy_selector_trained': self.strategy_selector is not None,
                    'position_sizer_trained': self.position_sizer is not None,
                    'exit_predictor_trained': self.exit_predictor is not None,
                    'last_trained': self.last_trained,
                    'total_trades_analyzed': len(self.historical_trades)
                },
                'performance_patterns': self._analyze_performance_patterns(),
                'adaptation_history': self.adaptation_history[-10:],  # Last 10 adaptations
                'recommendations': self._generate_learning_recommendations()
            }
            
            return insights
            
        except Exception as e:
            self.logger.error(f"Failed to get learning insights: {e}")
            return {}
    
    def _analyze_performance_patterns(self) -> Dict[str, Any]:
        """Analyze performance patterns from historical data."""
        try:
            if len(self.historical_trades) < 50:
                return {}
            
            df = pd.DataFrame(self.historical_trades)
            
            patterns = {}
            
            # Strategy performance
            if 'strategy' in df.columns:
                strategy_performance = df.groupby('strategy')['pnl'].agg(['mean', 'count', 'std'])
                patterns['best_strategy'] = strategy_performance['mean'].idxmax()
                patterns['worst_strategy'] = strategy_performance['mean'].idxmin()
            
            # Time-based patterns
            if 'entry_time' in df.columns:
                df['hour'] = pd.to_datetime(df['entry_time']).dt.hour
                hourly_performance = df.groupby('hour')['pnl'].mean()
                patterns['best_hour'] = hourly_performance.idxmax()
                patterns['worst_hour'] = hourly_performance.idxmin()
            
            # Confidence correlation
            if 'confidence_score' in df.columns:
                confidence_corr = df['confidence_score'].corr(df['pnl'])
                patterns['confidence_correlation'] = confidence_corr
            
            return patterns
            
        except Exception as e:
            self.logger.error(f"Failed to analyze performance patterns: {e}")
            return {}
    
    def _generate_learning_recommendations(self) -> List[str]:
        """Generate recommendations based on learning insights."""
        try:
            recommendations = []
            
            patterns = self._analyze_performance_patterns()
            
            if not patterns:
                return ["Insufficient data for recommendations"]
            
            # Strategy recommendations
            if 'best_strategy' in patterns:
                best = patterns['best_strategy']
                recommendations.append(f"Focus on {best} strategy (best performer)")
            
            if 'worst_strategy' in patterns:
                worst = patterns['worst_strategy']
                recommendations.append(f"Review {worst} strategy (worst performer)")
            
            # Time-based recommendations
            if 'best_hour' in patterns:
                best_hour = patterns['best_hour']
                recommendations.append(f"Increase trading activity around {best_hour}:00")
            
            if 'worst_hour' in patterns:
                worst_hour = patterns['worst_hour']
                recommendations.append(f"Reduce trading activity around {worst_hour}:00")
            
            # Confidence recommendations
            if 'confidence_correlation' in patterns:
                corr = patterns['confidence_correlation']
                if corr > 0.3:
                    recommendations.append("High confidence score correlation - trust confidence scoring")
                elif corr < -0.3:
                    recommendations.append("Low confidence score correlation - review confidence calculation")
            
            return recommendations
            
        except Exception as e:
            self.logger.error(f"Failed to generate recommendations: {e}")
            return []
    
    def _save_models(self) -> None:
        """Save trained models to disk."""
        try:
            import os
            os.makedirs(self.model_save_path, exist_ok=True)
            
            models_data = {
                'strategy_selector': self.strategy_selector,
                'position_sizer': self.position_sizer,
                'exit_predictor': self.exit_predictor,
                'scaler': self.scaler,
                'last_trained': self.last_trained,
                'trades_analyzed': len(self.historical_trades)
            }
            
            filename = f"{self.model_save_path}/learning_models.pkl"
            with open(filename, 'wb') as f:
                pickle.dump(models_data, f)
            
            self.logger.info(f"Learning models saved to {filename}")
            
        except Exception as e:
            self.logger.error(f"Failed to save models: {e}")
    
    def load_models(self) -> bool:
        """Load trained models from disk."""
        try:
            filename = f"{self.model_save_path}/learning_models.pkl"
            
            with open(filename, 'rb') as f:
                models_data = pickle.load(f)
            
            self.strategy_selector = models_data.get('strategy_selector')
            self.position_sizer = models_data.get('position_sizer')
            self.exit_predictor = models_data.get('exit_predictor')
            self.scaler = models_data.get('scaler')
            self.last_trained = models_data.get('last_trained')
            
            self.logger.info(f"Learning models loaded from {filename}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to load models: {e}")
            return False
    
    def toggle_learning(self, active: bool) -> None:
        """Toggle learning on/off."""
        self.learning_active = active
        self.logger.info(f"Self-learning {'enabled' if active else 'disabled'}")
