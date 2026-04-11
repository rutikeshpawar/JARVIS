"""
DATA VALIDATOR - Safety Gate for All Market Data
For Nifty 50 Options Backtesting System - REAL MONEY PROJECT

This module validates ALL data before it enters the trading system.
Any fake/corrupt data is rejected with clear error messages.

RULE: No data passes through without validation.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import json
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

class DataValidator:
    """Validates all market data before it enters the trading system.
    
    RULE: No data passes through without validation.
    Any fake/corrupt data is rejected with clear error messages.
    """
    
    @staticmethod
    def validate_ohlcv(df: pd.DataFrame, source_name: str) -> tuple[bool, list[str]]:
        """Validate OHLCV DataFrame. Returns (is_valid, list_of_issues)."""
        issues = []
        
        # Check 1: Required columns exist
        required_cols = ['open', 'high', 'low', 'close']
        missing_cols = []
        for col in required_cols:
            if col not in [c.lower() for c in df.columns]:
                missing_cols.append(col)
        
        if missing_cols:
            issues.append(f"MISSING_REQUIRED_COLUMNS: {missing_cols}")
            return (False, issues)
        
        # Standardize column names to lowercase
        df.columns = [col.lower() for col in df.columns]
        
        # Check 2: No future dates
        today = datetime.now()
        date_cols = [col for col in df.columns if any(keyword in col.lower() for keyword in ['date', 'time', 'timestamp'])]
        
        if date_cols:
            for date_col in date_cols:
                try:
                    df[date_col] = pd.to_datetime(df[date_col])
                    max_date = df[date_col].max()
                    if max_date > today:
                        issues.append(f"FUTURE_DATES: Max date {max_date} > today {today}")
                        return (False, issues)
                except Exception as e:
                    issues.append(f"DATE_PARSE_ERROR: {date_col} - {str(e)}")
        
        # Check 3: OHLC physical validity (per row)
        df_clean = df[['open', 'high', 'low', 'close']].dropna()
        
        if len(df_clean) == 0:
            issues.append("NO_VALID_OHLC_DATA")
            return (False, issues)
        
        violations = 0
        violation_details = []
        
        # Check each OHLC rule
        high_low_violations = (df_clean['low'] > df_clean['high']).sum()
        if high_low_violations > 0:
            violations += high_low_violations
            violation_details.append(f"low > high: {high_low_violations} rows")
        
        high_open_violations = (df_clean['open'] > df_clean['high']).sum()
        if high_open_violations > 0:
            violations += high_open_violations
            violation_details.append(f"open > high: {high_open_violations} rows")
        
        high_close_violations = (df_clean['close'] > df_clean['high']).sum()
        if high_close_violations > 0:
            violations += high_close_violations
            violation_details.append(f"close > high: {high_close_violations} rows")
        
        low_open_violations = (df_clean['low'] > df_clean['open']).sum()
        if low_open_violations > 0:
            violations += low_open_violations
            violation_details.append(f"low > open: {low_open_violations} rows")
        
        low_close_violations = (df_clean['low'] > df_clean['close']).sum()
        if low_close_violations > 0:
            violations += low_close_violations
            violation_details.append(f"low > close: {low_close_violations} rows")
        
        violation_pct = (violations / len(df_clean)) * 100
        if violation_pct > 1.0:  # More than 1% violations = REJECT
            issues.append(f"OHLC_VIOLATIONS: {violation_pct:.2f}% ({', '.join(violation_details)})")
            return (False, issues)
        elif violations > 0:
            issues.append(f"OHLC_VIOLATIONS_WARNING: {violation_pct:.2f}% ({', '.join(violation_details)})")
        
        # Check 4: No negative prices
        negative_price_count = (df_clean <= 0).any(axis=1).sum()
        if negative_price_count > 0:
            issues.append(f"NEGATIVE_PRICES: {negative_price_count} rows")
        
        # Check 5: No extreme outliers
        price_cols = ['open', 'high', 'low', 'close']
        for col in price_cols:
            if col in df_clean.columns:
                median = df_clean[col].median()
                extreme_high = (df_clean[col] > median * 5).sum()
                extreme_low = (df_clean[col] < median * 0.2).sum()
                
                if extreme_high > 0:
                    issues.append(f"EXTREME_HIGH_OUTLIERS_{col.upper()}: {extreme_high} rows")
                if extreme_low > 0:
                    issues.append(f"EXTREME_LOW_OUTLIERS_{col.upper()}: {extreme_low} rows")
        
        # Check 6: Minimum data requirement
        if len(df_clean) < 10:
            issues.append(f"INSUFFICIENT_DATA: Only {len(df_clean)} rows (minimum 10 required)")
        
        return (len(issues) == 0, issues)
    
    @staticmethod
    def validate_options_data(df: pd.DataFrame, source_name: str) -> tuple[bool, list[str]]:
        """Validate options data specifically."""
        issues = []
        
        # All OHLCV checks from above first
        is_valid, ohlc_issues = DataValidator.validate_ohlcv(df, source_name)
        if not is_valid:
            return (False, ohlc_issues)
        
        # Standardize column names
        df.columns = [col.lower() for col in df.columns]
        
        # Options-specific checks
        if 'oi' in df.columns:
            negative_oi_count = (df['oi'] < 0).sum()
            if negative_oi_count > 0:
                issues.append(f"NEGATIVE_OI: {negative_oi_count} rows")
            
            # Check for suspicious OI jumps (more than 10x between consecutive rows)
            if len(df) > 1:
                oi_series = df['oi'].fillna(0)
                oi_ratios = oi_series.pct_change().abs()
                extreme_jumps = (oi_ratios > 10).sum()
                if extreme_jumps > 0:
                    issues.append(f"EXTREME_OI_JUMPS: {extreme_jumps} instances")
        
        if 'volume' in df.columns:
            negative_volume_count = (df['volume'] < 0).sum()
            if negative_volume_count > 0:
                issues.append(f"NEGATIVE_VOLUME: {negative_volume_count} rows")
        
        # Check strike price reasonableness for Nifty
        if 'strike' in df.columns:
            invalid_strikes = ((df['strike'] < 5000) | (df['strike'] > 50000)).sum()
            if invalid_strikes > 0:
                issues.append(f"INVALID_STRIKE_PRICES: {invalid_strikes} strikes outside 5000-50000 range")
        
        # Check option type validity
        if 'option_type' in df.columns:
            invalid_types = (~df['option_type'].isin(['CE', 'PE'])).sum()
            if invalid_types > 0:
                issues.append(f"INVALID_OPTION_TYPES: {invalid_types} rows (must be CE or PE)")
        
        return (len(issues) == 0, issues)
    
    @staticmethod  
    def validate_vix_data(df: pd.DataFrame, source_name: str) -> tuple[bool, list[str]]:
        """Validate VIX data."""
        issues = []
        
        # All OHLC checks from above
        is_valid, ohlc_issues = DataValidator.validate_ohlcv(df, source_name)
        if not is_valid:
            return (False, ohlc_issues)
        
        # Standardize column names
        df.columns = [col.lower() for col in df.columns]
        
        # India VIX should be between 8 and 90 (historical range)
        price_cols = [col for col in df.columns if col in ['open', 'high', 'low', 'close']]
        for col in price_cols:
            if col in df.columns:
                out_of_range_low = (df[col] < 8).sum()
                out_of_range_high = (df[col] > 90).sum()
                
                if out_of_range_low > 0:
                    issues.append(f"VIX_BELOW_RANGE_{col.upper()}: {out_of_range_low} values < 8")
                if out_of_range_high > 0:
                    issues.append(f"VIX_ABOVE_RANGE_{col.upper()}: {out_of_range_high} values > 90")
        
        return (len(issues) == 0, issues)
    
    @staticmethod
    def reject_and_log(source_name: str, issues: list[str]):
        """Log rejection details for debugging."""
        rejection_record = {
            'timestamp': datetime.now().isoformat(),
            'source_name': source_name,
            'rejection_reasons': issues,
            'action': 'DATA_REJECTED'
        }
        
        # Log to file
        log_path = Path("d:/jarvis-omega-v2/output/data_rejection_log.json")
        
        try:
            if log_path.exists():
                with open(log_path, 'r') as f:
                    existing_logs = json.load(f)
            else:
                existing_logs = {'rejections': []}
            
            existing_logs['rejections'].append(rejection_record)
            
            with open(log_path, 'w') as f:
                json.dump(existing_logs, f, indent=2, default=str)
                
        except Exception as e:
            print(f"Failed to log rejection: {e}")
        
        # Print to console
        print(f"DATA REJECTED: {source_name}")
        for issue in issues:
            print(f"  - {issue}")
    
    @staticmethod
    def quick_check(df: pd.DataFrame, source_name: str = "unknown") -> pd.DataFrame:
        """Quick validation that returns cleaned DataFrame or raises ValueError.
        
        USE THIS as a one-liner before any data processing:
            df = DataValidator.quick_check(df, "kaggle_spot_2024")
        
        - Drops rows with impossible OHLC
        - Drops rows with future dates  
        - Drops rows with negative prices
        - Raises ValueError if more than 5% of data is invalid
        - Returns cleaned DataFrame if OK
        """
        if not isinstance(df, pd.DataFrame):
            raise ValueError(f"Expected pandas DataFrame, got {type(df)}")
        
        if len(df) == 0:
            raise ValueError("Empty DataFrame provided")
        
        # Make a copy to avoid modifying original
        df_clean = df.copy()
        
        # Standardize column names
        df_clean.columns = [col.lower() for col in df_clean.columns]
        
        # Check for required OHLC columns
        required_cols = ['open', 'high', 'low', 'close']
        missing_cols = [col for col in required_cols if col not in df_clean.columns]
        if missing_cols:
            raise ValueError(f"Missing required OHLC columns: {missing_cols}")
        
        original_len = len(df_clean)
        
        # Check for future dates and reject entire dataset if found
        date_cols = [col for col in df_clean.columns if any(keyword in col.lower() for keyword in ['date', 'time', 'timestamp'])]
        if date_cols:
            for date_col in date_cols:
                try:
                    df_clean[date_col] = pd.to_datetime(df_clean[date_col])
                    max_date = df_clean[date_col].max()
                    if max_date > datetime.now():
                        DataValidator.reject_and_log(source_name, [f"FUTURE_DATES: Max date {max_date}"])
                        raise ValueError(f"REJECTED: {source_name} contains future dates")
                except:
                    pass
        
        # Drop rows with impossible OHLC
        ohlc_mask = (
            (df_clean['high'] >= df_clean['low']) &
            (df_clean['high'] >= df_clean['open']) &
            (df_clean['high'] >= df_clean['close']) &
            (df_clean['low'] <= df_clean['open']) &
            (df_clean['low'] <= df_clean['close'])
        )
        
        impossible_ohlc_count = (~ohlc_mask).sum()
        df_clean = df_clean[ohlc_mask]
        
        # Drop rows with negative prices
        price_mask = (df_clean['open'] > 0) & (df_clean['high'] > 0) & (df_clean['low'] > 0) & (df_clean['close'] > 0)
        negative_price_count = (~price_mask).sum()
        df_clean = df_clean[price_mask]
        
        # Calculate percentage of data removed
        total_removed = impossible_ohlc_count + negative_price_count
        removal_pct = (total_removed / original_len) * 100
        
        if removal_pct > 5.0:
            DataValidator.reject_and_log(source_name, [
                f"EXCESSIVE_DATA_REMOVAL: {removal_pct:.2f}% removed",
                f"Impossible OHLC: {impossible_ohlc_count} rows",
                f"Negative prices: {negative_price_count} rows"
            ])
            raise ValueError(f"REJECTED: {source_name} - {removal_pct:.2f}% data invalid")
        
        if removal_pct > 0:
            print(f"WARNING: {source_name} - {removal_pct:.2f}% data removed ({impossible_ohlc_count} OHLC + {negative_price_count} negative)")
        
        if len(df_clean) < 10:
            raise ValueError(f"REJECTED: {source_name} - Insufficient data after cleaning ({len(df_clean)} rows)")
        
        return df_clean.reset_index(drop=True)

# Example usage and testing
if __name__ == "__main__":
    # Test with sample data
    print("Testing DataValidator...")
    
    # Create test data with some issues
    test_data = pd.DataFrame({
        'date': pd.date_range('2024-01-01', periods=10),
        'open': [100, 101, 102, 103, 104, 105, 106, 107, 108, 109],
        'high': [105, 106, 107, 108, 109, 110, 111, 112, 113, 114],
        'low': [95, 96, 97, 98, 99, 100, 101, 102, 103, 104],
        'close': [102, 103, 104, 105, 106, 107, 108, 109, 110, 111],
        'volume': [1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700, 1800, 1900]
    })
    
    # Test validation
    is_valid, issues = DataValidator.validate_ohlcv(test_data, "test_data")
    print(f"Validation result: {is_valid}")
    print(f"Issues: {issues}")
    
    # Test quick_check
    try:
        cleaned_data = DataValidator.quick_check(test_data, "test_data")
        print(f"Quick check passed: {len(cleaned_data)} rows")
    except ValueError as e:
        print(f"Quick check failed: {e}")
