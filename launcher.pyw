import webview
import threading
import subprocess
import sys
import os
import time
import json
from pathlib import Path

# Set working directory to script location
os.chdir(Path(__file__).parent)

class HealthMonitor:
    """Runs health checks in background thread."""
    
    def __init__(self):
        self.status = {
            'python': False,
            'config': False,
            'data': False,
            'broker': False,
            'engine': False,
            'last_check': '',
            'nifty_price': 0,
            'mode': 'standby'
        }
    
    def run_checks(self):
        """Run all health checks and update status."""
        import datetime
        self.status['last_check'] = datetime.datetime.now().strftime('%H:%M:%S')
        
        # Check 1: Python + imports
        try:
            sys.path.insert(0, '.')
            from utils.config_loader import config
            self.status['python'] = True
            self.status['config'] = True
        except:
            self.status['python'] = True
            self.status['config'] = False
        
        # Check 2: Data availability
        try:
            from data.kaggle_loader import KaggleDataLoader
            kl = KaggleDataLoader()
            self.status['data'] = len(kl.available_spot_dates) > 100
        except:
            self.status['data'] = False
        
        # Check 3: Broker connection
        try:
            from dotenv import load_dotenv
            load_dotenv()
            api_key = os.getenv('ANGELONE_API_KEY', '')
            self.status['broker'] = bool(api_key)
        except:
            self.status['broker'] = False
        
        # Check 4: Engine
        try:
            from backtesting.backtest_engine import BacktestEngine
            self.status['engine'] = True
        except:
            self.status['engine'] = False
    
    def to_json(self):
        return json.dumps(self.status)


class DashboardAPI:
    """API exposed to the webview JavaScript."""
    
    def __init__(self, monitor):
        self.monitor = monitor
    
    def get_health(self):
        """Called from JS: window.pywebview.api.get_health()"""
        return self.monitor.to_json()
    
    def start_paper_trading(self):
        """Start paper trading in background."""
        self.monitor.status['mode'] = 'paper'
        # Launch paper trading as subprocess
        subprocess.Popen(
            [sys.executable, 'main_new.py', '--mode', 'paper'],
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        return '{"status": "started"}'
    
    def run_backtest(self, months):
        """Run backtest in background."""
        self.monitor.status['mode'] = 'backtest'
        subprocess.Popen(
            [sys.executable, 'main_new.py', '--mode', 'backtest'],
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        return '{"status": "started"}'
    
    def get_nifty_price(self):
        """Get live Nifty price from AngelOne."""
        try:
            from dotenv import load_dotenv
            load_dotenv()
            from SmartApi import SmartConnect
            import pyotp
            
            api_key = os.getenv('ANGELONE_API_KEY')
            client_id = os.getenv('ANGELONE_CLIENT_ID')
            password = os.getenv('ANGELONE_PASSWORD')
            totp_secret = os.getenv('ANGELONE_TOTP_SECRET')
            
            if not all([api_key, client_id, password, totp_secret]):
                return '{"price": 0, "error": "no_credentials"}'
            
            totp = pyotp.TOTP(totp_secret).now()
            obj = SmartConnect(api_key=api_key)
            data = obj.generateSession(client_id, password, totp)
            
            if data.get('status'):
                ltp = obj.ltpData('NSE', 'NIFTY', '99926000')
                if ltp and ltp.get('data'):
                    price = float(ltp['data']['ltp'])
                    self.monitor.status['nifty_price'] = price
                    return f'{{"price": {price}}}'
            
            return '{"price": 0, "error": "login_failed"}'
        except Exception as e:
            return f'{{"price": 0, "error": "{str(e)[:50]}"}}'


def background_health_loop(monitor):
    """Run health checks every 30 seconds."""
    while True:
        try:
            monitor.run_checks()
        except:
            pass
        time.sleep(30)


def main():
    # Initialize health monitor
    monitor = HealthMonitor()
    monitor.run_checks()
    
    # Create API for webview
    api = DashboardAPI(monitor)
    
    # Start background health monitoring
    health_thread = threading.Thread(target=background_health_loop, args=(monitor,), daemon=True)
    health_thread.start()
    
    # Dashboard path
    dashboard_path = Path(__file__).parent / 'dashboard' / 'index.html'
    
    if not dashboard_path.exists():
        print(f'Dashboard not found: {dashboard_path}')
        sys.exit(1)
    
    # Create native window
    window = webview.create_window(
        'JARVIS OMEGA v2 - Nifty 50 Options AI',
        str(dashboard_path),
        width=1400,
        height=900,
        min_size=(1200, 700),
        js_api=api,
        background_color='#0a0e17'
    )
    
    # Start webview (blocks until window is closed)
    webview.start(debug=False)


if __name__ == '__main__':
    main()
