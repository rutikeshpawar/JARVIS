import sys;sys.path.insert(0,'.')
from datetime import datetime
from backtesting.backtest_engine import BacktestEngine
from utils.config_loader import config
from collections import Counter, defaultdict

e = BacktestEngine(config)
r = e.run_backtest(datetime(2024,4,1), datetime(2024,9,30))

print(f'6-MONTH: {r.total_trades}t | WR:{r.win_rate:.1f}% | PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%) | PF:{r.profit_factor:.2f}')
print(f'Capital: 30000 -> {r.final_capital:.0f}')
print()

sc = Counter(t.strategy for t in r.trades)
for s,c in sc.most_common():
    w = sum(1 for t in r.trades if t.strategy==s and t.pnl>0)
    l = sum(1 for t in r.trades if t.strategy==s and t.pnl<=0)
    p = sum(t.pnl for t in r.trades if t.strategy==s)
    aw = sum(t.pnl for t in r.trades if t.strategy==s and t.pnl>0)/max(w,1)
    al = sum(t.pnl for t in r.trades if t.strategy==s and t.pnl<=0)/max(l,1)
    tw = sum(t.pnl for t in r.trades if t.strategy==s and t.pnl>0)
    tl = abs(sum(t.pnl for t in r.trades if t.strategy==s and t.pnl<=0))
    pf = tw/max(tl,1)
    print(f'{s}: {c}t | W:{w} L:{l} | WR:{w/c*100:.0f}% | PnL:{p:.0f} | AvgW:{aw:.0f} AvgL:{al:.0f} | PF:{pf:.2f}')

exits = Counter(t.exit_reason for t in r.trades)
print(f'\nExits: {dict(exits)}')

# Monthly breakdown
monthly = defaultdict(lambda:{'t':0,'p':0,'w':0})
for t in r.trades:
    m = str(t.timestamp)[:7]
    monthly[m]['t'] += 1
    monthly[m]['p'] += t.pnl
    if t.pnl > 0: monthly[m]['w'] += 1

print('\nMonthly:')
for m in sorted(monthly):
    d = monthly[m]
    wr = d['w']/d['t']*100 if d['t']>0 else 0
    print(f'  {m}: {d["t"]}t WR:{wr:.0f}% PnL:Rs{d["p"]:.0f}')
