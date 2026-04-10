"""
Performance analytics for JARVIS Nifty 50 Options AI.

Analyzes trading performance and generates insights for improvement.
"""
from __future__ import annotations

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import json
from dataclasses import dataclass

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


@dataclass
class PerformanceMetrics:
    """Performance metrics data structure."""
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    profit_factor: float
    avg_trade: float
    avg_win: float
    avg_loss: float
    largest_win: float
    largest_loss: float
    max_consecutive_wins: int
    max_consecutive_losses: int
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    max_drawdown: float
    max_drawdown_duration: int
    recovery_factor: float
    kelly_criterion: float
    var_95: float
    var_99: float
    cvar_95: float


class PerformanceAnalytics:
    """Performance analytics engine."""
    
    def __init__(self, config_obj) -> None:
        self.config = config_obj
        self.logger = get_logger(__name__)
        
        # Analytics configuration
        self.analytics_config = self.config.get('analytics', {})
        self.lookback_days = self.analytics_config.get('lookback_days', 30)
        self.min_trades_for_analysis = self.analytics_config.get('min_trades_for_analysis', 10)
    
    def analyze_trades(self, trades: List[Dict[str, Any]]) -> PerformanceMetrics:
        """
        Analyze trading performance from trade list.
        
        Args:
            trades: List of trade dictionaries
        
        Returns:
            Performance metrics
        """
        try:
            if len(trades) < self.min_trades_for_analysis:
                self.logger.warning(f"Insufficient trades for analysis: {len(trades)} < {self.min_trades_for_analysis}")
                return self._empty_metrics()
            
            # Convert to DataFrame
            df = pd.DataFrame(trades)
            
            # Ensure required columns
            required_columns = ['pnl', 'timestamp', 'entry_time', 'exit_time']
            for col in required_columns:
                if col not in df.columns:
                    self.logger.error(f"Missing required column: {col}")
                    return self._empty_metrics()
            
            # Convert timestamps
            df['entry_time'] = pd.to_datetime(df['entry_time'])
            df['exit_time'] = pd.to_datetime(df['exit_time'])
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            
            # Sort by entry time
            df = df.sort_values('entry_time')
            
            # Calculate basic metrics
            total_trades = len(df)
            winning_trades = len(df[df['pnl'] > 0])
            losing_trades = total_trades - winning_trades
            win_rate = (winning_trades / total_trades) * 100
            
            # P&L metrics
            winning_pnl = df[df['pnl'] > 0]['pnl']
            losing_pnl = df[df['pnl'] < 0]['pnl']
            
            avg_trade = df['pnl'].mean()
            avg_win = winning_pnl.mean() if len(winning_pnl) > 0 else 0
            avg_loss = losing_pnl.mean() if len(losing_pnl) > 0 else 0
            largest_win = winning_pnl.max() if len(winning_pnl) > 0 else 0
            largest_loss = losing_pnl.min() if len(losing_pnl) > 0 else 0
            
            # Profit factor
            total_wins = winning_pnl.sum() if len(winning_pnl) > 0 else 0
            total_losses = abs(losing_pnl.sum()) if len(losing_pnl) > 0 else 0
            profit_factor = total_wins / total_losses if total_losses > 0 else float('inf')
            
            # Consecutive wins/losses
            max_consecutive_wins = self._calculate_max_consecutive(df, 'pnl', lambda x: x > 0)
            max_consecutive_losses = self._calculate_max_consecutive(df, 'pnl', lambda x: x < 0)
            
            # Risk metrics
            sharpe_ratio = self._calculate_sharpe_ratio(df)
            sortino_ratio = self._calculate_sortino_ratio(df)
            calmar_ratio = self._calculate_calmar_ratio(df)
            
            # Drawdown analysis
            max_drawdown, max_drawdown_duration = self._calculate_drawdown(df)
            recovery_factor = self._calculate_recovery_factor(df, max_drawdown)
            
            # Kelly criterion
            kelly_criterion = self._calculate_kelly_criterion(df)
            
            # VaR calculations
            var_95, var_99, cvar_95 = self._calculate_var(df)
            
            return PerformanceMetrics(
                total_trades=total_trades,
                winning_trades=winning_trades,
                losing_trades=losing_trades,
                win_rate=win_rate,
                profit_factor=profit_factor,
                avg_trade=avg_trade,
                avg_win=avg_win,
                avg_loss=avg_loss,
                largest_win=largest_win,
                largest_loss=largest_loss,
                max_consecutive_wins=max_consecutive_wins,
                max_consecutive_losses=max_consecutive_losses,
                sharpe_ratio=sharpe_ratio,
                sortino_ratio=sortino_ratio,
                calmar_ratio=calmar_ratio,
                max_drawdown=max_drawdown,
                max_drawdown_duration=max_drawdown_duration,
                recovery_factor=recovery_factor,
                kelly_criterion=kelly_criterion,
                var_95=var_95,
                var_99=var_99,
                cvar_95=cvar_95
            )
            
        except Exception as e:
            self.logger.error(f"Failed to analyze trades: {e}")
            return self._empty_metrics()
    
    def _empty_metrics(self) -> PerformanceMetrics:
        """Return empty performance metrics."""
        return PerformanceMetrics(
            total_trades=0, winning_trades=0, losing_trades=0, win_rate=0,
            profit_factor=0, avg_trade=0, avg_win=0, avg_loss=0,
            largest_win=0, largest_loss=0, max_consecutive_wins=0,
            max_consecutive_losses=0, sharpe_ratio=0, sortino_ratio=0,
            calmar_ratio=0, max_drawdown=0, max_drawdown_duration=0,
            recovery_factor=0, kelly_criterion=0, var_95=0, var_99=0, cvar_95=0
        )
    
    def _calculate_max_consecutive(self, df: pd.DataFrame, column: str, condition) -> int:
        """Calculate maximum consecutive occurrences of a condition."""
        try:
            consecutive = 0
            max_consecutive = 0
            
            for value in df[column]:
                if condition(value):
                    consecutive += 1
                    max_consecutive = max(max_consecutive, consecutive)
                else:
                    consecutive = 0
            
            return max_consecutive
            
        except Exception as e:
            self.logger.error(f"Failed to calculate consecutive: {e}")
            return 0
    
    def _calculate_sharpe_ratio(self, df: pd.DataFrame, risk_free_rate: float = 0.06) -> float:
        """Calculate Sharpe ratio."""
        try:
            # Calculate daily returns
            df['daily_return'] = df['pnl'] / 100000  # Assuming 1L capital
            
            if len(df) < 2:
                return 0
            
            excess_returns = df['daily_return'] - (risk_free_rate / 252)
            
            if excess_returns.std() == 0:
                return 0
            
            sharpe = (excess_returns.mean() / excess_returns.std()) * np.sqrt(252)
            return sharpe
            
        except Exception as e:
            self.logger.error(f"Failed to calculate Sharpe ratio: {e}")
            return 0
    
    def _calculate_sortino_ratio(self, df: pd.DataFrame, risk_free_rate: float = 0.06) -> float:
        """Calculate Sortino ratio (downside deviation only)."""
        try:
            df['daily_return'] = df['pnl'] / 100000
            excess_returns = df['daily_return'] - (risk_free_rate / 252)
            
            # Downside deviation
            downside_returns = excess_returns[excess_returns < 0]
            
            if len(downside_returns) == 0:
                return 0
            
            downside_deviation = downside_returns.std()
            
            if downside_deviation == 0:
                return 0
            
            sortino = (excess_returns.mean() / downside_deviation) * np.sqrt(252)
            return sortino
            
        except Exception as e:
            self.logger.error(f"Failed to calculate Sortino ratio: {e}")
            return 0
    
    def _calculate_calmar_ratio(self, df: pd.DataFrame) -> float:
        """Calculate Calmar ratio (annual return / max drawdown)."""
        try:
            # Calculate total return
            total_pnl = df['pnl'].sum()
            initial_capital = 100000  # Assuming 1L capital
            total_return = total_pnl / initial_capital
            
            # Calculate annualized return
            if len(df) < 2:
                return 0
            
            days = (df['exit_time'].max() - df['entry_time'].min()).days
            if days <= 0:
                return 0
            
            annualized_return = (1 + total_return) ** (365 / days) - 1
            
            # Calculate max drawdown
            max_drawdown, _ = self._calculate_drawdown(df)
            
            if max_drawdown == 0:
                return 0
            
            calmar = annualized_return / max_drawdown
            return calmar
            
        except Exception as e:
            self.logger.error(f"Failed to calculate Calmar ratio: {e}")
            return 0
    
    def _calculate_drawdown(self, df: pd.DataFrame) -> Tuple[float, int]:
        """Calculate maximum drawdown and duration."""
        try:
            # Calculate cumulative P&L
            df['cumulative_pnl'] = df['pnl'].cumsum()
            
            # Calculate running peak
            df['peak'] = df['cumulative_pnl'].cummax()
            
            # Calculate drawdown
            df['drawdown'] = df['cumulative_pnl'] - df['peak']
            
            # Maximum drawdown
            max_drawdown = df['drawdown'].min()
            
            # Drawdown duration
            in_drawdown = False
            drawdown_start = None
            max_duration = 0
            
            for i, (_, row) in enumerate(df.iterrows()):
                if row['drawdown'] < 0 and not in_drawdown:
                    in_drawdown = True
                    drawdown_start = i
                elif row['drawdown'] >= 0 and in_drawdown:
                    in_drawdown = False
                    if drawdown_start is not None:
                        duration = i - drawdown_start
                        max_duration = max(max_duration, duration)
            
            # Handle case where we end in drawdown
            if in_drawdown and drawdown_start is not None:
                duration = len(df) - drawdown_start
                max_duration = max(max_duration, duration)
            
            return abs(max_drawdown), max_duration
            
        except Exception as e:
            self.logger.error(f"Failed to calculate drawdown: {e}")
            return 0, 0
    
    def _calculate_recovery_factor(self, df: pd.DataFrame, max_drawdown: float) -> float:
        """Calculate recovery factor (max drawdown / average drawdown)."""
        try:
            if max_drawdown == 0:
                return 0
            
            # Calculate all drawdowns
            df['cumulative_pnl'] = df['pnl'].cumsum()
            df['peak'] = df['cumulative_pnl'].cummax()
            df['drawdown'] = df['cumulative_pnl'] - df['peak']
            
            drawdowns = df[df['drawdown'] < 0]['drawdown']
            
            if len(drawdowns) == 0:
                return 0
            
            avg_drawdown = abs(drawdowns.mean())
            
            if avg_drawdown == 0:
                return 0
            
            recovery_factor = max_drawdown / avg_drawdown
            return recovery_factor
            
        except Exception as e:
            self.logger.error(f"Failed to calculate recovery factor: {e}")
            return 0
    
    def _calculate_kelly_criterion(self, df: pd.DataFrame) -> float:
        """Calculate Kelly criterion for optimal position sizing."""
        try:
            winning_trades = df[df['pnl'] > 0]
            losing_trades = df[df['pnl'] < 0]
            
            if len(winning_trades) == 0 or len(losing_trades) == 0:
                return 0
            
            # Calculate win probability and average win/loss
            win_prob = len(winning_trades) / len(df)
            avg_win = winning_trades['pnl'].mean()
            avg_loss = abs(losing_trades['pnl'].mean())
            
            # Kelly fraction
            kelly = win_prob - ((1 - win_prob) * (avg_loss / avg_win))
            
            # Conservative Kelly (half Kelly)
            kelly_fraction = kelly / 2
            
            return max(0, min(1, kelly_fraction))
            
        except Exception as e:
            self.logger.error(f"Failed to calculate Kelly criterion: {e}")
            return 0
    
    def _calculate_var(self, df: pd.DataFrame) -> Tuple[float, float, float]:
        """Calculate Value at Risk (VaR) and Conditional VaR."""
        try:
            # Calculate daily returns
            df['daily_return'] = df['pnl'] / 100000  # Assuming 1L capital
            
            if len(df) < 2:
                return 0, 0, 0
            
            # VaR calculations
            var_95 = np.percentile(df['daily_return'], 5)
            var_99 = np.percentile(df['daily_return'], 1)
            
            # Conditional VaR (average return in worst 5% cases)
            worst_5_percent = df['daily_return'].quantile(0.05)
            cvar_95 = df[df['daily_return'] <= worst_5_percent]['daily_return'].mean()
            
            return var_95, var_99, cvar_95
            
        except Exception as e:
            self.logger.error(f"Failed to calculate VaR: {e}")
            return 0, 0, 0
    
    def analyze_strategy_performance(self, trades: List[Dict[str, Any]], 
                                 strategy: str = None) -> Dict[str, Any]:
        """
        Analyze performance by strategy.
        
        Args:
            trades: List of trade dictionaries
            strategy: Optional strategy name to filter
        
        Returns:
            Strategy performance analysis
        """
        try:
            # Filter by strategy if specified
            if strategy:
                trades = [t for t in trades if t.get('strategy') == strategy]
            
            if len(trades) < self.min_trades_for_analysis:
                return {'error': f'Insufficient trades: {len(trades)}'}
            
            # Convert to DataFrame
            df = pd.DataFrame(trades)
            
            # Basic stats
            analysis = {
                'strategy': strategy or 'All',
                'total_trades': len(df),
                'win_rate': (len(df[df['pnl'] > 0]) / len(df)) * 100,
                'total_pnl': df['pnl'].sum(),
                'avg_pnl': df['pnl'].mean(),
                'std_pnl': df['pnl'].std(),
                'sharpe_ratio': self._calculate_sharpe_ratio(df)
            }
            
            # Performance by direction
            if 'direction' in df.columns:
                for direction in ['bullish', 'bearish']:
                    direction_trades = df[df['direction'] == direction]
                    if len(direction_trades) > 0:
                        analysis[f'{direction}_trades'] = len(direction_trades)
                        analysis[f'{direction}_win_rate'] = (len(direction_trades[direction_trades['pnl'] > 0]) / len(direction_trades)) * 100
                        analysis[f'{direction}_avg_pnl'] = direction_trades['pnl'].mean()
            
            # Performance by month
            if 'entry_time' in df.columns:
                df['month'] = pd.to_datetime(df['entry_time']).dt.to_period('M')
                monthly_performance = df.groupby('month')['pnl'].agg(['sum', 'count', 'mean'])
                analysis['monthly_performance'] = monthly_performance.to_dict()
            
            # Performance by confidence score
            if 'confidence_score' in df.columns:
                confidence_bins = pd.cut(df['confidence_score'], bins=[0, 60, 75, 90, 100], labels=['Low', 'Medium', 'High', 'Very High'])
                confidence_performance = df.groupby(confidence_bins)['pnl'].agg(['mean', 'count'])
                analysis['confidence_performance'] = confidence_performance.to_dict()
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Failed to analyze strategy performance: {e}")
            return {'error': str(e)}
    
    def generate_performance_report(self, trades: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Generate comprehensive performance report.
        
        Args:
            trades: List of trade dictionaries
        
        Returns:
            Performance report
        """
        try:
            # Overall metrics
            metrics = self.analyze_trades(trades)
            
            # Strategy breakdown
            strategies = list(set(t.get('strategy', 'Unknown') for t in trades))
            strategy_analysis = {}
            
            for strategy in strategies:
                strategy_analysis[strategy] = self.analyze_strategy_performance(trades, strategy)
            
            # Time series analysis
            time_analysis = self._analyze_time_patterns(trades)
            
            # Risk analysis
            risk_analysis = self._analyze_risk_patterns(trades)
            
            # Recommendations
            recommendations = self._generate_recommendations(metrics, strategy_analysis)
            
            report = {
                'summary': {
                    'total_trades': metrics.total_trades,
                    'total_pnl': sum(t.get('pnl', 0) for t in trades),
                    'win_rate': metrics.win_rate,
                    'sharpe_ratio': metrics.sharpe_ratio,
                    'max_drawdown': metrics.max_drawdown,
                    'profit_factor': metrics.profit_factor,
                    'analysis_period': {
                        'start_date': min(t.get('entry_time', datetime.now()) for t in trades),
                        'end_date': max(t.get('exit_time', datetime.now()) for t in trades),
                        'total_days': len(set(t.get('entry_time', datetime.now()).date() for t in trades))
                    }
                },
                'detailed_metrics': metrics,
                'strategy_breakdown': strategy_analysis,
                'time_analysis': time_analysis,
                'risk_analysis': risk_analysis,
                'recommendations': recommendations,
                'generated_at': datetime.now().isoformat()
            }
            
            return report
            
        except Exception as e:
            self.logger.error(f"Failed to generate performance report: {e}")
            return {'error': str(e)}
    
    def _analyze_time_patterns(self, trades: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze time-based patterns."""
        try:
            df = pd.DataFrame(trades)
            
            if 'entry_time' not in df.columns:
                return {}
            
            df['entry_time'] = pd.to_datetime(df['entry_time'])
            
            # Hour of day analysis
            df['hour'] = df['entry_time'].dt.hour
            hourly_performance = df.groupby('hour')['pnl'].agg(['mean', 'count'])
            
            # Day of week analysis
            df['day_of_week'] = df['entry_time'].dt.day_name()
            weekly_performance = df.groupby('day_of_week')['pnl'].agg(['mean', 'count'])
            
            # Monthly analysis
            df['month'] = df['entry_time'].dt.to_period('M')
            monthly_performance = df.groupby('month')['pnl'].agg(['sum', 'count', 'mean'])
            
            return {
                'hourly_performance': hourly_performance.to_dict(),
                'weekly_performance': weekly_performance.to_dict(),
                'monthly_performance': monthly_performance.to_dict()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to analyze time patterns: {e}")
            return {}
    
    def _analyze_risk_patterns(self, trades: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze risk patterns."""
        try:
            df = pd.DataFrame(trades)
            
            if 'pnl' not in df.columns:
                return {}
            
            # Loss distribution
            losses = df[df['pnl'] < 0]['pnl']
            
            # Consecutive losses analysis
            consecutive_losses = self._analyze_consecutive_losses(df)
            
            # Loss clustering
            loss_clustering = self._analyze_loss_clustering(df)
            
            return {
                'loss_distribution': {
                    'avg_loss': losses.mean() if len(losses) > 0 else 0,
                    'median_loss': losses.median() if len(losses) > 0 else 0,
                    'std_loss': losses.std() if len(losses) > 0 else 0,
                    'max_loss': losses.min() if len(losses) > 0 else 0
                },
                'consecutive_losses': consecutive_losses,
                'loss_clustering': loss_clustering
            }
            
        except Exception as e:
            self.logger.error(f"Failed to analyze risk patterns: {e}")
            return {}
    
    def _analyze_consecutive_losses(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze consecutive losses."""
        try:
            df['is_loss'] = df['pnl'] < 0
            
            consecutive_losses = []
            current_streak = 0
            max_streak = 0
            
            for is_loss in df['is_loss']:
                if is_loss:
                    current_streak += 1
                    max_streak = max(max_streak, current_streak)
                else:
                    if current_streak > 0:
                        consecutive_losses.append(current_streak)
                    current_streak = 0
            
            if current_streak > 0:
                consecutive_losses.append(current_streak)
            
            return {
                'max_consecutive_losses': max_streak,
                'avg_consecutive_losses': np.mean(consecutive_losses) if consecutive_losses else 0,
                'consecutive_losses_distribution': consecutive_losses
            }
            
        except Exception as e:
            self.logger.error(f"Failed to analyze consecutive losses: {e}")
            return {}
    
    def _analyze_loss_clustering(self, df: pd.DataFrame) -> Dict[str, Any]:
        """Analyze loss clustering patterns."""
        try:
            df['entry_time'] = pd.to_datetime(df['entry_time'])
            df['date'] = df['entry_time'].dt.date
            
            # Count losses per day
            daily_losses = df[df['pnl'] < 0].groupby('date').size()
            
            if len(daily_losses) == 0:
                return {}
            
            return {
                'avg_losses_per_day': daily_losses.mean(),
                'max_losses_per_day': daily_losses.max(),
                'days_with_losses': len(daily_losses),
                'loss_days_distribution': daily_losses.to_dict()
            }
            
        except Exception as e:
            self.logger.error(f"Failed to analyze loss clustering: {e}")
            return {}
    
    def _generate_recommendations(self, metrics: PerformanceMetrics, 
                               strategy_analysis: Dict[str, Any]) -> List[str]:
        """Generate improvement recommendations."""
        try:
            recommendations = []
            
            # Win rate recommendations
            if metrics.win_rate < 40:
                recommendations.append("Low win rate detected. Consider tightening entry criteria or improving signal quality.")
            elif metrics.win_rate > 70:
                recommendations.append("High win rate achieved. Consider increasing position size or frequency.")
            
            # Profit factor recommendations
            if metrics.profit_factor < 1.2:
                recommendations.append("Profit factor below 1.2. Focus on reducing losses or increasing win rate.")
            elif metrics.profit_factor > 2.5:
                recommendations.append("Excellent profit factor. System is performing well.")
            
            # Drawdown recommendations
            if metrics.max_drawdown > 0.15:
                recommendations.append("High drawdown detected. Implement stricter risk management.")
            
            # Sharpe ratio recommendations
            if metrics.sharpe_ratio < 0.5:
                recommendations.append("Low Sharpe ratio. Improve risk-adjusted returns.")
            elif metrics.sharpe_ratio > 1.5:
                recommendations.append("Excellent risk-adjusted returns.")
            
            # Consecutive losses
            if metrics.max_consecutive_losses > 3:
                recommendations.append("High consecutive losses. Consider circuit breaker rules.")
            
            # Strategy-specific recommendations
            for strategy, analysis in strategy_analysis.items():
                if 'error' not in analysis:
                    if analysis.get('win_rate', 0) < 35:
                        recommendations.append(f"{strategy} strategy underperforming. Review signal parameters.")
            
            return recommendations
            
        except Exception as e:
            self.logger.error(f"Failed to generate recommendations: {e}")
            return []
    
    def save_performance_report(self, report: Dict[str, Any], filename: str = None) -> bool:
        """Save performance report to file."""
        try:
            if filename is None:
                timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                filename = f"performance_report_{timestamp}.json"
            
            output_dir = self.config.get('output', {}).get('analytics', 'output/analytics')
            
            with open(f"{output_dir}/{filename}", 'w') as f:
                json.dump(report, f, indent=2, default=str)
            
            self.logger.info(f"Performance report saved to {filename}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save performance report: {e}")
            return False
