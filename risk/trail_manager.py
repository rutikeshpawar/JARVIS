"""
Trail Manager for JARVIS Nifty 50 Options AI.

Manages T1/T2/T3 targets and trailing SL.
Same logic in backtest, paper, live.
"""
from typing import Dict, Any

from utils.logger import get_logger

logger = get_logger(__name__)


class TrailManager:
    """
    Manages T1/T2/T3 targets and trailing SL.
    Same logic in backtest, paper, live.
    """
    def __init__(self, entry_premium: float, strategy_config: Dict[str, Any]):
        self.entry = entry_premium
        self.highest = entry_premium
        self.current_sl = entry_premium * (1 - strategy_config['stop_loss']['max_sl_pct']/100)
        
        # Calculate targets from config
        t1 = strategy_config['exit']['t1_profit_pct'] / 100
        t2 = strategy_config['exit']['t2_profit_pct'] / 100
        t3 = strategy_config['exit']['t3_profit_pct'] / 100
        
        self.t1 = entry_premium * (1 + t1)
        self.t2 = entry_premium * (1 + t2)
        self.t3 = entry_premium * (1 + t3)
        self.targets_hit = []

    def update(self, current_premium: float) -> dict:
        """Update trail manager with current premium and return action."""
        try:
            self.highest = max(self.highest, current_premium)

            # SL hit
            if current_premium <= self.current_sl:
                return {
                    'action': 'FULL_EXIT', 
                    'reason': 'SL_HIT',
                    'exit_price': current_premium
                }

            # T1 hit - move SL to breakeven
            if 'T1' not in self.targets_hit and current_premium >= self.t1:
                self.targets_hit.append('T1')
                self.current_sl = self.entry  # breakeven
                return {
                    'action': 'PARTIAL_EXIT', 
                    'reason': 'T1_HIT',
                    'exit_pct': 40, 
                    'exit_price': current_premium,
                    'new_sl': self.current_sl
                }

            # T2 hit - trail at 60% of highest
            if 'T2' not in self.targets_hit and current_premium >= self.t2:
                self.targets_hit.append('T2')
                self.current_sl = self.highest * 0.85
                return {
                    'action': 'PARTIAL_EXIT', 
                    'reason': 'T2_HIT',
                    'exit_pct': 40, 
                    'exit_price': current_premium,
                    'new_sl': self.current_sl
                }

            # T3 hit - aggressive trail
            if 'T3' not in self.targets_hit and current_premium >= self.t3:
                self.targets_hit.append('T3')
                self.current_sl = self.highest * 0.90
                return {
                    'action': 'PARTIAL_EXIT', 
                    'reason': 'T3_HIT',
                    'exit_pct': 20, 
                    'exit_price': current_premium,
                    'new_sl': self.current_sl
                }

            # Update trail after T2
            if 'T2' in self.targets_hit:
                new_sl = self.highest * 0.90
                if new_sl > self.current_sl:
                    self.current_sl = new_sl

            return {
                'action': 'HOLD', 
                'current_sl': self.current_sl
            }
            
        except Exception as e:
            logger.error(f"Failed to update trail manager: {e}")
            return {
                'action': 'HOLD', 
                'current_sl': self.current_sl
            }

    def get_status(self) -> Dict[str, Any]:
        """Get current trail manager status."""
        return {
            'entry': self.entry,
            'highest': self.highest,
            'current_sl': self.current_sl,
            't1': self.t1,
            't2': self.t2,
            't3': self.t3,
            'targets_hit': self.targets_hit,
            'unrealized_pnl': self.highest - self.entry,
            'pnl_pct': ((self.highest - self.entry) / self.entry) * 100
        }
