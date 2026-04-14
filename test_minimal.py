import sys
sys.path.insert(0,'.')

# Test if we can at least import the backtest engine without pandas
try:
    from backtesting.backtest_engine import BacktestEngine
    print("BacktestEngine import successful")
except Exception as e:
    print(f"BacktestEngine import failed: {e}")
    import traceback
    traceback.print_exc()

# Test if we can create a simple backtest without pandas
try:
    from datetime import datetime
    from utils.config_loader import config
    print("Config import successful")
    
    # Try to create engine
    e = BacktestEngine(config)
    print("BacktestEngine creation successful")
    
    # Try a minimal test
    print("Starting minimal backtest...")
    r = e.run_backtest(datetime(2024,10,15), datetime(2024,10,15))
    print(f"Minimal test: {r.total_trades} trades")
    
except Exception as e:
    print(f"Minimal test failed: {e}")
    import traceback
    traceback.print_exc()
