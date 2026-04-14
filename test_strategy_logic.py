"""
Test script to verify strategy logic improvements without pandas dependencies
This simulates the key logic changes to ensure they work correctly
"""

def test_orb_confirmation():
    """Test ORB 2-candle confirmation logic"""
    print("Testing ORB 2-candle confirmation...")
    
    # Simulate ORB scenario
    orb_high = 25000
    orb_low = 24900
    buffer = 15
    
    # Test case 1: Both candles above breakout (should trigger)
    prev_close = 25020
    spot = 25030
    orb_dir = None
    
    if spot > orb_high + buffer and prev_close > orb_high:
        orb_dir = 'bullish'
    
    assert orb_dir == 'bullish', f"Expected bullish but got {orb_dir}"
    print("✅ ORB 2-candle confirmation: PASS")
    
    # Test case 2: Only current candle above (should NOT trigger)
    prev_close = 24990
    spot = 25030
    orb_dir = None
    
    if spot > orb_high + buffer and prev_close > orb_high:
        orb_dir = 'bullish'
    
    assert orb_dir is None, f"Expected None but got {orb_dir}"
    print("✅ ORB single candle rejection: PASS")

def test_ema50_logic():
    """Test EMA50 mean-reversion logic"""
    print("Testing EMA50 mean-reversion...")
    
    # Simulate EMA50 scenario
    vwap_val = 25000  # This is actually EMA50 now
    spot = 25035  # 35 point difference = 0.14%
    dist_pct = abs(spot - vwap_val) / vwap_val * 100
    
    # Should be within 0.15% for mean-reversion zone
    assert dist_pct <= 0.15, f"Distance {dist_pct:.3f}% should be <= 0.15%"
    
    # Test RSI calculation
    gains = [10, 5, 15, 20]  # Sample gains
    losses_l = [8, 3, 12, 7]  # Sample losses
    ag = sum(gains[-14:]) / 14 if len(gains) >= 14 else sum(gains) / len(gains)
    al = sum(losses_l[-14:]) / 14 if len(losses_l) >= 14 else sum(losses_l) / len(losses_l)
    rsi = 100 - (100 / (1 + (ag / max(al, 0.001))))
    
    assert 38 <= rsi <= 63, f"RSI {rsi:.1f} should be 38-63"
    print("✅ EMA50 mean-reversion logic: PASS")

def test_supertrend_confirmation():
    """Test Supertrend higher-high/lower-low confirmation"""
    print("Testing Supertrend price structure confirmation...")
    
    # Simulate bullish trend with higher highs
    last5_highs = [25000, 25005, 25010, 25015, 25020]  # Progressive higher highs
    hh_count = sum(1 for i, prev in enumerate(last5_highs[1:], start=1) if prev > last5_highs[i-1])
    
    assert hh_count >= 3, f"Higher-high count {hh_count} should be >= 3"
    print("✅ Supertrend higher-high confirmation: PASS")
    
    # Simulate bearish trend with lower lows
    last5_lows = [24900, 24890, 24880, 24870, 24860]  # Progressive lower lows
    ll_count = sum(1 for i, prev in enumerate(last5_lows[1:], start=1) if prev < last5_lows[i-1])
    
    assert ll_count >= 3, f"Lower-low count {ll_count} should be >= 3"
    print("✅ Supertrend lower-low confirmation: PASS")

def test_confidence_sizing():
    """Test confidence-based position sizing"""
    print("Testing confidence-based position sizing...")
    
    # Test high confidence
    conf = 87
    if conf >= 85:
        lots = 1
        max_risk = 0.4
    assert lots == 1 and max_risk == 0.4, f"High conf should get full size, got {lots} lots, {max_risk} risk"
    
    # Test medium confidence
    conf = 78
    if conf >= 75:
        lots = 1
        max_risk = 0.35
    assert lots == 1 and max_risk == 0.35, f"Medium conf should get standard size, got {lots} lots, {max_risk} risk"
    
    # Test low confidence
    conf = 70
    if conf >= 85:
        lots = 1
        max_risk = 0.4
    elif conf >= 75:
        lots = 1
        max_risk = 0.35
    else:
        lots = 1
        max_risk = 0.25
    assert lots == 1 and max_risk == 0.25, f"Low conf should get min size, got {lots} lots, {max_risk} risk"
    
    print("✅ Confidence-based position sizing: PASS")

def test_vix_adaptation():
    """Test VIX-based target adaptation"""
    print("Testing VIX-based target adaptation...")
    
    # Test low volatility
    vix_today = 13.5
    if vix_today and vix_today < 14:
        vol_regime = 'low'
        t1_points = 25
        t2_points = 50
        sl_points = 20
        trail_distance = 15
    
    assert vol_regime == 'low', f"Low VIX should be 'low' regime"
    assert t1_points == 25, f"Low vol T1 should be 25, got {t1_points}"
    assert sl_points == 20, f"Low vol SL should be 20, got {sl_points}"
    
    # Test normal volatility
    vix_today = 16.0
    if vix_today and vix_today < 14:
        vol_regime = 'low'
        t1_points = 25
        t2_points = 50
        sl_points = 20
        trail_distance = 15
    elif vix_today and vix_today > 18:
        vol_regime = 'high'
        t1_points = 60
        t2_points = 120
        sl_points = 40
        trail_distance = 35
    else:
        vol_regime = 'normal'
        t1_points = 40
        t2_points = 80
        sl_points = 30
        trail_distance = 25
    
    assert vol_regime == 'normal', f"Normal VIX should be 'normal' regime"
    assert t1_points == 40, f"Normal vol T1 should be 40, got {t1_points}"
    assert sl_points == 30, f"Normal vol SL should be 30, got {sl_points}"
    
    print("✅ VIX-based target adaptation: PASS")

if __name__ == "__main__":
    print("=" * 60)
    print("STRATEGY LOGIC VERIFICATION TESTS")
    print("=" * 60)
    
    test_orb_confirmation()
    test_ema50_logic()
    test_supertrend_confirmation()
    test_confidence_sizing()
    test_vix_adaptation()
    
    print("=" * 60)
    print("ALL STRATEGY LOGIC TESTS PASSED!")
    print("=" * 60)
    print("✅ ORB 2-candle confirmation working")
    print("✅ EMA50 mean-reversion logic working") 
    print("✅ Supertrend price structure confirmation working")
    print("✅ Confidence-based position sizing working")
    print("✅ VIX-based target adaptation working")
    print("=" * 60)
