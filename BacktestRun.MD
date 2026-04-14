# 1 MONTH BACKTEST
cd d:\jarvis-omega-v2
python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter;e=BacktestEngine(config);r=e.run_backtest(datetime(2024,9,1),datetime(2024,9,30));print(f'1-MONTH Sep 2024: {r.total_trades}t | WR:{r.win_rate:.1f}%% | PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) | PF:{r.profit_factor:.2f}');[print(f'  {s}:{c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in Counter(t.strategy for t in r.trades).most_common()]"



# 6 MONTH BACKTESTING
cd d:\jarvis-omega-v2
python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter;e=BacktestEngine(config);r=e.run_backtest(datetime(2024,4,1),datetime(2024,9,30));print(f'6-MONTH Apr-Sep 2024: {r.total_trades}t | WR:{r.win_rate:.1f}%% | PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) | PF:{r.profit_factor:.2f}');[print(f'  {s}:{c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in Counter(t.strategy for t in r.trades).most_common()]"

# 1 year data
cd d:\jarvis-omega-v2
python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter;e=BacktestEngine(config);r=e.run_backtest(datetime(2024,1,1),datetime(2024,10,31));print(f'1-YEAR 2024: {r.total_trades}t | WR:{r.win_rate:.1f}%% | PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) | PF:{r.profit_factor:.2f}');[print(f'  {s}:{c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in Counter(t.strategy for t in r.trades).most_common()]"


# 2 year data
cd d:\jarvis-omega-v2
python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter;e=BacktestEngine(config);r=e.run_backtest(datetime(2023,1,1),datetime(2024,10,31));print(f'2-YEAR 2023-2024: {r.total_trades}t | WR:{r.win_rate:.1f}%% | PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) | PF:{r.profit_factor:.2f}');[print(f'  {s}:{c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in Counter(t.strategy for t in r.trades).most_common()]"


# 4 year data
cd d:\jarvis-omega-v2
python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter;import json;e=BacktestEngine(config);r=e.run_backtest(datetime(2021,1,1),datetime(2024,10,31));print(f'4-YEAR 2021-2024: {r.total_trades}t | WR:{r.win_rate:.1f}%% | PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) | PF:{r.profit_factor:.2f}');[print(f'  {s}:{c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in Counter(t.strategy for t in r.trades).most_common()];json.dump({'trades':r.total_trades,'pnl':round(r.total_return,2),'wr':round(r.win_rate,2),'pf':round(r.profit_factor,2)},open('output/4year_backtest.json','w'),indent=2)"
