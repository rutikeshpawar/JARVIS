import sys
sys.path.insert(0,'.')
from datetime import datetime
from backtesting.backtest_engine import BacktestEngine
from utils.config_loader import config
from collections import Counter, defaultdict

e = BacktestEngine(config)
r = e.run_backtest(datetime(2024,4,1), datetime(2024,9,30))
print(f'6-MONTH: {r.total_trades}t WR:{r.win_rate:.1f}% PnL:Rs{r.total_return:.0f} PF:{r.profit_factor:.2f}')
print(f'Capital: 30000 -> {r.final_capital:.0f}')
sc = Counter(t.strategy for t in r.trades)
for s,c in sc.most_common():
    w=sum(1 for t in r.trades if t.strategy==s and t.pnl>0)
    p=sum(t.pnl for t in r.trades if t.strategy==s)
    print(f'{s}: {c}t {w}w ({w/c*100:.0f}%) PnL:{p:.0f}')
exits = Counter(t.exit_reason for t in r.trades)
print(f'Exits: {dict(exits)}')
monthly=defaultdict(lambda:{'t':0,'p':0,'w':0})
for t in r.trades:
    m=str(t.timestamp)[:7];monthly[m]['t']+=1;monthly[m]['p']+=t.pnl;monthly[m]['w']+=(1 if t.pnl>0 else 0)
print()
for m in sorted(monthly):
    d=monthly[m];print(f'{m}: {d["t"]}t WR:{d["w"]/d["t"]*100:.0f}% PnL:Rs{d["p"]:.0f}')
