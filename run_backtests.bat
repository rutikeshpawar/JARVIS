@echo off
title JARVIS OMEGA — Backtest Runner
color 0A
cd /d "%~dp0"

echo.
echo  ╔══════════════════════════════════════════════╗
echo  ║   JARVIS OMEGA v2 — Backtest Runner          ║
echo  ╚══════════════════════════════════════════════╝
echo.
echo  Select backtest period:
echo.
echo   1. Quick Test (1 day — Oct 15, 2024)
echo   2. 1 Month (October 2024)
echo   3. 3 Months (Aug-Oct 2024)
echo   4. 6 Months (Apr-Sep 2024)
echo   5. 1 Year (Jan-Oct 2024)
echo   6. 2 Years (2023-2024)
echo   7. Full 4 Years (2021-2024)
echo   8. 4 Years CHUNKED (2021-2024) - Memory Safe
echo   9. Custom Period
echo   10. Exit
echo.
set /p choice="  Select [1-10]: "

if "%choice%"=="1" (
    echo.
    echo  Running 1-day test with enhanced analytics...
    echo  -------------------------------------------------
    python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter;e=BacktestEngine(config);r=e.run_backtest(datetime(2024,10,15),datetime(2024,10,15));print(f'Trades:{r.total_trades} WR:{r.win_rate:.1f}%% PnL:Rs{r.total_return:.0f} PF:{r.profit_factor:.2f}');print();print('=== TRADE-BY-TRADE LOG ===');[print(f'{t.entry_time.strftime(\"%%Y-%%m-%%d %%H:%%M\")} | {t.strategy[:12]:12} | {t.direction:8} | {t.strike:5} | {t.entry_price:8.2f} | {t.exit_price:8.2f} | {t.pnl:8.0f} | {t.exit_reason[:12]:12} | {t.entry_spot:5.0f} | {t.vix_at_entry:4.1f} | {t.confidence_score}') for t in r.trades];print();print('=== STRATEGY BREAKDOWN ===');[print(f'  {s}:{c}t PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in Counter(t.strategy for t in r.trades).most_common()]"
    echo  -------------------------------------------------
)

if "%choice%"=="2" (
    echo.
    echo  Running 1-month backtest with enhanced analytics [~3 min]...
    echo  -------------------------------------------------
    python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter,defaultdict;import json;e=BacktestEngine(config);r=e.run_backtest(datetime(2024,10,1),datetime(2024,10,31));print(f'1-MONTH Oct 2024');print(f'Trades:{r.total_trades} WR:{r.win_rate:.1f}%% PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) PF:{r.profit_factor:.2f}');print(f'Capital: 30000 -> {r.final_capital:.0f}');print();print('=== TRADE-BY-TRADE LOG (Last 10 trades) ===');[print(f'{t.entry_time.strftime(\"%%Y-%%m-%%d %%H:%%M\")} | {t.strategy[:12]:12} | {t.direction:8} | {t.strike:5} | {t.entry_price:8.2f} | {t.exit_price:8.2f} | {t.pnl:8.0f} | {t.exit_reason[:12]:12} | {t.entry_spot:5.0f} | {t.vix_at_entry:4.1f} | {t.confidence_score}') for t in r.trades[-10:]];print();sc=Counter(t.strategy for t in r.trades);print('=== STRATEGY BREAKDOWN ===');[print(f'{s}: {c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w ({sum(1 for t in r.trades if t.strategy==s and t.pnl>0)/c*100:.0f}%%) PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in sc.most_common()];print();exits=Counter(t.exit_reason for t in r.trades);print(f'Exits: {dict(exits)}');json.dump({'period':'Oct 2024','trades':r.total_trades,'pnl':round(r.total_return,2),'wr':round(r.win_rate,2),'pf':round(r.profit_factor,2)},open('output/backtest_1month.json','w'),indent=2,default=str);print('Saved to output/backtest_1month.json')"
    echo  -------------------------------------------------
)

if "%choice%"=="3" (
    echo.
    echo  Running 3-month backtest with enhanced analytics [~10 min]...
    echo  -------------------------------------------------
    python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter,defaultdict;import json;e=BacktestEngine(config);r=e.run_backtest(datetime(2024,8,1),datetime(2024,10,31));print(f'3-MONTH Aug-Oct 2024');print(f'Trades:{r.total_trades} WR:{r.win_rate:.1f}%% PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) PF:{r.profit_factor:.2f}');print(f'Capital: 30000 -> {r.final_capital:.0f}');print();print('=== TRADE-BY-TRADE LOG (Last 10 trades) ===');[print(f'{t.entry_time.strftime(\"%%Y-%%m-%%d %%H:%%M\")} | {t.strategy[:12]:12} | {t.direction:8} | {t.strike:5} | {t.entry_price:8.2f} | {t.exit_price:8.2f} | {t.pnl:8.0f} | {t.exit_reason[:12]:12} | {t.entry_spot:5.0f} | {t.vix_at_entry:4.1f} | {t.confidence_score}') for t in r.trades[-10:]];print();sc=Counter(t.strategy for t in r.trades);print('=== STRATEGY BREAKDOWN ===');[print(f'{s}: {c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in sc.most_common()];monthly=defaultdict(lambda:{'t':0,'p':0,'w':0});[monthly.__setitem__(str(t.timestamp)[:7],{'t':monthly[str(t.timestamp)[:7]]['t']+1,'p':monthly[str(t.timestamp)[:7]]['p']+t.pnl,'w':monthly[str(t.timestamp)[:7]]['w']+(1 if t.pnl>0 else 0)}) for t in r.trades];print();print('=== MONTHLY PERFORMANCE ===');[print(f'{m}: {d[\"t\"]}t WR:{d[\"w\"]/d[\"t\"]*100:.0f}%% PnL:Rs{d[\"p\"]:.0f}') for m,d in sorted(monthly.items())];json.dump({'period':'Aug-Oct 2024','trades':r.total_trades,'pnl':round(r.total_return,2),'wr':round(r.win_rate,2),'pf':round(r.profit_factor,2)},open('output/backtest_3month.json','w'),indent=2,default=str);print('Saved to output/backtest_3month.json')"
    echo  -------------------------------------------------
)

if "%choice%"=="4" (
    echo.
    echo  Running 6-month backtest with enhanced analytics [~20 min]...
    echo  -------------------------------------------------
    python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter,defaultdict;import json;e=BacktestEngine(config);r=e.run_backtest(datetime(2024,4,1),datetime(2024,9,30));print(f'6-MONTH Apr-Sep 2024');print(f'Trades:{r.total_trades} WR:{r.win_rate:.1f}%% PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) PF:{r.profit_factor:.2f}');print(f'Capital: 30000 -> {r.final_capital:.0f}');print();print('=== TRADE-BY-TRADE LOG (Last 10 trades) ===');[print(f'{t.entry_time.strftime(\"%%Y-%%m-%%d %%H:%%M\")} | {t.strategy[:12]:12} | {t.direction:8} | {t.strike:5} | {t.entry_price:8.2f} | {t.exit_price:8.2f} | {t.pnl:8.0f} | {t.exit_reason[:12]:12} | {t.entry_spot:5.0f} | {t.vix_at_entry:4.1f} | {t.confidence_score}') for t in r.trades[-10:]];print();sc=Counter(t.strategy for t in r.trades);print('=== STRATEGY BREAKDOWN ===');[print(f'{s}: {c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in sc.most_common()];monthly=defaultdict(lambda:{'t':0,'p':0,'w':0});[monthly.__setitem__(str(t.timestamp)[:7],{'t':monthly[str(t.timestamp)[:7]]['t']+1,'p':monthly[str(t.timestamp)[:7]]['p']+t.pnl,'w':monthly[str(t.timestamp)[:7]]['w']+(1 if t.pnl>0 else 0)}) for t in r.trades];print();print('=== MONTHLY PERFORMANCE ===');[print(f'{m}: {d[\"t\"]}t WR:{d[\"w\"]/d[\"t\"]*100:.0f}%% PnL:Rs{d[\"p\"]:.0f}') for m,d in sorted(monthly.items())];json.dump({'period':'Apr-Sep 2024','trades':r.total_trades,'pnl':round(r.total_return,2),'wr':round(r.win_rate,2),'pf':round(r.profit_factor,2)},open('output/backtest_6month.json','w'),indent=2,default=str);print('Saved to output/backtest_6month.json')"
    echo  -------------------------------------------------
)

if "%choice%"=="5" (
    echo.
    echo  Running 1-year backtest with enhanced analytics [~40 min]...
    echo  -------------------------------------------------
    python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter,defaultdict;import json;e=BacktestEngine(config);r=e.run_backtest(datetime(2024,1,1),datetime(2024,10,31));print(f'1-YEAR 2024');print(f'Trades:{r.total_trades} WR:{r.win_rate:.1f}%% PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) PF:{r.profit_factor:.2f}');print(f'Capital: 30000 -> {r.final_capital:.0f}');print();print('=== TRADE-BY-TRADE LOG (Last 10 trades) ===');[print(f'{t.entry_time.strftime(\"%%Y-%%m-%%d %%H:%%M\")} | {t.strategy[:12]:12} | {t.direction:8} | {t.strike:5} | {t.entry_price:8.2f} | {t.exit_price:8.2f} | {t.pnl:8.0f} | {t.exit_reason[:12]:12} | {t.entry_spot:5.0f} | {t.vix_at_entry:4.1f} | {t.confidence_score}') for t in r.trades[-10:]];print();sc=Counter(t.strategy for t in r.trades);print('=== STRATEGY BREAKDOWN ===');[print(f'{s}: {c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in sc.most_common()];monthly=defaultdict(lambda:{'t':0,'p':0,'w':0});[monthly.__setitem__(str(t.timestamp)[:7],{'t':monthly[str(t.timestamp)[:7]]['t']+1,'p':monthly[str(t.timestamp)[:7]]['p']+t.pnl,'w':monthly[str(t.timestamp)[:7]]['w']+(1 if t.pnl>0 else 0)}) for t in r.trades];print();print('=== MONTHLY PERFORMANCE ===');[print(f'{m}: {d[\"t\"]}t WR:{d[\"w\"]/d[\"t\"]*100:.0f}%% PnL:Rs{d[\"p\"]:.0f}') for m,d in sorted(monthly.items())];json.dump({'period':'2024','trades':r.total_trades,'pnl':round(r.total_return,2),'wr':round(r.win_rate,2),'pf':round(r.profit_factor,2)},open('output/backtest_1year.json','w'),indent=2,default=str);print('Saved to output/backtest_1year.json')"
    echo  -------------------------------------------------
)

if "%choice%"=="6" (
    echo.
    echo  Running 2-year backtest with enhanced analytics [~1.5 hours]...
    echo  -------------------------------------------------
    python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter,defaultdict;import json;e=BacktestEngine(config);r=e.run_backtest(datetime(2023,1,1),datetime(2024,10,31));print(f'2-YEAR 2023-2024');print(f'Trades:{r.total_trades} WR:{r.win_rate:.1f}%% PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) PF:{r.profit_factor:.2f}');print(f'Capital: 30000 -> {r.final_capital:.0f}');print();print('=== TRADE-BY-TRADE LOG (Last 10 trades) ===');[print(f'{t.entry_time.strftime(\"%%Y-%%m-%%d %%H:%%M\")} | {t.strategy[:12]:12} | {t.direction:8} | {t.strike:5} | {t.entry_price:8.2f} | {t.exit_price:8.2f} | {t.pnl:8.0f} | {t.exit_reason[:12]:12} | {t.entry_spot:5.0f} | {t.vix_at_entry:4.1f} | {t.confidence_score}') for t in r.trades[-10:]];print();sc=Counter(t.strategy for t in r.trades);print('=== STRATEGY BREAKDOWN ===');[print(f'{s}: {c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in sc.most_common()];json.dump({'period':'2023-2024','trades':r.total_trades,'pnl':round(r.total_return,2),'wr':round(r.win_rate,2),'pf':round(r.profit_factor,2)},open('output/backtest_2year.json','w'),indent=2,default=str);print('Saved to output/backtest_2year.json')"
    echo  -------------------------------------------------
)

if "%choice%"=="7" (
    echo.
    echo  Running 4-year backtest with enhanced analytics [~3 hours - run overnight]...
    echo  -------------------------------------------------
    python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter,defaultdict;import json;e=BacktestEngine(config);r=e.run_backtest(datetime(2021,1,1),datetime(2024,10,31));print(f'4-YEAR 2021-2024');print(f'Trades:{r.total_trades} WR:{r.win_rate:.1f}%% PnL:Rs{r.total_return:.0f} ({r.total_return_pct:.1f}%%) PF:{r.profit_factor:.2f}');print(f'Capital: 30000 -> {r.final_capital:.0f}');print();print('=== TRADE-BY-TRADE LOG (Last 10 trades) ===');[print(f'{t.entry_time.strftime(\"%%Y-%%m-%%d %%H:%%M\")} | {t.strategy[:12]:12} | {t.direction:8} | {t.strike:5} | {t.entry_price:8.2f} | {t.exit_price:8.2f} | {t.pnl:8.0f} | {t.exit_reason[:12]:12} | {t.entry_spot:5.0f} | {t.vix_at_entry:4.1f} | {t.confidence_score}') for t in r.trades[-10:]];print();sc=Counter(t.strategy for t in r.trades);print('=== STRATEGY BREAKDOWN ===');[print(f'{s}: {c}t {sum(1 for t in r.trades if t.strategy==s and t.pnl>0)}w PnL:{sum(t.pnl for t in r.trades if t.strategy==s):.0f}') for s,c in sc.most_common()];json.dump({'period':'2021-2024','trades':r.total_trades,'pnl':round(r.total_return,2),'wr':round(r.win_rate,2),'pf':round(r.profit_factor,2)},open('output/backtest_4year.json','w'),indent=2,default=str);print('Saved to output/backtest_4year.json')"
    echo  -------------------------------------------------
)

if "%choice%"=="8" (
    echo Running 4-Year Chunked Backtest...
    echo Year 2021...
    python -c "import sys;sys.path.insert(0,'.');from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from datetime import datetime;import gc;bt=BacktestEngine(config);r=bt.run_backtest(datetime(2021,1,1),datetime(2021,12,31));print('2021: Trades='+str(r.total_trades)+' WR='+str(round(r.win_rate,1))+'pct PnL=Rs'+str(round(r.total_return,0)));del bt;gc.collect()"
    echo Year 2022...
    python -c "import sys;sys.path.insert(0,'.');from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from datetime import datetime;import gc;bt=BacktestEngine(config);r=bt.run_backtest(datetime(2022,1,1),datetime(2022,12,31));print('2022: Trades='+str(r.total_trades)+' WR='+str(round(r.win_rate,1))+'pct PnL=Rs'+str(round(r.total_return,0)));del bt;gc.collect()"
    echo Year 2023...
    python -c "import sys;sys.path.insert(0,'.');from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from datetime import datetime;import gc;bt=BacktestEngine(config);r=bt.run_backtest(datetime(2023,1,1),datetime(2023,12,31));print('2023: Trades='+str(r.total_trades)+' WR='+str(round(r.win_rate,1))+'pct PnL=Rs'+str(round(r.total_return,0)));del bt;gc.collect()"
    echo Year 2024...
    python -c "import sys;sys.path.insert(0,'.');from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from datetime import datetime;import gc;bt=BacktestEngine(config);r=bt.run_backtest(datetime(2024,1,1),datetime(2024,10,31));print('2024: Trades='+str(r.total_trades)+' WR='+str(round(r.win_rate,1))+'pct PnL=Rs'+str(round(r.total_return,0)));del bt;gc.collect()"
    echo 4-Year Chunked Complete!
)

if "%choice%"=="9" (
    echo.
    set /p start_date="  Start date (YYYY-MM-DD): "
    set /p end_date="  End date (YYYY-MM-DD): "
    echo.
    echo  Running custom backtest with enhanced analytics...
    echo  -------------------------------------------------
    python -c "import sys;sys.path.insert(0,'.');from datetime import datetime;from backtesting.backtest_engine import BacktestEngine;from utils.config_loader import config;from collections import Counter;import json;sd='%start_date%';ed='%end_date%';s=datetime.strptime(sd,'%%Y-%%m-%%d');e2=datetime.strptime(ed,'%%Y-%%m-%%d');eng=BacktestEngine(config);r=eng.run_backtest(s,e2);print(f'CUSTOM {sd} to {ed}');print(f'Trades:{r.total_trades} WR:{r.win_rate:.1f}%% PnL:Rs{r.total_return:.0f} PF:{r.profit_factor:.2f}');print();print('=== TRADE-BY-TRADE LOG (Last 10 trades) ===');[print(f'{t.entry_time.strftime(\"%%Y-%%m-%%d %%H:%%M\")} | {t.strategy[:12]:12} | {t.direction:8} | {t.strike:5} | {t.entry_price:8.2f} | {t.exit_price:8.2f} | {t.pnl:8.0f} | {t.exit_reason[:12]:12} | {t.entry_spot:5.0f} | {t.vix_at_entry:4.1f} | {t.confidence_score}') for t in r.trades[-10:]];print();sc=Counter(t.strategy for t in r.trades);print('=== STRATEGY BREAKDOWN ===');[print(f'{s2}:{c}t PnL:{sum(t.pnl for t in r.trades if t.strategy==s2):.0f}') for s2,c in sc.most_common()];json.dump({'period':f'{sd} to {ed}','trades':r.total_trades,'pnl':round(r.total_return,2),'wr':round(r.win_rate,2),'pf':round(r.profit_factor,2)},open('output/backtest_custom.json','w'),indent=2,default=str);print('Saved to output/backtest_custom.json')"
    echo  -------------------------------------------------
)

if "%choice%"=="10" (
    exit /b 0
)

echo.
echo  Done. Results saved to output/ folder.
echo.
pause
goto :eof
