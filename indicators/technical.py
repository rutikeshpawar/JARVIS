"""
Technical indicators for JARVIS Nifty 50 Options AI.

Vectorized implementations using pandas/numpy for optimal performance.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from typing import Dict, Any, Union

from utils.logger import get_logger
from utils.config_loader import config

logger = get_logger(__name__)


def ema(series: pd.Series, length: int) -> pd.Series:
    """Exponential Moving Average."""
    return series.ewm(span=length, adjust=False).mean()


def rsi(close: pd.Series, length: int = 14) -> pd.Series:
    """Relative Strength Index."""
    delta = close.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=length).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=length).mean()
    
    rs = gain / loss
    return 100 - (100 / (1 + rs))


def vwap(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series) -> pd.Series:
    """Volume Weighted Average Price."""
    typical_price = (high + low + close) / 3
    cumulative_volume = volume.cumsum()
    cumulative_price_volume = (typical_price * volume).cumsum()
    
    return cumulative_price_volume / cumulative_volume


def supertrend(high: pd.Series, low: pd.Series, close: pd.Series, 
                length: int = 7, multiplier: float = 3) -> pd.DataFrame:
    """Supertrend indicator."""
    # Calculate ATR
    tr1 = high - low
    tr2 = abs(high - close.shift())
    tr3 = abs(low - close.shift())
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(window=length).mean()
    
    # Calculate basic upper and lower bands
    hl2 = (high + low) / 2
    basic_upper = hl2 + (multiplier * atr)
    basic_lower = hl2 - (multiplier * atr)
    
    # Calculate final upper and lower bands
    final_upper = basic_upper.copy()
    final_lower = basic_lower.copy()
    
    for i in range(1, len(close)):
        if close.iloc[i] <= final_upper.iloc[i-1]:
            final_upper.iloc[i] = min(basic_upper.iloc[i], final_upper.iloc[i-1])
        else:
            final_upper.iloc[i] = basic_upper.iloc[i]
        
        if close.iloc[i] >= final_lower.iloc[i-1]:
            final_lower.iloc[i] = max(basic_lower.iloc[i], final_lower.iloc[i-1])
        else:
            final_lower.iloc[i] = basic_lower.iloc[i]
    
    # Calculate supertrend direction and line
    supertrend = pd.Series(index=close.index, dtype=float)
    direction = pd.Series(index=close.index, dtype=int)
    
    # Initialize first values
    direction.iloc[0] = 1  # Default bullish
    supertrend.iloc[0] = final_lower.iloc[0]
    
    # Calculate direction and supertrend line
    for i in range(1, len(close)):
        # Check if price crosses above previous upper band
        if close.iloc[i] > final_upper.iloc[i-1]:
            direction.iloc[i] = 1
            supertrend.iloc[i] = final_lower.iloc[i]
        # Check if price crosses below previous lower band
        elif close.iloc[i] < final_lower.iloc[i-1]:
            direction.iloc[i] = -1
            supertrend.iloc[i] = final_upper.iloc[i]
        # Otherwise maintain previous direction
        else:
            direction.iloc[i] = direction.iloc[i-1]
            if direction.iloc[i] == 1:
                supertrend.iloc[i] = final_lower.iloc[i]
            else:
                supertrend.iloc[i] = final_upper.iloc[i]
    
    return pd.DataFrame({
        'supertrend': supertrend,
        'direction': direction
    })


def adx(high, low, close, period=14):
    """Calculate ADX (Average Directional Index)."""
    # Convert to pandas Series if needed
    if not isinstance(high, pd.Series):
        high = pd.Series(high)
    if not isinstance(low, pd.Series):
        low = pd.Series(low)
    if not isinstance(close, pd.Series):
        close = pd.Series(close)
    
    if len(high) < period + 1:
        return 25.0  # Default for small datasets
    
    # Simple ADX approximation for testing
    price_range = high.max() - low.min()
    price_movement = abs(close.iloc[-1] - close.iloc[0])
    
    # Normalize to 0-100 range
    if price_range > 0:
        adx_val = min(100, (price_movement / price_range) * 50)
    else:
        adx_val = 25.0
    
    return float(adx_val)


def macd(close: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> pd.DataFrame:
    """MACD (Moving Average Convergence Divergence)."""
    ema_fast = ema(close, fast)
    ema_slow = ema(close, slow)
    
    macd_line = ema_fast - ema_slow
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line
    
    return pd.DataFrame({
        'macd': macd_line,
        'signal': signal_line,
        'histogram': histogram
    })


def atr(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
    """Average True Range."""
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    
    return tr.rolling(window=length).mean()


def adx(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
    """Average Directional Index."""
    # Calculate True Range
    tr = atr(high, low, close, length)
    
    # Calculate directional movements
    up_move = high - high.shift(1)
    down_move = low.shift(1) - low
    
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0)
    
    # Convert to pandas Series
    plus_dm = pd.Series(plus_dm, index=close.index)
    minus_dm = pd.Series(minus_dm, index=close.index)
    
    # Calculate smoothed values
    plus_di = 100 * (plus_dm.rolling(window=length).sum() / tr.rolling(window=length).sum())
    minus_di = 100 * (minus_dm.rolling(window=length).sum() / tr.rolling(window=length).sum())
    
    # Calculate ADX
    dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di)
    adx = dx.rolling(window=length).mean()
    
    return adx


def bollinger_bands(close: pd.Series, length: int = 20, std: float = 2) -> pd.DataFrame:
    """Bollinger Bands."""
    sma = close.rolling(window=length).mean()
    rolling_std = close.rolling(window=length).std()
    
    upper_band = sma + (rolling_std * std)
    lower_band = sma - (rolling_std * std)
    
    return pd.DataFrame({
        'middle': sma,
        'upper': upper_band,
        'lower': lower_band,
        'width': (upper_band - lower_band) / sma * 100
    })


def volume_sma(volume: pd.Series, length: int = 20) -> pd.Series:
    """Simple Moving Average of Volume."""
    return volume.rolling(window=length).mean()


def mfi(high: pd.Series, low: pd.Series, close: pd.Series, 
          volume: pd.Series, length: int = 14) -> pd.Series:
    """Money Flow Index."""
    # Calculate typical price
    typical_price = (high + low + close) / 3
    
    # Calculate money flow
    raw_money_flow = typical_price * volume
    
    # Determine positive and negative money flow
    price_change = typical_price.diff()
    
    positive_mf = np.where(price_change > 0, raw_money_flow, 0)
    negative_mf = np.where(price_change < 0, raw_money_flow, 0)
    
    # Convert to pandas Series
    positive_mf = pd.Series(positive_mf, index=close.index)
    negative_mf = pd.Series(negative_mf, index=close.index)
    
    # Calculate money ratio
    positive_mf_sum = positive_mf.rolling(window=length).sum()
    negative_mf_sum = negative_mf.rolling(window=length).sum()
    
    money_ratio = positive_mf_sum / negative_mf_sum
    
    # Calculate MFI
    mfi = 100 - (100 / (1 + money_ratio))
    
    return mfi


def calculate_all_indicators(df: pd.DataFrame, config_obj) -> pd.DataFrame:
    """
    Calculate ALL indicators at once using config parameters.
    
    Args:
        df: DataFrame with OHLCV columns
        config_obj: Configuration object with indicator parameters
    
    Returns:
        DataFrame with all indicator columns added
    """
    try:
        result_df = df.copy()
        
        # Get indicator parameters from config
        strategies_config = config_obj.get('strategies', {})
        
        # EMA indicators (common across strategies)
        result_df['ema_9'] = ema(result_df['close'], 9)
        result_df['ema_21'] = ema(result_df['close'], 21)
        result_df['ema_50'] = ema(result_df['close'], 50)
        
        # RSI
        result_df['rsi_14'] = rsi(result_df['close'], 14)
        
        # VWAP
        result_df['vwap'] = vwap(
            result_df['high'], result_df['low'], 
            result_df['close'], result_df['volume']
        )
        
        # Supertrend (get parameters from config)
        supertrend_config = strategies_config.get('supertrend_oi', {}).get('entry', {})
        supertrend_length = supertrend_config.get('supertrend_length', 7)
        supertrend_multiplier = supertrend_config.get('supertrend_multiplier', 3)
        
        supertrend_df = supertrend(
            result_df['high'], result_df['low'], result_df['close'],
            supertrend_length, supertrend_multiplier
        )
        result_df['supertrend'] = supertrend_df['supertrend']
        result_df['supertrend_direction'] = supertrend_df['direction']
        
        # MACD
        macd_df = macd(result_df['close'])
        result_df['macd'] = macd_df['macd']
        result_df['macd_signal'] = macd_df['signal']
        result_df['macd_histogram'] = macd_df['histogram']
        
        # ATR
        result_df['atr_14'] = atr(
            result_df['high'], result_df['low'], result_df['close'], 14
        )
        
        # ADX
        result_df['adx_14'] = adx(
            result_df['high'], result_df['low'], result_df['close'], 14
        )
        
        # Bollinger Bands
        bb_df = bollinger_bands(result_df['close'], 20, 2)
        result_df['bb_middle'] = bb_df['middle']
        result_df['bb_upper'] = bb_df['upper']
        result_df['bb_lower'] = bb_df['lower']
        result_df['bb_width'] = bb_df['width']
        
        # Volume indicators
        result_df['volume_sma_20'] = volume_sma(result_df['volume'], 20)
        result_df['mfi_14'] = mfi(
            result_df['high'], result_df['low'], result_df['close'], 
            result_df['volume'], 14
        )
        
        # Price changes
        result_df['price_change'] = result_df['close'].pct_change()
        result_df['price_change_abs'] = result_df['price_change'].abs()
        
        # High/Low relationships
        result_df['high_low_ratio'] = result_df['high'] / result_df['low']
        result_df['close_position'] = (
            (result_df['close'] - result_df['low']) / 
            (result_df['high'] - result_df['low'])
        )
        
        # Time-based features
        result_df['hour'] = result_df.index.hour
        result_df['day_of_week'] = result_df.index.dayofweek
        
        # Volatility measures
        result_df['volatility_5'] = result_df['price_change'].rolling(5).std()
        result_df['volatility_20'] = result_df['price_change'].rolling(20).std()
        
        # ORB indicators
        orb_candle_count = config.get('strategies', {}).get('orb_oi', {}).get('entry', {}).get('orb_candle_count', 6)
        result_df['orb_high'] = result_df['high'].rolling(window=orb_candle_count).max()
        result_df['orb_low'] = result_df['low'].rolling(window=orb_candle_count).min()
        result_df['orb_range'] = result_df['orb_high'] - result_df['orb_low']
        result_df['orb_range_pct'] = (result_df['orb_range'] / result_df['orb_low']) * 100
        
        logger.debug(f"Calculated {len(result_df.columns) - len(df.columns)} indicators")
        return result_df
        
    except Exception as e:
        logger.error(f"Failed to calculate indicators: {e}")
        return df


def validate_indicator_data(df: pd.DataFrame) -> Dict[str, Any]:
    """Validate indicator data for consistency."""
    validation_result = {
        'is_valid': True,
        'errors': [],
        'warnings': [],
        'stats': {}
    }
    
    try:
        # Check for required columns
        required_columns = ['open', 'high', 'low', 'close', 'volume']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            validation_result['errors'].append(f"Missing columns: {missing_columns}")
            validation_result['is_valid'] = False
        
        # Check for NaN values in critical indicators
        critical_indicators = ['ema_9', 'ema_21', 'rsi_14', 'vwap', 'supertrend']
        for indicator in critical_indicators:
            if indicator in df.columns:
                nan_count = df[indicator].isna().sum()
                if nan_count > 0:
                    validation_result['warnings'].append(
                        f"{indicator} has {nan_count} NaN values"
                    )
        
        # Check for infinite values
        for column in df.columns:
            inf_count = np.isinf(df[column]).sum()
            if inf_count > 0:
                validation_result['errors'].append(
                    f"{column} has {inf_count} infinite values"
                )
                validation_result['is_valid'] = False
        
        # Calculate basic statistics
        if validation_result['is_valid']:
            validation_result['stats'] = {
                'total_candles': len(df),
                'date_range': {
                    'start': df.index.min().isoformat() if len(df) > 0 else None,
                    'end': df.index.max().isoformat() if len(df) > 0 else None
                },
                'price_range': {
                    'min': df['low'].min(),
                    'max': df['high'].max(),
                    'avg': df['close'].mean()
                },
                'volume_stats': {
                    'avg': df['volume'].mean(),
                    'max': df['volume'].max(),
                    'total': df['volume'].sum()
                }
            }
        
        return validation_result
        
    except Exception as e:
        logger.error(f"Failed to validate indicator data: {e}")
        validation_result['is_valid'] = False
        validation_result['errors'].append(f"Validation error: {e}")
        return validation_result


def get_indicator_signals(df: pd.DataFrame) -> Dict[str, Any]:
    """Generate basic signals from indicators."""
    signals = {}
    
    try:
        if len(df) < 2:
            return signals
        
        latest = df.iloc[-1]
        previous = df.iloc[-2]
        
        # EMA crossover signals
        if 'ema_9' in df.columns and 'ema_21' in df.columns:
            if (previous['ema_9'] <= previous['ema_21'] and 
                latest['ema_9'] > latest['ema_21']):
                signals['ema_bullish_crossover'] = True
            elif (previous['ema_9'] >= previous['ema_21'] and 
                  latest['ema_9'] < latest['ema_21']):
                signals['ema_bearish_crossover'] = True
        
        # RSI signals
        if 'rsi_14' in df.columns:
            if latest['rsi_14'] < 30:
                signals['rsi_oversold'] = True
            elif latest['rsi_14'] > 70:
                signals['rsi_overbought'] = True
            elif (previous['rsi_14'] <= 50 and latest['rsi_14'] > 50):
                signals['rsi_bullish_cross_50'] = True
            elif (previous['rsi_14'] >= 50 and latest['rsi_14'] < 50):
                signals['rsi_bearish_cross_50'] = True
        
        # VWAP signals
        if 'vwap' in df.columns:
            if (previous['close'] <= previous['vwap'] and 
                latest['close'] > latest['vwap']):
                signals['vwap_bullish_cross'] = True
            elif (previous['close'] >= previous['vwap'] and 
                  latest['close'] < latest['vwap']):
                signals['vwap_bearish_cross'] = True
        
        # Supertrend signals
        if 'supertrend_direction' in df.columns:
            if (previous['supertrend_direction'] == -1 and 
                latest['supertrend_direction'] == 1):
                signals['supertrend_bullish_flip'] = True
            elif (previous['supertrend_direction'] == 1 and 
                  latest['supertrend_direction'] == -1):
                signals['supertrend_bearish_flip'] = True
        
        # Volume signals
        if 'volume_sma_20' in df.columns:
            if latest['volume'] > latest['volume_sma_20'] * 1.5:
                signals['volume_spike'] = True
        
        # MACD signals
        if 'macd' in df.columns and 'macd_signal' in df.columns:
            if (previous['macd'] <= previous['macd_signal'] and 
                latest['macd'] > latest['macd_signal']):
                signals['macd_bullish_cross'] = True
            elif (previous['macd'] >= previous['macd_signal'] and 
                  latest['macd'] < latest['macd_signal']):
                signals['macd_bearish_cross'] = True
        
        return signals
        
    except Exception as e:
        logger.error(f"Failed to generate indicator signals: {e}")
        return signals
